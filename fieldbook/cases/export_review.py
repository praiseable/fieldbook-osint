"""Offline review of one authorized export. No uploaded data is persisted here."""
import csv
import io
import hashlib
import json
import re
from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool
import phonenumbers as pn
from fieldbook.cases.extraction import extract


def clean(value):
    return value.strip().casefold()


def walk(data,path="root",depth=0):
    if depth>7:
        raise ValueError()
    if isinstance(data,list):
        for n,child in enumerate(data):
            yield from walk(child,f"{path}[{n}]",depth+1)
    elif isinstance(data,dict):
        # Keep each record together, including a nested post or metadata.
        if any(not isinstance(v,(dict,list)) for v in data.values()):
            yield path,json.dumps(data,ensure_ascii=False,separators=(", ",": "))
        else:
            for k,v in data.items():
                yield from walk(v,path+"."+str(k)[:100],depth+1)
    else:
        yield path,str(data)


def records(text):
    if text.lstrip().startswith(("[","{")):
        yield from walk(json.loads(text))
    else:
        table=csv.reader(io.StringIO(text,newline=""),strict=True)
        header=next(table,[])
        if not header or len(header)>100 or any(len(x)>120 for x in header):
            raise ValueError()
        for i,row in enumerate(table,2):
            if not row:continue
            if len(row)!=len(header):raise ValueError()
            yield "row "+str(i)," | ".join(f"{k}: {v}" for k,v in zip(header,row))


def review(raw,query,field,page,source):
    if not raw or len(raw)>4*1024*1024:
        raise HTTPException(413,"Select a nonempty UTF-8 CSV or JSON file up to 4 MiB.")
    terms=[clean(field),clean(query)]
    target=None
    if source=="Phone" and query:
        try:
            n=pn.parse(query,"PK")
            if not pn.is_valid_number(n):raise ValueError()
            target=pn.format_number(n,pn.PhoneNumberFormat.E164)
        except (ValueError,pn.NumberParseException):
            raise HTTPException(422,"Supply a valid number with its country prefix")
    if not any(terms):
        raise HTTPException(422,"Enter a term or column name.")
    hits=[]
    count=0
    scanned=0
    total_chars=0
    try:
        for path,body in records(raw.decode("utf-8-sig")):
            scanned+=1
            total_chars+=len(body)
            if scanned>25000 or total_chars>16000000:
                raise HTTPException(413,"Split this export into smaller files before searching.")
            text=clean(path+" "+body)
            if terms[0] not in text:continue
            if target:
                # Limit phone parsing to plausible records and compare canonical values.
                if target[-4:] not in re.sub("[^0-9]","",body):continue
                if target not in extract(body[:80000])["phones"]:continue
            elif terms[1] not in text:continue
            count+=1
            if (page-1)*10<count<=page*10:
                pos=max(0,body.casefold().find(terms[1])-120)
                hits.append({"position":path[:600],"excerpt":body[pos:pos+3500],"truncated":len(body)>3500})
    except (UnicodeError,ValueError,RecursionError,csv.Error):
        raise HTTPException(422,"Use a UTF-8 CSV with headers or a valid JSON export.")
    return dict(scanned=scanned,total=count,rows=hits,sha256=hashlib.sha256(raw).hexdigest())


def install(app):
    @app.post("/api/review-export")
    async def match(req:Request):
        from urllib.parse import unquote
        values=[unquote(req.headers.get("x-fieldbook-"+k,"")) for k in ("term","field","source")]
        if any(len(x)>160 for x in values):
            raise HTTPException(422,"Search terms are limited to 160 characters.")
        page=req.headers.get("x-fieldbook-page","1")
        if not re.fullmatch("[1-9][0-9]{0,3}",page):
            raise HTTPException(422,"Invalid page")
        return await run_in_threadpool(review,await req.body(),values[0],values[1],int(page),values[2])
