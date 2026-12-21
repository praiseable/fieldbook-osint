"""Local jobs, case graph and report endpoints."""
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import time
from uuid import uuid4
from datetime import datetime, timezone
from fastapi import HTTPException, Request, Response
from reports import pdf_report

ROOT = Path(__file__).resolve().parent
PY = ROOT / "workers/.venv/Scripts/python.exe"
jobs = {}
slots = asyncio.Semaphore(2)
modules = ("normalize","phone_metadata","email_domain","evidence_match")
health_at = 0
ready = False
probe_lock = asyncio.Lock()


async def check_worker():
    global health_at, ready
    async with probe_lock:
        if health_at and time.monotonic()-health_at < 60:
            return ready
        try:
            proc=await asyncio.create_subprocess_exec(
                str(PY), "-c", "from workers import core, documents; import PIL.Image, pypdf; assert len(core.REGISTRY)==4",
                cwd=ROOT,stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
            try:
                ready=await asyncio.wait_for(proc.wait(),8)==0
            except TimeoutError:
                proc.kill()
                await proc.wait()
                ready=False
        except OSError:
            ready=False
        health_at=time.monotonic()
        return ready


def prune():
    for jid, job in list(jobs.items()):
        if job["task"].done() and time.monotonic() - job["born"] > 1800:
            del jobs[jid]


async def worker(job, command, payload):
    proc = await asyncio.create_subprocess_exec(
        str(PY), "-m", "workers", command, cwd=ROOT,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={k:v for k,v in os.environ.items() if k.upper() in
             {"TEMP","TMP","SYSTEMROOT","WINDIR","LANG"}})
    try:
        out,_ = await asyncio.wait_for(proc.communicate(json.dumps(payload).encode()), 25)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    if proc.returncode == 2:
        raise ValueError()
    if proc.returncode:
        raise RuntimeError()
    result = json.loads(out)
    if command=="entities":
        result["job_id"]=job["id"]
    return result


async def run(job, command, payload):
    try:
        async with slots:
            job["status"]="running"
            result=await worker(job,command,payload)
            job.update(status=result["status"], result=result)
    except asyncio.CancelledError:
        job.update(status="cancelled",reason="cancelled")
    except TimeoutError:
        job.update(status="failed",reason="timeout")
    except ValueError:
        job.update(status="failed",reason="invalid_input")
    except Exception:
        job.update(status="failed",reason="worker_unavailable")


def summary(j):
    return dict(job_id=j["id"],case_id=j["cid"],status=j["status"],reason=j.get("reason"))


def lookup(jid):
    prune()
    if jid not in jobs:
        raise HTTPException(404,"Job expired or unknown")
    return jobs[jid]


def graph(records):
    nodes, links = {}, {}
    def node(key,kind,label,record):
        n=nodes.setdefault(key,dict(id=key,kind=kind,label=label,records=[]))
        if record not in n["records"]:
            n["records"].append(record)
    def link(a,b,kind,record):
        e=links.setdefault((a,b,kind),dict(subject=a,target=b,predicate=kind,records=[]))
        if record not in e["records"]:
            e["records"].append(record)
    for row in records:
        rid=row["id"]
        d=row["data"]
        src=f"record-{rid}"
        node(src,"source",row["source"],rid)
        r=d.get("analysis")
        if isinstance(r,dict) and isinstance(r.get("entities"),list):
            valid=set()
            for n in r["entities"]:
                if not isinstance(n,dict) or not all(isinstance(n.get(k),str) for k in ("id","kind","canonical")):
                    continue
                valid.add(n["id"])
                node(n["id"],n["kind"],n["canonical"],rid)
                link(src,n["id"],"recorded",rid)
            for e in r.get("edges",[]) if isinstance(r.get("edges"),list) else []:
                if isinstance(e,dict) and all(isinstance(e.get(k),str) for k in ("subject","target","predicate")):
                    a,b=e["subject"],e["target"]
                    if a in valid and b in valid:
                        if e["predicate"]=="co_mentioned":
                            a,b=sorted((a,b))
                        link(a,b,e["predicate"],rid)
        for field,kind in [("SHA-256","digest"),("URLs","url"),("DOI","citation"),("DOIs","citation"),("emails","email"),("phones","phone"),("domains","domain"),("addresses","ip"),("query","topic"),("coordinates","coordinates"),("LEI","LEI"),("VIN","VIN"),("attribution","attribution")]:
            values=d.get(field,[])
            for value in values if isinstance(values,list) else [values]:
                if not isinstance(value,str) or not value:
                    continue
                if kind=="citation":
                    value=value.removeprefix("https://doi.org/")
                uid=hashlib.sha256(json.dumps((str(row["cid"]),kind,value),separators=(",",":")).encode()).hexdigest()
                node(uid,kind,value,rid)
                link(src,uid,"recorded",rid)
    return dict(nodes=list(nodes.values()),edges=list(links.values()))


def install(app,connect,items):
    def case(cid):
        with connect() as db:
            row=db.execute("select name from cases where id=?",(cid,)).fetchone()
        if not row:
            raise HTTPException(404,"Unknown case")
        return row[0]

    @app.get("/api/v1/modules")
    async def health():
        prune()
        return {"modules":[*modules,"file"],"available":await check_worker(),
                "active":sum(not j["task"].done() for j in jobs.values()),"capacity":2}

    @app.post("/api/v1/cases/{cid}/jobs",status_code=202)
    async def submit(cid:int,request:Request):
        case(cid)
        prune()
        raw=await request.body()
        if not raw or len(raw)>10485760:
            raise HTTPException(400,"Provide input up to 10 MiB")
        if request.headers.get("content-type")=="application/octet-stream":
            command="file"
            payload=dict(version="1.0",case_id=str(cid),request_id=uuid4().hex,
                         source_id=uuid4().hex,content_base64=base64.b64encode(raw).decode())
        else:
            command="entities"
            try:
                payload=json.loads(raw)
            except (ValueError,RecursionError):
                raise HTTPException(422,"Invalid JSON")
            if not isinstance(payload,dict) or payload.get("case_id")!=str(cid) or not isinstance(payload.get("request_id"),str):
                raise HTTPException(422,"Case or request ID mismatch")
        digest=hashlib.sha256(raw if command=="file" else json.dumps(payload,sort_keys=True).encode()).hexdigest()
        for existing in jobs.values():
            if (cid,payload["request_id"])==(existing["cid"],existing["request"]):
                if digest!=existing["digest"]:
                    raise HTTPException(409,"Request ID reused with different input")
                return summary(existing)
        if sum(not j["task"].done() for j in jobs.values())>=8:
            raise HTTPException(429,"Job queue full. Try again shortly.")
        if len(jobs)>=128:
            del jobs[next(k for k,v in jobs.items() if v["task"].done())]
        jid=uuid4().hex
        job=dict(id=jid,cid=cid,status="queued",request=payload["request_id"],
                 digest=digest,born=time.monotonic())
        jobs[jid]=job
        job["task"]=asyncio.create_task(run(job,command,payload))
        asyncio.get_running_loop().call_later(1801,prune)
        return summary(job)

    @app.get("/api/v1/jobs/{jid}")
    async def status(jid:str):
        return summary(lookup(jid))

    @app.get("/api/v1/jobs/{jid}/result")
    async def result(jid:str):
        j=lookup(jid)
        if "result" not in j:
            raise HTTPException(409,j.get("reason","Result unavailable"))
        return j["result"]

    @app.post("/api/v1/jobs/{jid}/cancel")
    async def cancel(jid:str):
        j=lookup(jid)
        if not j["task"].done():
            j["status"]="cancelled"
            j["task"].cancel()
        return summary(j)

    @app.get("/api/v1/cases/{cid}/graph")
    def network(cid:int):
        case(cid)
        return graph(items(cid))

    @app.post("/api/v1/cases/{cid}/reports")
    def export(cid:int,format:str="json"):
        if format not in ("json","pdf"):
            raise HTTPException(422,"Unknown format")
        report=dict(case=case(cid),case_id=cid,exported=datetime.now(timezone.utc).isoformat(),
                    items=items(cid))
        report["graph"]=graph(report["items"])
        body=pdf_report(report) if format=="pdf" else json.dumps(report,ensure_ascii=False,indent=2)
        return Response(body,media_type="application/"+format,headers={
            "Content-Disposition":f'attachment; filename="case-{cid}.{format}"'})
