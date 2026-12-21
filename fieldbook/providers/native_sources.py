"""Public publication searches and consumer protection summaries for Fieldbook.

No direct fetches of supplied URLs. No personal identifiers sent for service
incident lookup. The FCC check is separate and requires explicit confirmation.
"""
from collections import Counter
from datetime import datetime, timezone
from html import unescape
from threading import Lock
from urllib.parse import urlsplit
import os
import re
import time
import phonenumbers as pn
from fastapi import HTTPException
from fieldbook.providers.public_catalogs import public_page

FCC="https://opendata.fcc.gov/Consumer/Consumer-Complaints-Data-Unwanted-Calls/vakf-fz8e"
INCIDENTS="https://haveibeenpwned.com/api/v3/breaches"
_cache_lock=Lock()
_catalog=(0,[])


def complaint_summary(number,authorized,advertiser=False):
    from fieldbook.providers.sources import fetch
    if not authorized:raise HTTPException(403,"Confirm the FCC request first.")
    try:
        parsed=pn.parse(number,None)
        if not pn.is_valid_number_for_region(parsed,"US") or parsed.extension:raise ValueError()
    except (pn.NumberParseException,ValueError):
        raise HTTPException(422,"The FCC dataset covers US numbers. Check the country and number.") from None
    digits=str(parsed.national_number)
    if not re.fullmatch(r"[0-9]{10}",digits):raise HTTPException(422,"Enter a US number.")
    a,b,c=digits[:3],digits[3:6],digits[6:]
    forms=[digits,f"{a}-{b}-{c}",f"({a}) {b}-{c}",f"({a}){b}-{c}",f"{a} {b} {c}","1"+digits,"+1"+digits]
    field="advertiser_business_phone_number" if advertiser else "caller_id_number"
    label="Number given by advertiser" if advertiser else "Displayed caller ID"
    params={"$select":"type_of_call_or_messge, count(*) as reports, min(issue_date) as earliest, max(issue_date) as latest",
            "$where":field+" in ("+",".join("'"+v+"'" for v in forms)+")",
            "$group":"type_of_call_or_messge","$limit":100}
    try:
        rows=fetch("https://opendata.fcc.gov/resource/vakf-fz8e.json",params,timeout=16)
        if not isinstance(rows,list) or len(rows)>=100:raise ValueError()
        counts=Counter()
        periods=[]
        for entry in rows:
            count=int(entry["reports"])
            if count<0:raise ValueError()
            counts[(entry.get("type_of_call_or_messge") or "Unknown")[:80]]+=count
            for field in ("earliest","latest"):
                if entry.get(field):periods.append(datetime.fromisoformat(entry[field]).date().isoformat())
    except Exception:
        raise HTTPException(502,"FCC results unavailable. No conclusion can be drawn.") from None
    total=sum(counts.values())
    meta={"Matching reports":total,"Compared against":label}
    if periods:meta.update({"First complaint":min(periods),"Latest complaint":max(periods)})
    for name,n in counts.most_common():meta["Call type · "+name]=n
    return {"kind":"FCC complaint summary","title":"FCC · "+label+" · +1"+digits,
            "phones":["+1"+digits],"URLs":[FCC],"metadata":meta,
            "summary":f"{total} matching consumer reports across seven caller ID formats. Reports are unverified, numbers can be spoofed and a zero count is inconclusive.",
            "retrieved":datetime.now(timezone.utc).isoformat(timespec="seconds")}


def site_incidents(query):
    """Filter a cached public list of incident disclosures on this machine."""
    from fieldbook.providers.sources import fetch,row
    global _catalog
    value=query.strip().casefold()
    if len(value)<3 or not re.fullmatch(r"[\w .&'-]{3,100}",value) or value.isnumeric():
        raise ValueError("service")
    with _cache_lock:
        if time.monotonic()>=_catalog[0]:
            data=fetch(INCIDENTS,timeout=16)
            if not isinstance(data,list) or not data:raise ValueError()
            _catalog=(time.monotonic()+3600,data)
        entries=_catalog[1]
    matches=[]
    for entry in entries:
        if not entry.get("IsVerified") or any(entry.get(k) for k in ("IsSpamList","IsFabricated","IsSensitive","IsRetired","IsMalware","IsStealerLog")):continue
        host=(entry.get("Domain") or "").casefold()
        if "." in value and host!=value:continue
        if "." not in value and value not in (entry["Title"]+" "+host).casefold():continue
        matches.append(entry)
    for entry in sorted(matches,key=lambda x:x["BreachDate"],reverse=True)[:12]:
        host=entry.get("Domain") or ""
        when=entry["BreachDate"]
        n=int(entry["PwnCount"])
        slug=entry["Name"]
        if not re.fullmatch(r"[a-zA-Z0-9._-]+",slug):continue
        yield dict(row(entry["Title"],"https://haveibeenpwned.com/Breach/"+slug,host,when,
                       f"{n:,} affected accounts reported",", ".join(entry.get("DataClasses",[])[:12])),
                   published=when,domains=[host] if host else [],affected_accounts=n,
                   provider_note="Source: Have I Been Pwned · CC BY 4.0. Service disclosure only. No individual exposure check.",
                   attribution="Have I Been Pwned",license_url="https://creativecommons.org/licenses/by/4.0/")


def publisher(query,topic):
    from fieldbook.providers.sources import fetch,row
    page=public_page(query)
    u=urlsplit(page)
    if u.path!="/":raise ValueError("publisher")
    keyword=topic.strip()
    if not re.fullmatch(r"[\w &'.-]{2,90}",keyword) or "@" in keyword:raise ValueError("topic")
    data=fetch("https://arquivo.pt/textsearch",{"q":keyword,"siteSearch":u.hostname,"maxItems":10},timeout=14)
    seen=set()
    for x in data["response_items"][:10]:
        archived=x.get("linkToArchive","")
        original=x.get("originalURL","")
        source=urlsplit(original)
        if not archived.startswith("https://arquivo.pt/wayback/") or original in seen:continue
        if source.username or source.password or source.query or source.fragment or source.scheme not in {"http","https"}:continue
        if source.hostname not in (u.hostname,"www."+u.hostname):continue
        seen.add(original)
        date=datetime.strptime(x["tstamp"],"%Y%m%d%H%M%S").date().isoformat()
        text=unescape(re.sub("<[^>]+>","",x.get("snippet") or ""))
        yield dict(row(x.get("title") or original,archived,"Captured "+date,text),original=original,
                   domains=[u.hostname],captured=date,topic=keyword,provider_note="Arquivo.pt · archived publication")


def timeline(query):
    from fieldbook.providers.sources import fetch,row
    original=public_page(query)
    result=fetch("https://arquivo.pt/textsearch",{"versionHistory":original,"maxItems":50},timeout=14)
    history=[]
    for x in result["response_items"][:50]:
        if not x["linkToArchive"].startswith("https://arquivo.pt/wayback/"):continue
        target=urlsplit(x["originalURL"])
        supplied=urlsplit(original)
        if target.hostname!=supplied.hostname or target.path.rstrip("/")!=supplied.path.rstrip("/") or target.query:continue
        when=datetime.strptime(x["tstamp"],"%Y%m%d%H%M%S").isoformat()+"Z"
        history.append((when,x.get("digest") or "",x["linkToArchive"]))
    if not history:return
    history.sort()
    versions=len({h for _,h,_ in history if h})
    years=Counter(when[:4] for when,_,_ in history)
    yield dict(row("Archived page history",history[-1][2],f"{len(history)} captures in this sample",
                   history[0][0][:10]+" to "+history[-1][0][:10],f"{versions} distinct content digests"),
               original=original,domains=[urlsplit(original).hostname],metadata={"Captures by year":", ".join(f"{y} ({n})" for y,n in sorted(years.items()))},
               snapshots=[{"time":d,"digest":h,"url":url} for d,h,url in history],
               provider_note="Up to 50 captures of one published page. The earliest observed capture is not a publication date.")


def channel_summary(query):
    from fieldbook.providers.sources import fetch,row
    ref=query.strip()
    match=re.fullmatch(r"(?:https://(?:www\.)?youtube\.com/channel/)?(UC[\w-]{22})/?",ref,re.ASCII)
    if not match:raise ValueError("channel")
    cid=match[1]
    feed=fetch("https://www.youtube.com/feeds/videos.xml",{"channel_id":cid},rss=True)
    records=[]
    for item in feed.findall("{*}entry")[:15]:
        key=item.findtext("{*}videoId") or ""
        if not re.fullmatch("[a-zA-Z0-9_-]{11}",key):continue
        stats=item.find(".//{*}statistics")
        views=int(stats.get("views",0)) if stats is not None else None
        records.append(dict(title=item.findtext("{*}title"),published=item.findtext("{*}published"),
                            url="https://www.youtube.com/watch?v="+key,views=views))
    if not records:return
    dates=sorted(x["published"][:10] for x in records if x["published"])
    stats=[x["views"] for x in records if x["views"] is not None]
    yield dict(row(feed.findtext("{*}title") or "Channel","https://www.youtube.com/channel/"+cid,
                   f"{len(records)} recent videos",dates[0]+" to "+dates[-1] if dates else "",
                   f"{sum(stats):,} views in sample" if stats else ""),videos=records,
               provider_note="YouTube public channel feed. This sample does not include the full channel history.")


def shares(query):
    from fieldbook.providers.sources import fetch,row
    page=public_page(query)
    token=os.getenv("SHAREDCOUNT_KEY","").strip()
    if not token:raise ValueError("sharedcount")
    data=fetch("https://api.sharedcount.com/v1.1/",{"url":page,"apikey":token})
    fb=data.get("Facebook") or {}
    metrics={"Facebook "+k.replace("_"," "):fb[k] for k in ("total_count","share_count","comment_count","reaction_count")
             if type(fb.get(k)) is int}
    if type(data.get("Pinterest")) is int:metrics["Pinterest"]=data["Pinterest"]
    if not metrics:raise ValueError()
    yield dict(row("SharedCount engagement",page,*(f"{k} {v:,}" for k,v in metrics.items())),
               metadata=metrics,domains=[urlsplit(page).hostname],provider_note="Reported engagement for this published URL.")


def traffic(query):
    from fieldbook.providers.sources import fetch,row
    page=public_page(query)
    host=urlsplit(page).hostname
    if urlsplit(page).path!="/":raise ValueError("publisher")
    token=os.getenv("SPYFU_API_KEY","").strip()
    if not token:raise ValueError("spyfu")
    data=fetch("https://api.spyfu.com/apis/domain_stats_api/v2/getLatestDomainStats",
               {"domain":host,"countryCode":"US"},bearer=token)
    entries=data.get("results",data.get("data",data)) if isinstance(data,dict) else data
    latest=entries[0] if isinstance(entries,list) and entries else entries
    if not isinstance(latest,dict):raise ValueError()
    metrics={}
    for name,v in latest.items():
        if type(v) in (int,float) and re.fullmatch(r"[A-Za-z_]{1,60}",name) and re.search(r"year|month|seo|organi|click|rank|keyword|ppc|budget|traffic|spend",name,re.I):
            metrics[re.sub("([a-z])([A-Z])",r"\1 \2",name)]=v
    if not metrics:raise ValueError()
    yield dict(row("SpyFu · "+host,"https://www.spyfu.com/overview/domain?query="+host,
                   *(f"{k} {v:,}" for k,v in list(metrics.items())[:6])),
               metadata=metrics,domains=[host],provider_note="US search marketing estimates from SpyFu. Provider estimates can vary.")


def moz(query):
    from fieldbook.providers.sources import fetch,row
    page=public_page(query)
    client=os.getenv("MOZ_ACCESS_ID","").strip()
    secret=os.getenv("MOZ_SECRET_KEY","").strip()
    if not (client and secret):raise ValueError("moz")
    item=fetch("https://lsapi.seomoz.com/v2/url_metrics",json_body={"targets":[page]},
               auth=client+":"+secret)["results"][0]
    data={k.replace("_"," "):item[k] for k in ("domain_authority","page_authority","spam_score","external_pages_to_page","root_domains_to_page")
          if type(item.get(k)) in (float,int)}
    if not data:raise ValueError()
    yield dict(row("Moz · page metrics",page,*(f"{k} {v}" for k,v in data.items())),
               metadata=data,domains=[urlsplit(page).hostname],provider_note="Moz link metrics for one publication.")


CATALOGS={"Moz":moz,"Incidents":site_incidents,"Publisher":publisher,"Timeline":timeline,"ChannelSummary":channel_summary,
          "SharedCount":shares,"SpyFu":traffic}

