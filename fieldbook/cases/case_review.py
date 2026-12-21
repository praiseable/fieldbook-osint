"""Search the active case only. No remote data or new source contacts."""
from collections import Counter
from datetime import datetime,timezone
from urllib.parse import urlsplit,urljoin
from html.parser import HTMLParser
import csv
import hashlib
import re
import phonenumbers as pn
from fastapi import HTTPException
from pydantic import BaseModel,Field
from typing import Literal

from fieldbook.cases.review_reports import domain
from fieldbook.cases.signals import normalized,rows,day,key

class EvidenceQuery(BaseModel):
    mode:Literal["phone","email","address","name","username","plate","vehicle","citations","phrase"]
    term:str=Field(min_length=2,max_length=180)
    region:str=Field(default="PK",pattern="^[A-Z]{2}$")
    page:int=Field(default=1,ge=1,le=10000)


def phone_pattern(value,region):
    if not re.fullmatch(r"\+?[0-9(). -]{6,32}",value):raise ValueError()
    n=pn.parse(value,region)
    if not pn.is_possible_number(n) or n.extension:raise ValueError()
    canonical=pn.format_number(n,pn.PhoneNumberFormat.E164)
    local=re.sub("[^0-9]","",pn.format_number(n,pn.PhoneNumberFormat.NATIONAL))
    numbers={canonical[1:],local}
    words="zero one two three four five six seven eight nine".split()
    def spelling(number):
        return r"[\s().-]{0,4}".join("(?:"+i+"|"+words[int(i)]+")" for i in number)
    expr=r"(?<![\w])(?:\+?"+ "|".join(spelling(s) for s in sorted(numbers,key=len,reverse=True))+r")(?![\w])"
    return canonical,re.compile(expr,re.I)


def terms(entry):
    for k in ("source","note"):
        if entry.get(k):yield k,entry[k]
    data=entry["data"]
    for k in ("excerpt","title","summary","attribution","VIN","phones","emails","URLs"):
        value=data.get(k,[])
        for x in value if isinstance(value,list) else [value]:
            if isinstance(x,str):yield k,x
    if isinstance(data.get("metadata"),dict):
        for k,v in data["metadata"].items():
            if isinstance(v,str):yield "metadata · "+k[:60],v
    for entity in data.get("analysis",{}).get("entities",[]):
        yield entity["kind"],entity["canonical"]


def search(entries,x):
    needle=normalized(x.term)
    if not 2<=len(needle)<=180:raise HTTPException(422,"Enter at least two characters.")
    try:
        if x.mode=="phone":needle,pattern=phone_pattern(needle,x.region)
        elif x.mode=="citations":
            needle=domain(needle)
            pattern=re.compile(r"https?://[^\s<>\"']+",re.I)
        else:
            if x.mode=="username":needle=needle.lstrip("@")
            if len(needle)<2:raise ValueError()
            edges=r"\w@.+-" if x.mode=="email" else r"\w"
            pattern=re.compile("(?<!["+edges+"])"+re.escape(needle)+"(?!["+edges+"])",re.I)
    except (ValueError,pn.NumberParseException):
        raise HTTPException(422,"Check your number, public domain or search term.") from None
    results=[]
    count=scanned=0
    for item in entries:
        if item["data"].get("kind")=="Case review":continue
        scanned+=1
        for field,text in terms(item):
            text=normalized(text)
            hit=None
            for m in pattern.finditer(text):
                if x.mode=="citations":
                    if field=="source":continue
                    try:
                        if urlsplit(m[0]).hostname not in {needle,"www."+needle}:continue
                    except ValueError:continue
                hit=m
                break
            if hit:
                count+=1
                if (x.page-1)*12<count<=x.page*12:
                    results.append({"record":item["id"],"source":item["source"][:300],"created":item["created"],
                                    "field":field,"context":text[max(0,hit.start()-60):hit.end()+90]})
                break
    return dict(total=count,scanned=scanned,rows=results,page=x.page,canonical=needle)


def install(app,items):
    @app.post("/api/cases/{cid}/review")
    def run(cid:int,x:EvidenceQuery):
        return search(items(cid),x)


ACTIVITY={"posts","activity","media","engagement","feedback"}
def activity(raw,mode,period):
    if not 0<len(raw)<=8388608:raise HTTPException(413,"Use a nonempty export of up to 8 MiB.")
    if period!="all" and not re.fullmatch(r"(?:19|20)\d\d(?:-(?:0[1-9]|1[0-2]))?",period):
        raise HTTPException(422,"Use all, YYYY or YYYY-MM.")
    totals=Counter()
    dates=Counter()
    types=Counter()
    scanned=matched=valid=0
    positions=[]
    try:
        for n,row in enumerate(rows(raw),1):
            if n>100000:raise HTTPException(413,"Use at most 100,000 records.")
            if not isinstance(row,dict) or len(row)>150:raise ValueError()
            scanned=n
            obj={key(k):str(v).strip()[:150] for k,v in row.items() if isinstance(v,(str,int,float))}
            def pick(*keys):
                return next((obj[k] for k in keys if obj.get(k)),"")
            when=day(pick("date","created","createdat","postedat","timestamp","published"))
            kind=pick("posttype","mediatype","type","format","category").casefold()
            if not re.fullmatch(r"[a-z ]{1,24}",kind):kind="other"
            stats={label:int(value) for label,value in
                   (("Likes",pick("likes","likecount","reactions")),("Comments",pick("comments","commentcount")),
                    ("Shares",pick("shares","sharecount","reposts")),("Views",pick("views","viewcount")))
                   if re.fullmatch("[0-9]{1,12}",value)}
            score=pick("feedback","sentiment","rating").lower()
            marker={"1":"Negative","2":"Negative","3":"Neutral","4":"Positive","5":"Positive",
                    "positive":"Positive","negative":"Negative","neutral":"Neutral"}.get(score)
            media=kind in {"video","audio","image","photo","reel","carousel","clip","album"}
            if mode=="feedback" and not marker:continue
            if mode=="media" and not media:continue
            if mode=="engagement" and not stats:continue
            if mode=="posts" and kind not in {"post","submission","article","thread","text"} and not media:continue
            if mode=="activity" and not when:continue
            valid+=1
            if period!="all" and (not when or not when.startswith(period)):continue
            matched+=1
            if len(positions)<12:positions.append(n)
            if when:dates[when]+=1
            if mode=="feedback":totals[marker]+=1
            else:
                types[kind]+=1
                totals.update(stats)
    except (csv.Error,TypeError,UnicodeError,ValueError,RecursionError):
        raise HTTPException(422,"Use a CSV with headers or JSON records.") from None
    if not valid:raise HTTPException(422,"No compatible rows for this report. Check the required fields.")
    meta={"Records scanned":scanned,"Matching records":matched,"Active days":len(dates),**totals}
    if dates:meta.update({"First date":min(dates),"Last date":max(dates),"Busiest day":dates.most_common(1)[0][0]})
    for k,v in types.most_common(10):meta["Type · "+k]=v
    return {"kind":"Activity report","title":mode.title()+" · "+period,
            "summary":f"{matched} rows in the selected period. Counts cover this export only.",
            "metadata":meta,"date_counts":dict(sorted(dates.items())[-90:]),"first_matching_positions":positions,
            "retrieved":datetime.now(timezone.utc).isoformat(timespec="seconds"),"SHA-256":hashlib.sha256(raw).hexdigest()}


class PrivacyIndicators(HTMLParser):
    def __init__(self,host):
        super().__init__()
        self.host=host
        self.base="https://"+host+"/"
        self.counts=Counter()
        self.externals=set()
        self.analytics=0
        self.tiny=0
        self.saw_html=False

    def handle_starttag(self,tag,attrs):
        self.saw_html=True
        if tag not in ("base","script","iframe","img","video","audio"):return
        attr=dict(attrs)
        src=attr.get("href" if tag=="base" else "src")
        if not src or len(src)>4096:return
        try:
            absolute=urljoin(self.base,src)
            target=urlsplit(absolute)
            if target.scheme not in ("http","https") or not target.hostname:return
            host=target.hostname.encode("idna").decode().lower().strip(".")
        except ValueError:return
        if tag=="base":
            self.base=absolute
            return
        if host==self.host or host.endswith("."+self.host):return
        self.externals.add(host)
        self.counts[tag]+=1
        if tag=="img" and all(str(attr.get(k,"")).strip().lower() in {"1","1px"} for k in ("width","height")):
            self.tiny+=1
        if any(host==d or host.endswith("."+d) for d in ("google-analytics.com","googletagmanager.com","connect.facebook.net","doubleclick.net","hotjar.com","clarity.ms")):
            self.analytics+=1


def privacy(raw,query):
    if not 0<len(raw)<=2097152:raise HTTPException(413,"Select saved HTML up to 2 MiB.")
    try:
        host=domain(query).removeprefix("www.")
        parser=PrivacyIndicators(host)
        parser.feed(raw.decode("utf-8-sig"))
        parser.close()
        if not parser.saw_html:raise ValueError()
    except (ValueError,UnicodeError,AssertionError):
        raise HTTPException(422,"Use a public domain and a UTF-8 HTML file.") from None
    return {"kind":"Saved page privacy review","title":host,"domains":[host],
            "metadata":{"Distinct external hosts":len(parser.externals),"External elements":sum(parser.counts.values()),
                        "External scripts":parser.counts["script"],"External frames":parser.counts["iframe"],
                        "External images":parser.counts["img"],"Possible 1 × 1 pixels":parser.tiny,
                        "Known advertising or analytics includes":parser.analytics},
            "summary":"Static references outside the supplied domain and its subdomains. This cannot confirm execution or actual tracking.",
            "SHA-256":hashlib.sha256(raw).hexdigest(),"retrieved":datetime.now(timezone.utc).isoformat(timespec="seconds")}
