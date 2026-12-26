from fieldbook import ROOT
import hashlib, io, json, re, sqlite3, os, webbrowser, threading
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request as URLRequest, urlopen
from urllib.parse import urlencode
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from PIL import Image, ExifTags
from pypdf import PdfReader
import phonenumbers as pn
import uvicorn
from fieldbook.cases.saved_page import SavedPage
from contextlib import contextmanager
from fieldbook import access
from fieldbook.cases import snapshots
from fieldbook.monitoring import monitor
from fieldbook.providers.original_sources import RECEIVERS
from fieldbook.library import verification
import asyncio
import time
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

DB = ROOT / os.getenv("FIELDBOOK_DB","cases.sqlite3")
PORT = int(os.getenv("FIELDBOOK_PORT","8765"))
ORIGIN = f"http://127.0.0.1:{PORT}"
app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
authorized=access.install(app,PORT)

@contextmanager
def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("pragma foreign_keys=on")
    try:
        with db:
            yield db
    finally:
        db.close()


def event(db,cid,action,record=None):
    db.execute("insert into events(cid,action,record,at) values(?,?,?,?)",
               (cid,action,record,datetime.now(timezone.utc).isoformat(timespec="seconds")))


if DB.exists() and DB.stat().st_size and not os.getenv("FIELDBOOK_DB"):
    day=time.strftime("%Y%m%d", time.gmtime())
    if not any((DB.parent/".fieldbook-backups").glob(f"{DB.stem}-{day}-*.dpapi")):
        snapshots.snapshot(DB)

with connect() as db:
    verification.initialize(db)
    db.executescript("""
    create table if not exists cases(id integer primary key autoincrement,name text unique collate nocase);
    create table if not exists items(id integer primary key autoincrement, cid integer references cases(id) on delete cascade,
      created text, source text, note text, data text);
    create table if not exists events(id integer primary key, cid integer,action text,record integer,at text);
    create index if not exists items_by_case on items(cid,id);
    create index if not exists history_by_case on events(cid,id);
    insert or ignore into cases(name) values ('Research inbox');
    """)
    if "removed" not in {r[1] for r in db.execute("pragma table_info(items)")}:
        db.execute("alter table items add column removed text")


@app.exception_handler(RequestValidationError)
async def validation_error(request,exc):
    return JSONResponse({"detail":"Invalid input. Check the required fields, limits and format."},status_code=422)


@app.middleware("http")
async def guard(req:Request,call_next):
    if req.headers.get("host")!=ORIGIN[7:] or req.headers.get("origin",ORIGIN)!=ORIGIN:
        return Response(status_code=403)
    if req.method!="GET" and req.headers.get("x-fieldbook")!="1":
        return Response(status_code=403)
    if req.method not in ("GET","DELETE","PATCH","POST"):
        return Response(status_code=405)
    path=req.url.path
    if req.method in {"POST","PATCH"}:
        size=req.headers.get("content-length","")
        limit=10485760 if path.endswith(("/jobs","/review-export","/signals")) else 800000
        if not size.isdigit() or len(size)>9 or int(size)>limit or req.headers.get("transfer-encoding"):
            return Response(status_code=413)
    if not authorized(req) and path not in {"/access/challenge","/access/open","/unlock.js","/desk.css","/workbench.css","/favicon.ico"}:
        if path in {"/","/monitor","/index.html","/inventory.html"}:
            res=FileResponse(ROOT/"web/unlock.html")
        else:
            res=JSONResponse({"detail":"Unlock Fieldbook to continue."},status_code=401)
    else:
        res=await call_next(req)
    res.headers["X-Content-Type-Options"]="nosniff"
    res.headers["Cross-Origin-Resource-Policy"]="same-origin"
    res.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    res.headers["Cache-Control"]="no-store"
    res.headers["Content-Security-Policy"]="default-src 'self'; frame-src 'self' https://www.google.com/maps https://www.google.com/maps/ https://www.bing.com/maps/embed https://yandex.com/map-widget/v1/ https://www.youtube-nocookie.com https://www.tiktok.com/embed/ https://www.facebook.com/plugins/page.php https://www.instagram.com; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
    if path in {"/", "/index.html"} and res.status_code == 200:
        origins = " ".join(item["origin"] for item in RECEIVERS)
        res.headers["Content-Security-Policy"] = res.headers["Content-Security-Policy"].replace(
            "frame-src 'self'", "frame-src 'self' " + origins)
    if path=="/player.html" and res.status_code==200:
        res.headers["Content-Security-Policy"]=("default-src 'none'; script-src 'self'; style-src 'self'; "
            "frame-ancestors 'self'; base-uri 'none'; media-src blob: https:; "
            "connect-src 'self' https://*.tubi.video https://*.google.com https://*.googlevideo.com "
            "https://*.akamaized.net https://*.getaj.net https://*.pluto.tv https://*.amperwave.net "
            "https://*.uplynk.com https://*.rttv.com https://*.corusdigitaldev.com")
    res.headers["Referrer-Policy"]="no-referrer"
    return res

app.mount("/node_modules/intl-tel-input/build", StaticFiles(directory=ROOT/"node_modules/intl-tel-input/build"))
@app.get("/inventory.html")
def inventory_view(): return FileResponse(ROOT/"web/index.html")

@app.get("/index.html")
@app.get("/")
def home(): return FileResponse(ROOT/"web/studio.html")

@app.get("/api/cases")
def cases():
    with connect() as db:
        return [dict(x) for x in db.execute("select * from cases order by id desc")]

class NewCase(BaseModel):
    name:str=Field(min_length=1,max_length=90)

@app.post("/api/cases")
def create(x:NewCase):
    if not x.name.strip(): raise HTTPException(400,"Enter a case name")
    try:
        with connect() as db:
            cid=db.execute("insert into cases(name) values (?)",(x.name.strip(),)).lastrowid
            event(db,cid,"case_created")
            return cid
    except sqlite3.IntegrityError: raise HTTPException(409,"Case already exists")

@app.get("/api/items/{cid}")
def items(cid:int):
    with connect() as db:
        return [dict(dict(x),data=json.loads(x["data"])) for x in db.execute("select id,cid,created,source,note,data from items where cid=? and removed is null order by id desc",(cid,))]

class Item(BaseModel):
    source:str=Field(max_length=1500)
    note:str=Field(max_length=8000)
    data:dict

@app.post("/api/items/{cid}")
def save(cid:int,x:Item):
    if not isinstance(x.data.get("kind"),str) or not 1<=len(x.data["kind"])<=100:
        raise HTTPException(422,"Invalid evidence type")
    for key in ("URLs","DOIs","emails","phones","domains","addresses"):
        if key in x.data and (not isinstance(x.data[key],list) or len(x.data[key])>200 or
                             any(not isinstance(v,str) or len(v)>4096 for v in x.data[key])):
            raise HTTPException(422,"Invalid reference list")
    if len(json.dumps(x.data,ensure_ascii=False).encode())>450000:
        raise HTTPException(413,"Record too large")
    if "analysis" in x.data:
        from fieldbook.pipeline import jobs
        result=x.data["analysis"]
        job=jobs.get(result.get("job_id")) if isinstance(result,dict) and isinstance(result.get("job_id"),str) else None
        if not job or job["cid"]!=cid or job.get("result")!=result:
            raise HTTPException(409,"Analysis expired or case changed. Run again.")
    if not x.source.strip() or not isinstance(x.data.get("kind"),str): raise HTTPException(400,"Source required")
    with connect() as db:
        if not db.execute("select 1 from cases where id=?",(cid,)).fetchone(): raise HTTPException(404,"Unknown case")
        key=db.execute("insert into items(cid,created,source,note,data) values(?,?,?,?,?)",
            (cid,datetime.now(timezone.utc).isoformat(timespec="seconds"),x.source,x.note,json.dumps(x.data))).lastrowid
        event(db,cid,"saved",key)
    return True

def move_record(key,restore):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        item=db.execute("select cid,removed from items where id=?",(key,)).fetchone()
        if not item or bool(item["removed"])!=restore:
            raise HTTPException(404,"Record unavailable")
        db.execute("update items set removed=? where id=?",
            (None if restore else datetime.now(timezone.utc).isoformat(),key))
        event(db,item["cid"],"restored" if restore else "trashed",key)
    return True


@app.delete("/api/item/{key}")
def remove(key:int):
    return move_record(key,False)


@app.post("/api/item/{key}/restore")
def restore(key:int):
    return move_record(key,True)


class Note(BaseModel):
    note:str=Field(max_length=8000)
    previous:str=Field(max_length=8000)


@app.patch("/api/item/{key}")
def edit_note(key:int,x:Note):
    with connect() as db:
        row=db.execute("update items set note=? where id=? and removed is null and note=? returning cid",
                       (x.note,key,x.previous)).fetchone()
        if not row:raise HTTPException(409,"Record changed. Refresh before editing.")
        event(db,row["cid"],"note_edited",key)
    return True


@app.get("/api/cases/{cid}/history")
def history(cid:int):
    with connect() as db:
        return dict(trash=[dict(r) for r in db.execute("select id,source,removed from items where cid=? and removed is not null order by removed desc",(cid,))],
            events=[dict(r) for r in db.execute("select action,record,at from events where cid=? order by id desc limit 100",(cid,))])


backup_lock=threading.Lock()
last_backup=0.0


@app.post("/api/backup")
def backup():
    global last_backup
    if not backup_lock.acquire(False): raise HTTPException(409,"A backup is running")
    try:
        if last_backup and time.monotonic()-last_backup<60:
            raise HTTPException(429,"Wait one minute between backups.")
        dst=snapshots.snapshot(DB)
        last_backup=time.monotonic()
        return {"name":dst.name}
    finally:
        backup_lock.release()


from fieldbook.cases.extraction import extract

class Input(BaseModel):
    text:str=Field(min_length=1,max_length=80000)
    mode:str
    region:str="PK"

@app.post("/api/analyze")
def analyze(x:Input):
    s=x.text.strip()
    if not s: raise HTTPException(400,"Enter a value")
    if x.mode=="phone":
        try:
            n=pn.parse(s,x.region.upper())
            if n.extension or not pn.is_valid_number(n) or not re.fullmatch(r'\+?[\d ().-]{3,40}',s): raise ValueError()
        except (ValueError,pn.NumberParseException): raise HTTPException(400,"Invalid number for this numbering plan")
        return {"kind":"Phone format","E.164":pn.format_number(n,pn.PhoneNumberFormat.E164),
            "numbering region":pn.region_code_for_number(n),"scope":"Format only. Ownership and activity unknown."}
    return {"kind":"Text","SHA-256":hashlib.sha256(x.text.encode()).hexdigest(),**extract(x.text)}


async def file(req:Request):
    raw=await req.body()
    if not raw: raise HTTPException(400,"Empty file")
    data={"kind":"File","bytes":len(raw),"SHA-256":hashlib.sha256(raw).hexdigest()}
    try:
        if raw.startswith(b"%PDF"):
            doc=PdfReader(io.BytesIO(raw))
            data.update(kind="PDF",metadata={k:str(v)[:300] for k,v in (doc.metadata or {}).items()})
            data.update(extract("\n".join(p.extract_text()[:10000] for p in doc.pages[:8])[:80000]))
        elif raw.startswith((b'\xff\xd8',b'\x89PNG',b'RIFF',b'GIF8')):
            im=Image.open(io.BytesIO(raw))
            data.update(kind=im.format,width=im.width,height=im.height,
                EXIF={ExifTags.TAGS[k]:str(v)[:200] for k,v in im.getexif().items() if k in (271,272,305,306,315,33432)})
        elif re.search(rb'<(?:!doctype html|html[ >])',raw[:1024],re.I):
            parser=SavedPage()
            parser.feed(raw[:1500000].decode("utf8","replace"))
            parser.close()
            data.update(parser.report(extract))
        elif b'\0' not in raw[:4096]:
            data.update(kind="Text file",**extract(raw[:80000].decode("utf-8-sig")))
    except Exception: data["warning"]="Content unavailable. Hash retained."
    return data


def search(x:Input):
    if not 2<=len(x.text.strip())<=200: raise HTTPException(400,"Enter 2–200 characters")
    url="https://api.crossref.org/works?"+urlencode({"query.bibliographic":x.text,"rows":8,"select":"title,DOI,publisher,published"})
    try:
        with urlopen(URLRequest(url,headers={"User-Agent":"Fieldbook/1.0"}),timeout=12) as r:
            rows=json.loads(r.read(1000000))["message"]["items"]
        return [{"kind":"Crossref","title":(v.get("title") or ["Untitled"])[0],"publisher":v.get("publisher",""),
            "published":v.get("published",{}).get("date-parts",[]),"DOI":"https://doi.org/"+v["DOI"],"query":x.text} for v in rows]
    except HTTPError as exc:
        if exc.code==429: raise HTTPException(429,"Crossref rate limit reached. Try later.")
        raise HTTPException(502,"Crossref declined this query.")
    except Exception: raise HTTPException(502,"Crossref unavailable. Check connectivity or import a saved source.")

from fieldbook.cases import signals
signals.install(app)
from fieldbook.cases import case_review
case_review.install(app,items)
from fieldbook.cases import export_review
export_review.install(app)
from fieldbook.library import collection
from fieldbook.providers import sources
sources.install(app, on_result=lambda result: verification.record(connect, result))


@app.get("/api/collection")
def catalog():
    checks = verification.recent(connect)
    data = sources.zip_access.catalog(collection.index(), verified=checks)
    return dict(verification.apply(data, checks), receivers=RECEIVERS)


from fieldbook.pipeline import install
install(app,connect,items)

monitor_service = monitor.install(app,connect,event)

@app.get("/monitor")
def monitor_view():
    return FileResponse(ROOT/"web/monitor.html")

@app.get("/{name}")
def asset(name:str):
    if name == "inventory.js":
        if not (ROOT / name).is_file():
            return Response("const audit = {files: []};", media_type="text/javascript")
        return FileResponse(ROOT / name)
    if name == "hls.min.js":
        return FileResponse(ROOT / "node_modules/hls.js/dist/hls.min.js")
    if name not in {
        "app.js", "desk.css", "expanded.js", "index.html", "inside.js",
        "monitor.css", "monitor.js", "network.js", "player.html", "player.js",
        "publication.js", "research.css", "research.js", "social.js", "studio.css",
        "studio.js", "style.css", "tools.js", "unlock.js", "workbench.css", "world.json",
    }:
        raise HTTPException(404)
    return FileResponse(ROOT / "web" / name)


if __name__=="__main__":
    if os.getenv("FIELDBOOK_OPEN"): threading.Timer(2,lambda:access.launch(PORT,view=os.getenv("FIELDBOOK_OPEN"))).start()
    uvicorn.run(app,host="127.0.0.1",port=PORT,access_log=False,proxy_headers=False,limit_concurrency=64)

