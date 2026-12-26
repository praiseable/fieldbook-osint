"""Approved public catalogs. Only explicit search requests reach the network."""
from fieldbook.cases.references import bitcoin_address, video_id
import base64
import gzip
import io
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Lock
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from xml.etree import ElementTree
import phonenumbers as pn
from fastapi import HTTPException
from pydantic import BaseModel, Field


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, params=None, auth=None, rss=False, bearer=None, api_header=None, timeout=9, json_body=None):
    if params:
        url+="?"+urlencode(params)
    headers={"User-Agent":"FieldbookLocal/1.0 (desktop research catalog)","Accept":"application/json" if not rss else "application/rss+xml, application/xml"}
    if api_header:
        headers[api_header[0]]=api_header[1]
    if bearer:
        headers["Authorization"]="Bearer "+bearer
    if auth:
        headers["Authorization"]="Basic "+base64.b64encode(auth.encode()).decode()
    body=None
    if json_body is not None:
        body=json.dumps(json_body).encode()
        headers["Content-Type"]="application/json"
    with build_opener(NoRedirect).open(Request(url,headers=headers,data=body),timeout=timeout) as response:
        data=response.read(2_000_001)
    if len(data)>2_000_000:
        raise ValueError()
    if data.startswith(b"\x1f\x8b"):
        # Some publishers return gzip even for identity requests. Bound both layers.
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            data=stream.read(2_000_001)
        if len(data)>2_000_000:
            raise ValueError("Expanded response too large")
    if rss:
        if b"<!ENTITY" in data.upper():
            raise ValueError()
        return ElementTree.fromstring(data)
    return json.loads(data)


def row(title, url, *details):
    return {"title":str(title or "Untitled")[:400], "url":url,
            "summary":" · ".join(str(x) for x in details if x)[:850]}


def papers(q):
    data=fetch("https://api.crossref.org/works",{"query.bibliographic":q,"rows":6,"select":"title,DOI,publisher,published"})
    for x in data["message"]["items"]:
        doi=x["DOI"]
        yield dict(row((x.get("title") or ["Untitled"])[0],"https://doi.org/"+doi,x.get("publisher"),
                       "-".join(map(str,x.get("published",{}).get("date-parts",[[]])[0]))),DOI=doi)


def news(q):
    data=fetch("https://news.google.com/rss/search",dict(q=q,hl="en-US",gl="US",ceid="US:en"),rss=True)
    for x in data.findall("./channel/item")[:8]:
        yield row(x.findtext("title"),x.findtext("link"),x.findtext("source"),x.findtext("pubDate"))


def wiki(q,photos=False):
    host="https://commons.wikimedia.org" if photos else "https://en.wikipedia.org"
    data=fetch(host+"/w/api.php",dict(action="query",list="search",srsearch=q,srnamespace=6 if photos else 0,srlimit=6,format="json"))
    for x in data["query"]["search"]:
        yield row(x["title"],host+"/wiki/"+quote(x["title"].replace(" ","_")),re.sub("<[^>]*>","",x.get("snippet","")))


def library(q,media="texts"):
    data=fetch("https://archive.org/advancedsearch.php",{"q":f'({q}) AND mediatype:{media}',"fl[]":"identifier,title,date,creator","rows":6,"output":"json"})
    for x in data["response"]["docs"]:
        yield row(x.get("title"),"https://archive.org/details/"+quote(x["identifier"]),x.get("creator"),x.get("date"))


def businesses(q):
    data=fetch("https://api.gleif.org/api/v1/lei-records",{"filter[entity.legalName]":q,"page[size]":6})
    for x in data["data"]:
        e=x["attributes"]["entity"]
        yield dict(row(e["legalName"]["name"],"https://search.gleif.org/#/record/"+x["id"],
                       e.get("jurisdiction"),e.get("status"),"LEI "+x["id"]),LEI=x["id"])


def community(q):
    data=fetch("https://hn.algolia.com/api/v1/search",dict(query=q,tags="story",hitsPerPage=6))
    for x in data["hits"]:
        yield row(x.get("title"),"https://news.ycombinator.com/item?id="+x["objectID"],x.get("created_at"),str(x.get("num_comments",0))+" comments")


def places(q):
    data=fetch("https://geocoding-api.open-meteo.com/v1/search",dict(name=q,count=6,language="en"))
    for x in data.get("results",[]):
        lat,lon=x["latitude"],x["longitude"]
        yield dict(row(x["name"],f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}",x.get("country"),x.get("admin1"),x.get("timezone"),f"{lat}, {lon}"),coordinates=f"{lat}, {lon}")


def radio(q,field="name"):
    data=fetch("https://de1.api.radio-browser.info/json/stations/search",{field.removesuffix("Exact"):q,field.removesuffix("Exact")+"Exact":str(field.endswith("Exact")).lower(),"limit":6,"hidebroken":"true"})
    for x in data:
        yield row(x["name"],"https://www.radio-browser.info/history/"+x["stationuuid"],x.get("country"),x.get("language"),x.get("codec"))


def vehicles(q):
    if not re.fullmatch("[A-HJ-NPR-Z0-9]{17}",q.upper()):
        raise ValueError("vin")
    url="https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/"+q.upper()
    x=fetch(url,dict(format="json"))["Results"][0]
    yield dict(row(" ".join(str(x.get(k) or "") for k in ("ModelYear","Make","Model")).strip() or "Vehicle record",
                   url+"?format=json",x.get("BodyClass"),x.get("VehicleType"),x.get("PlantCountry"),x.get("ErrorText")),VIN=q.upper())


def markets(q):
    pair=q.upper().strip().replace("/","-")
    if not re.fullmatch("[A-Z0-9]{2,10}-[A-Z]{3}",pair):
        raise ValueError("pair")
    url="https://api.coinbase.com/v2/prices/"+pair+"/spot"
    x=fetch(url)["data"]
    yield dict(row(pair,url,x["amount"]+" "+x["currency"],"Spot quote at retrieval"),rate=x["amount"],currency=x["currency"],base=x["base"])


def bitcoin(q):
    encoding=bitcoin_address(q)
    data=fetch("https://mempool.space/api/address/"+q)["chain_stats"]
    received,sent=data["funded_txo_sum"],data["spent_txo_sum"]
    yield dict(row("Confirmed Bitcoin totals","https://mempool.space/address/"+q,
                   f"Received {received} sat",f"Sent {sent} sat",f"Balance {received-sent} sat"),
               received_sat=received,sent_sat=sent,balance_sat=received-sent,
               transactions=data["tx_count"],encoding=encoding)


def youtube(q):
    page="https://www.youtube.com/watch?v="+video_id(q)
    x=fetch("https://www.youtube.com/oembed",dict(url=page,format="json"))
    yield dict(row(x.get("title"),page,x.get("author_name")),thumbnail=x.get("thumbnail_url"),
               attribution=x.get("author_name"))


def books(q):
    data=fetch("https://openlibrary.org/search.json",dict(q=q,fields="key,title,author_name,first_publish_year",limit=6))
    for x in data["docs"]:
        yield row(x.get("title"),"https://openlibrary.org"+x["key"],
                  ", ".join(x.get("author_name",[])[:4]),x.get("first_publish_year"))


SOURCES={"Bitcoin":bitcoin,"YouTube":youtube,"Books":books,
         "Station":lambda q:radio(q,"nameExact"),"Region":lambda q:radio(q,"stateExact"),
         "Country":lambda q:radio(q,"countryExact"),"Crossref":papers,"News":news,"Wikipedia":wiki,"Commons":lambda q:wiki(q,True),
         "Documents":library,"Video":lambda q:library(q,"movies"),"Audio":lambda q:library(q,"audio"),
         "Companies":businesses,"Discussion":community,"Places":places,"Radio":radio,
         "Vehicle":vehicles,"Prices":markets}
def extra_images(q):
    try:
        yield from wiki(q,True)
    except (OSError, ValueError, KeyError):
        for x in library(q,"image"):
            yield dict(x,provider_note="Internet Archive image fallback")

SOURCES["Commons"]=extra_images
from fieldbook.providers import public_catalogs
from fieldbook.providers import native_sources
from fieldbook.providers import live_results
from fieldbook.providers import original_sources as originals
from fieldbook.providers import zip_access
from fieldbook.accounts import provider_keys
SOURCES.update(zip_access.PROVIDERS)
SOURCES.update(originals.PROVIDERS)
SOURCES.update(live_results.PROVIDERS)
SOURCES.update(native_sources.CATALOGS)
SOURCES.update(Arquivo=public_catalogs.arquivo,FirstSeen=public_catalogs.first_seen,
               VideoArchive=lambda q,stamp:public_catalogs.wayback(q,stamp,True),
               OldComments=lambda q:public_catalogs.topics(q,True,"asc"),
               NewComments=lambda q:public_catalogs.topics(q,True,"desc"),
               OldPosts=lambda q:public_catalogs.topics(q,False,"asc"),
               NewPosts=lambda q:public_catalogs.topics(q,False,"desc"),
               Wayback=public_catalogs.wayback,Learn=public_catalogs.learn,Channel=public_catalogs.channel,
               Comments=public_catalogs.video_data,Regions=public_catalogs.video_data)
POOL=ThreadPoolExecutor(max_workers=6)
lock=Lock()
last={}


def search_one(name,q,stamp="",term=""):
    with lock:
        if time.monotonic()-last.get(name,-100)<(10 if name=="PublicInvite" else 5 if name in originals.PROVIDERS or name in zip_access.PROVIDERS else 1):
            return {"provider":name,"error":"Wait a moment before retrying","rows":[]}
        last[name]=time.monotonic()
    result=dict(provider=name,rows=[])
    try:
        args={"Publisher":(term,),"VideoArchive":(stamp,),"Wayback":(stamp,),"Comments":(term,)}.get(name,())
        for x in SOURCES[name](q,*args):
            url=x["url"]
            if not url or len(url)>1450 or urlsplit(url).scheme!="https" or not urlsplit(url).hostname:
                continue
            refs=[url]+[x[k] for k in ("original","screenshot") if x.get(k)]
            result["rows"].append(dict(x,kind=name,query=q,URLs=refs,retrieved=datetime.now(timezone.utc).isoformat(timespec="seconds")))
    except HTTPError as e:
        result["error"]="Provider returned HTTP "+str(e.code)
    except ValueError as e:
        errors={"moz":"MOZ_ACCESS_ID and MOZ_SECRET_KEY are required. No request was sent.",
                "service":"Provide a public service name or domain, not personal information.",
                "sharedcount":"SHAREDCOUNT_KEY is absent. No request was sent.",
                "spyfu":"SPYFU_API_KEY is absent. No request was sent.",
                "topic":"Use 2 to 90 characters of plain publication keywords.",
                "publisher":"Enter a publication domain without a path.",
                "page":"Use a public page without query, fragment, wildcard, credentials or port.",
                "date":"Choose a valid date.","channel":"Use a public channel ID beginning with UC.",
                "key":"YOUTUBE_API_KEY is absent. Public video details remain available without a key."}
        errors.update(live_results.ERRORS)
        errors.update(originals.ERRORS)
        errors.update(zip_access.ERRORS)
        if str(e) in errors:return dict(result,error=errors[str(e)])
        result["error"]={"btc":"Invalid mainnet address or checksum","video":"Enter a public YouTube link","vin":"Use a 17-character VIN","pair":"Use a pair such as BTC-USD"}.get(str(e),"Invalid provider response")
    except (OSError, TimeoutError):
        result["error"]="Connection failed or timed out"
    except Exception:
        result["error"]="Provider response unavailable"
    return result


class Query(BaseModel):
    confirmed:bool=False
    stamp:str=Field(default="",max_length=10)
    term:str=Field(default="",max_length=120)
    text:str=Field(min_length=2,max_length=160)
    providers:list[str]=Field(min_length=1,max_length=5)


class Phone(BaseModel):
    number:str=Field(pattern=r"^\+[1-9][0-9]{1,14}$")
    authorized:bool


class Complaint(Phone):
    advertiser:bool=False


def credentials():
    return os.getenv("TWILIO_ACCOUNT_SID"),os.getenv("TWILIO_AUTH_TOKEN")


def live_phone(x:Phone):
    if not x.authorized:
        raise HTTPException(400,"Authorization required")
    sid,token=credentials()
    if not sid or not token:
        raise HTTPException(503,"Twilio credentials unavailable")
    try:
        if not pn.is_valid_number(pn.parse(x.number,None)):
            raise ValueError()
    except (pn.NumberParseException,ValueError):
        raise HTTPException(422,"Invalid number")
    try:
        data=fetch("https://lookups.twilio.com/v2/PhoneNumbers/"+quote(x.number,safe=""),
                   {"Fields":"line_type_intelligence"},auth=sid+":"+token)
        info=data.get("line_type_intelligence") or {}
        if info.get("error_code") or not info.get("type"):
            raise ValueError()
        return {"provider":"Twilio Lookup","carrier":info.get("carrier_name"),"type":info["type"],
                "checked":datetime.now(timezone.utc).isoformat(timespec="seconds")}
    except HTTPError as exc:
        raise HTTPException(502,"Twilio returned HTTP "+str(exc.code))
    except Exception:
        raise HTTPException(502,"No provider data available. Local results retained.")


def enterprise():
    eid=os.getenv("TELNYX_ENTERPRISE_ID","")
    token=os.getenv("TELNYX_API_KEY","")
    if not re.fullmatch("[a-zA-Z0-9_-]{1,80}",eid):return None,None
    return eid,token


def reputation(x:Phone):
    if not x.authorized:
        raise HTTPException(403,"An enrolled company number is required")
    eid,token=enterprise()
    if not eid or not token:
        raise HTTPException(503,"Telnyx enterprise credentials unavailable")
    try:
        number=pn.parse(x.number,None)
        if not pn.is_valid_number_for_region(number,"US"):raise ValueError()
    except (ValueError,pn.NumberParseException):
        raise HTTPException(422,"Use an enrolled US local number")
    try:
        url="https://api.telnyx.com/v2/enterprises/"+eid+"/reputation/numbers/"+quote(x.number,safe="")
        row=fetch(url,bearer=token)["data"]
        if row.get("phone_number")!=x.number or row.get("enterprise_id")!=eid:
            raise ValueError()
        info=row["reputation_data"]
        return dict(provider="Telnyx enterprise",checked=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    **{k:info.get(k) for k in ["spam_risk","spam_category","last_refreshed_at","maturity_score",
                       "connection_score","engagement_score","sentiment_score"]})
    except HTTPError as exc:
        raise HTTPException(502,"Telnyx returned HTTP "+str(exc.code))
    except Exception:
        raise HTTPException(502,"No enterprise data available. Local findings retained.")


def install(app, on_result=None):
    @app.get("/api/sources")
    def sources():
        enabled=zip_access.ready()
        return {"names":[k for k in SOURCES if k not in zip_access.PROVIDERS or k in enabled],"zip_cards":zip_access.CARDS,"original_cards":originals.CARDS,"original_keys":originals.configured(),
                "original_key_names":originals.KEYS,"live_cards":live_results.CARDS,"readers":list(live_results.publication_reader.CARDS),"local_match":sorted(live_results.LOCAL_MATCH),"twilio":all(credentials()),"telnyx":all(enterprise()),
                "moz":all(os.getenv(k) for k in ("MOZ_ACCESS_ID","MOZ_SECRET_KEY")),
                "sharedcount":bool(os.getenv("SHAREDCOUNT_KEY")),"spyfu":bool(os.getenv("SPYFU_API_KEY")),
                "youtube":bool(provider_keys.read("YOUTUBE_API_KEY")),"ftc":bool(os.getenv("FTC_API_KEY"))}

    @app.post("/api/discover")
    def discover(x:Query):
        if len(x.text.strip())<2 or not set(x.providers)<=SOURCES.keys():
            raise HTTPException(422,"Check the query and providers")
        selected=set(x.providers)
        paid={"SpyFu":bool(os.getenv("SPYFU_API_KEY")),"SharedCount":bool(os.getenv("SHAREDCOUNT_KEY")),
              "Moz":all(os.getenv(k) for k in ("MOZ_ACCESS_ID","MOZ_SECRET_KEY"))}
        if any(paid.get(n) for n in selected) and not x.confirmed:
            raise HTTPException(403,"Paid sources require confirmation.")
        if selected.intersection(zip_access.PROVIDERS):
            if len(x.providers)!=1:
                raise HTTPException(422,"Use this provider separately.")
            if not x.confirmed:
                raise HTTPException(403,"Confirm this provider request before using API quota.")
        if selected.intersection(originals.PROVIDERS) and len(x.providers)!=1:
            raise HTTPException(422,"Run the selected original provider on its own.")
        if selected.intersection(originals.KEYS) and not x.confirmed:
            raise HTTPException(403,"Confirm the sender reputation request first.")
        if selected.intersection(live_results.PROVIDERS) and len(selected)>1:
            raise HTTPException(422,"Run this source on its own.")
        if "Incidents" in selected and len(selected)!=1:
            raise HTTPException(422,"Use the incident catalog by itself.")
        pending=[POOL.submit(search_one,n,x.text.strip(),x.stamp,x.term) for n in dict.fromkeys(x.providers)]
        results = [f.result() for f in pending]
        if on_result:
            for result in results:
                on_result(result)
        return results

    @app.post("/api/fcc")
    def fcc(x:Complaint):
        if not x.authorized:raise HTTPException(403,"Confirm the FCC request first.")
        with lock:
            now=time.monotonic()
            bucket="fcc-advertiser" if x.advertiser else "fcc"
            if now-last.get(bucket,-100)<4:raise HTTPException(429,"Wait four seconds before another FCC check.")
            last[bucket]=now
        return native_sources.complaint_summary(x.number,x.authorized,x.advertiser)

    @app.post("/api/carrier")
    def carrier(x:Phone):
        with lock:
            now=time.monotonic()
            if now-last.get("paid",-100)<10:
                raise HTTPException(429,"Wait ten seconds between paid checks")
            last["paid"]=now
        return live_phone(x)

    @app.post("/api/reputation")
    def number_reputation(x:Phone):
        with lock:
            now=time.monotonic()
            if now-last.get("enterprise",-100)<10:
                raise HTTPException(429,"Wait ten seconds between checks")
            last["enterprise"]=now
        return reputation(x)

    @app.post("/api/check-address")
    def validate_address(x:dict):
        s=x.get("address")
        try:
            if not isinstance(s,str):raise ValueError()
            return dict(kind="Bitcoin checksum",address=s,encoding=bitcoin_address(s),network="Mainnet")
        except ValueError:
            raise HTTPException(422,"Invalid Bitcoin mainnet address or checksum")
