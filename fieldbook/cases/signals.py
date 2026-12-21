"""Single-number review and exact matches in authorized local records. No upload storage."""
from collections import Counter
from datetime import datetime, timezone
import csv
import hashlib
import io
import json
import re
import unicodedata
from urllib.parse import unquote
from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool
import phonenumbers as pn

FIELDS={
 "calls":("phone","number","phonenumber","remote","contactnumber","callerid","telephone"),
 "complaints":("companyphonenumber","number","callerid","phonenumber","phone","callingnumber"),
 "phone":("phone","telephone","tel","phonenumber","mobile","workphone","homephone","phone1value","phone2value"),
 "email":("email","emailaddress","mail","email1value","email2value"),
 "name":("name","fullname","displayname","contact","customer","organization","company"),
 "username":("username","handle","screenname","alias"),
 "address":("address","street","streetaddress","formattedaddress","address1formatted"),
 "vehicle":("vin","vehicleidentificationnumber"),
 "plate":("plate","licenseplate","registrationnumber"),
}
PHONE={"calls","complaints","phone"}
TITLES={"calls":"Call history","complaints":"Reported calls","vehicle":"Vehicle inventory","plate":"Vehicle inventory"}
FTC="https://www.ftc.gov/policy-notices/open-government/data-sets/do-not-call-data"


def key(x):
    return re.sub("[^a-z0-9]","",x.casefold())


def normalized(s):
    return " ".join(unicodedata.normalize("NFKC",s).casefold().split())


def rows(raw):
    text=raw.decode("utf-8-sig")
    if text.lstrip().startswith(("[","{")):
        data=json.loads(text)
        if isinstance(data,dict):
            data=next((data[k] for k in ("data","rows","contacts","calls","records") if isinstance(data.get(k),list)),[data])
        for item in data:
            if not isinstance(item,dict):raise ValueError()
            yield item.get("attributes",item)
    else:
        reader=csv.reader(io.StringIO(text,newline=""),strict=True)
        columns=next(reader,[])
        if not columns or len(columns)>150 or len(set(map(key,columns)))!=len(columns):raise ValueError()
        for values in reader:
            if not values:continue
            if len(values)!=len(columns):raise ValueError()
            yield dict(zip(columns,values))


def phone(s,region):
    if not re.fullmatch(r"\+?[\d ()./-]{5,36}",s):return ""
    try:
        number=pn.parse(s,region)
        if not pn.is_possible_number(number):return ""
        return pn.format_number(number,pn.PhoneNumberFormat.E164)
    except pn.NumberParseException:return ""


def day(value):
    if not value:return None
    try:return datetime.fromisoformat(value).date().isoformat()
    except ValueError:pass
    for fmt in ("%m/%d/%Y","%m/%d/%Y %H:%M:%S","%m/%d/%Y %I:%M:%S %p"):
        try:return datetime.strptime(value,fmt).date().isoformat()
        except ValueError:pass
    return None


def summarize(raw,mode,query,region="PK",column="",online=False):
    from fieldbook.cases.case_review import activity,ACTIVITY,privacy
    if mode=="privacy":return privacy(raw,query)
    if mode in ACTIVITY:return activity(raw,mode,query.strip().lower())
    from fieldbook.cases import review_reports
    if mode in review_reports.MODES:return review_reports.review(raw,mode,query)
    if mode not in FIELDS or region not in pn.SUPPORTED_REGIONS:
        raise HTTPException(422,"Select a record type and two-letter country code.")
    if mode=="complaints" and online:region="US"
    if mode in PHONE:
        target=phone(query,region)
    elif mode=="username":target=normalized(query).lstrip("@")
    else:target=normalized(query)
    if not target:raise HTTPException(422,"Check the value and phone region.")
    if mode=="vehicle" and not re.fullmatch("[a-hj-npr-z0-9]{17}",target):
        raise HTTPException(422,"Use the full 17-character VIN.")
    state=""
    if mode=="plate" and column:
        state=column.strip().upper()
        if not re.fullmatch("[A-Z]{2}",state):raise HTTPException(422,"Use a two-letter registration state.")
        column=""
    fields=(key(column),) if column else FIELDS[mode]
    scanned=matched=usable=seconds=durations=0
    subjects=Counter()
    directions=Counter()
    flags=Counter()
    dates=Counter()
    positions=[]
    variants=[]
    if not online and not 0<len(raw)<=8388608:
        raise HTTPException(413,"Select a CSV or JSON file of up to 8 MiB.")
    try:
        for n,item in enumerate(rows(raw),1):
            scanned=n
            if scanned>100000:raise HTTPException(413,"Split files above 100,000 records.")
            if not isinstance(item,dict) or len(item)>150:raise ValueError()
            record={key(k):str(v).strip() for k,v in item.items() if isinstance(v,(int,float,str)) and len(str(v))<=1024}
            if mode=="name" and not column and "firstname" in record and "lastname" in record:
                record.setdefault("fullname",record["firstname"]+" "+record["lastname"])
            candidates=[record[k] for k in fields if record.get(k)]
            if not candidates:continue
            if state:
                area=next((record[k] for k in ("state","platestate","registrationstate","province") if record.get(k)),"")
                if not area:continue
                usable+=1
                if area.upper()!=state:continue
            else:usable+=1
            if mode in PHONE:
                if not any(target[-4:] in re.sub("[^0-9]","",s) and phone(s,region)==target for s in candidates):continue
            elif mode=="username":
                if target not in [normalized(s).lstrip("@") for s in candidates]:continue
            elif target not in map(normalized,candidates):continue
            matched+=1
            if len(positions)<15:positions.append(n)
            def get(*keys):
                return next((record[k] for k in keys if record.get(k)),"")
            when=day(get("violationdate","date","timestamp","datetime","calldate","createddate","createdat","updated"))
            if when:dates[when]+=1
            if mode=="complaints":
                subjects[get("subject","category","reason","label")[:100] or "Unspecified"]+=1
                flag=get("recordedmessageorrobocall","robocall","recordedmessage").lower()
                flags[{"y":"Yes","yes":"Yes","true":"Yes","1":"Yes","n":"No","no":"No","false":"No","0":"No"}.get(flag,"Unknown")]+=1
            elif mode=="calls":
                direction=get("direction","type","calltype").lower()
                directions[{"in":"Incoming","incoming":"Incoming","inbound":"Incoming","received":"Incoming",
                            "out":"Outgoing","outgoing":"Outgoing","outbound":"Outgoing","dialed":"Outgoing",
                            "missed":"Missed","rejected":"Rejected","blocked":"Blocked"}.get(direction,"Unknown")]+=1
                duration=get("durationseconds","durationsec","seconds","duration")
                if re.fullmatch(r"\d{1,6}",duration):
                    seconds+=int(duration)
                    durations+=1
                elif re.fullmatch(r"\d{1,2}:[0-5]\d:[0-5]\d",duration):
                    h,m,s=map(int,duration.split(":"))
                    seconds+=h*3600+m*60+s
                    durations+=1
            elif len(variants)<10:
                keys=("year","make","model","color","status") if mode in ("vehicle","plate") else ("name","fullname","displayname","organization","company","department","label","status")
                preview={k:record[k][:120] for k in keys if record.get(k)}
                if preview and preview not in variants:variants.append(preview)
    except (ValueError,UnicodeError,RecursionError,csv.Error):
        raise HTTPException(422,"Use UTF-8 CSV with unique headers or a JSON list of records.")
    if not scanned and not online:raise HTTPException(422,"The file does not contain any records.")
    if scanned and not usable:
        if state:raise HTTPException(422,"Supply plate and state columns to use the state filter.")
        raise HTTPException(422,"No populated match column. Specify the column heading from your export.")
    meta={"Rows scanned":scanned,"Rows with a value":usable,"Exact matches":matched}
    if state:meta["Registration state"]=state
    if dates:meta.update({"First dated match":min(dates),"Last dated match":max(dates),"Distinct days":len(dates)})
    if mode=="calls":
        meta.update({"Duration in seconds":seconds if durations else "Unavailable","Rows with duration":durations,**directions})
    if mode=="complaints":
        meta.update({"Reported robocalls":flags["Yes"],"Other calls":flags["No"],"Unknown type":flags["Unknown"]})
        for subject,count in subjects.most_common(6):meta["Subject · "+subject]=count
    for i,d in enumerate(variants,1):meta["Entry "+str(i)]=" · ".join(d.values())
    scope="Latest FTC sample only" if online else "Supplied file only"
    summary=f"{scope} · {matched} matching records out of {scanned}."
    if mode=="complaints":summary+=" Reports can involve spoofing. Neither a match nor its absence verifies a caller."
    data={"kind":TITLES.get(mode,"Local directory match"),"title":target,"scope":scope,"summary":summary,
          "metadata":meta,"first_matching_positions":positions,"date_counts":dict(sorted(dates.items())[-90:]),
          "retrieved":datetime.now(timezone.utc).isoformat(timespec="seconds"),"matched_by":mode,
          "column":column or "automatic","SHA-256":hashlib.sha256(raw).hexdigest()}
    if mode in PHONE:data.update(phones=[target],region=region)
    if mode=="email":data["emails"]=[target]
    if mode=="vehicle":data["VIN"]=target.upper()
    if mode in ("name","username"):data["attribution"]=query
    if online:data.update(URLs=[FTC],digest_scope="Filtered FTC response in canonical JSON")
    return data


def install(app):
    @app.post("/api/signals")
    async def signals(req:Request):
        v=[unquote(req.headers.get("x-fieldbook-"+k,"")).strip() for k in ("mode","term","region","column")]
        if any(len(s)>180 for s in v):raise HTTPException(422,"Fields must be 180 characters or shorter.")
        return await run_in_threadpool(summarize,await req.body(),*v)

    from fieldbook.providers.sources import Phone
    @app.post("/api/ftc")
    def sample(x:Phone):
        from fieldbook.providers import public_catalogs
        from fieldbook.providers import sources
        import time
        if not x.authorized or not x.number.startswith("+1") or not phone(x.number,"US"):
            raise HTTPException(422,"Confirm the sample request and enter a valid +1 phone number.")
        with sources.lock:
            now=time.monotonic()
            if now-sources.last.get("ftc",-100)<10:raise HTTPException(429,"Wait ten seconds before refreshing the FTC sample.")
            sources.last["ftc"]=now
        try:
            raw=json.dumps(public_catalogs.latest_complaints(),sort_keys=True).encode()
        except Exception as exc:
            if str(exc)=="ftckey":raise HTTPException(503,"FTC_API_KEY is absent. Select a local complaint file instead.")
            raise HTTPException(502,"FTC sample unavailable. You can still select a local file.")
        return summarize(raw,"complaints",x.number,online=True)
