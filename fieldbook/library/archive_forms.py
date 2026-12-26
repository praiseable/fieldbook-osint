"""Classify each archived form without evaluating archived code or URL expressions."""
from html.parser import HTMLParser
import hashlib
import csv
import re
from fieldbook.library.expanded import expand, reason
from fieldbook.library import original_audit
from fieldbook.providers import original_sources as orig
from fieldbook.providers.live_results import DIRECT, ALTERNATIVES, RELATED, CARDS


class FormList(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms=[]
        self.active=None
        self.scripts=[]
        self.script=False

    def handle_starttag(self,tag,pairs):
        a=dict(pairs)
        if tag=="script":self.script=True
        if tag=="form":
            handler=re.match(r"\s*(?:return\s+)?([\w$]+)\s*\(",a.get("onsubmit") or "")
            self.active={"line":self.getpos()[0],"label":"","handler":handler[1] if handler else "",
                         "inputs":0,"controls":[]}
            self.forms.append(self.active)
        if self.active is None:return
        if tag=="input" and a.get("type")=="submit":
            self.active["label"]=a.get("value") or ""
        elif tag in {"input","textarea","select"} and a.get("type") not in {"hidden","button","reset"}:
            self.active["inputs"]+=1
            hint=(a.get("placeholder") or a.get("type") or tag)[:50]
            if not re.fullmatch(r"[\w .,+@/#()\-]{1,50}",hint) or re.search(r"\w{25}",hint):hint=tag
            self.active["controls"].append(hint)

    def handle_endtag(self,tag):
        if tag=="form":self.active=None
        if tag=="script":self.script=False

    def handle_data(self,data):
        if self.script:self.scripts.append(data)

    def finish(self):
        self.close()
        bodies={}
        for script in self.scripts:
            for m in re.finditer(r"function\s+([\w$]+)\s*\([^)]*\)\s*\{([^}]+)",script):
                bodies[m[1]]=m[2]
        for f in self.forms:
            f["controls"]=" / ".join(f["controls"])
            body=bodies.get(f["handler"],"")
            f["opens"]=len(re.findall(r"window\.open\s*\(",body))
            f["original"]="Browser links" if f["opens"] else "Script" if body else "HTML or inline"


SEARCH={
 "Google":"www.google.com/search?q=", "Google Scholar":"scholar.google.com/scholar?q=",
 "Google Patents":"patents.google.com/?q=", "Yahoo":"search.yahoo.com/search?p=",
 "Yandex":"yandex.com/search/?text=", "Baidu":"www.baidu.com/s?wd=",
 "Bing":"www.bing.com/search?q=", "Bing News":"www.bing.com/news/search?q=",
 "DuckDuckGo":"duckduckgo.com/?q=", "StartPage":"www.startpage.com/sp/search?query=",
 "Qwant":"www.qwant.com/?q=", "Brave":"search.brave.com/search?q="
}
LINKS={
 "Search":SEARCH,
 "Business":{"Recap":"www.courtlistener.com/?type=r&q=", "MuckrockFOIA":"www.muckrock.com/foi/list/?q=",
             "OpenCorporates":"opencorporates.com/companies?q=", "Open Secrets":"www.opensecrets.org/search?q=",
             "FOIA":"www.foia.gov/search.html?q=", "LittleSis":"littlesis.org/search?q="},
 "Documents":{"Google Books":"books.google.com/books?q=","Core":"core.ac.uk/search?q=",
              "Refseek":"www.refseek.com/search?q=","SlideShare":"www.slideshare.net/search/slideshow?searchfrom=header&q=",
              "ISSUU":"issuu.com/search?q=", "Scribd":"www.scribd.com/search?query="},
 "Images":{"Google Images":"www.google.com/search?tbm=isch&q=","Bing Images":"www.bing.com/images/search?q=",
           "Flickr Images":"www.flickr.com/search/?text=","Yandex Images":"yandex.com/images/search/?text=",
           "Tumblr Images":"www.tumblr.com/search/"},
 "Videos":{"Google Videos":"www.google.com/search?tbm=vid&q=","Bing Videos":"www.bing.com/videos/search?q=",
           "Yandex Videos":"yandex.com/video/search?text=", "YouTube Videos":"www.youtube.com/results?search_query=",
           "Vimeo Reverse":"vimeo.com/search?q=", "TV Archives":"archive.org/details/tv?q=",
           "Reddit Videos":"www.reddit.com/search/?type=media&q=", "TikTok Videos":"www.tiktok.com/search/video?q=",
           "Twitter Videos":"x.com/search?f=video&q=","Facebook Videos":"www.facebook.com/search/videos/?q="},
 "Facebook":{"Posts by Keyword":"www.facebook.com/search/posts/?q=",
             "Photos by Keyword":"www.facebook.com/search/photos/?q=",
             "Videos by Keyword":"www.facebook.com/search/videos/?q="},
 "LinkedIn":{"Company Search":"www.linkedin.com/search/results/companies/?keywords=",
             "Post Search":"www.linkedin.com/search/results/content/?keywords=",
             "Job Search":"www.linkedin.com/jobs/search/?keywords=",
             "Event Search":"www.linkedin.com/search/results/events/?keywords=",
             "School Search":"www.linkedin.com/search/results/schools/?keywords="},
 "Instagram":{"IG Hashtags":"www.instagram.com/explore/tags/","Threads Search":"www.threads.com/search?q="}
}
COMMUNITY={1:"www.reddit.com/search/?q=",2:"www.reddit.com/search/?q=title%3A",15:"www.reddit.com/search/?type=communities&q=",
   16:"imgur.com/search?q=",30:"www.tiktok.com/tag/",31:"www.tiktok.com/search?q=",32:"www.tiktok.com/search/video?q=",
   41:"www.ebay.com/sch/i.html?_nkw=",42:"www.ebay.com/sch/i.html?LH_Sold=1&LH_Complete=1&_nkw=",
   43:"www.ebay.com/sch/i.html?LH_Complete=1&_nkw=",51:"www.pinterest.com/search/pins/?q=",
   52:"www.pinterest.com/search/boards/?q=",72:"mastodon.social/tags/"}
PLATFORMS={"Twitter":"X / Twitter","Facebook":"Facebook","LinkedIn":"LinkedIn","Instagram":"Instagram"}

def action(page,i,label):
    def route(status,mode="",option="",description="",url=""):
        return dict(status=status,mode=mode,option=option,description=description,url=url)
    def provider(name):
        return route("Provider","search",name,"Search "+name+" in Fieldbook")
    def local(name):
        return route("Local","utility",name,"Open local converter")
    if (page,i) in orig.EMBEDS:
        name=orig.EMBEDS[page,i]
        if name=="KiwiSDR":
            return route("Provider","media",name,orig.EMBED_DESCRIPTION[name])
        return route("Provider","publication",name,orig.EMBED_DESCRIPTION[name])
    if (page,i) in orig.VERIFIED or (page,i) in orig.COLLECTIONS:
        name=orig.VERIFIED.get((page,i)) or orig.COLLECTIONS[page,i]
        return route("Provider","search",name,orig.CARDS[name][3])
    if (page,i) in DIRECT:
        name=DIRECT[page,i]
        return route("Provider","search",name,CARDS[name][3])
    upgraded=expand(page,i,label,route)
    if upgraded:return upgraded
    if page=="Search" and label=="Google News":return provider("News")
    if page=="Search" and label=="Google Date":return route("External","dates","","Date-filtered web search")
    if page=="Documents" and label=="Archive.org":return provider("Documents")
    if page=="Communities" and i==18:return provider("Discussion")
    if page=="Location":
        if i==1:return local("coordinates")
    if page=="Currencies":
        if i==2:return local("btcAddress")
        if i==3:return route("Provider","search","Prices","Coinbase BTC-USD spot quote")
        if 4<=i<=7:return route("Provider","search","Bitcoin","Public confirmed transaction totals. No owner information.")
        if 22<=i<=25:return route("Provider","convert",str(i),"Convert using the current Coinbase quote")
        if i in (9,14,16,17,18,19,20,21):
            chain={9:"bitcoin",14:"bitcoin",16:"ethereum",17:"bitcoin-cash",18:"litecoin",19:"bitcoin-sv",20:"dogecoin",21:"dash"}[i]
            return route("External","ledger","","Open a public explorer for the supplied address","https://blockchair.com/"+chain+"/address/")
    if page=="Videos":
        if i in (2,3,4,5,6):return local("youtube")
        if i==13:return route("Provider","search","YouTube","Public video metadata via oEmbed")
    if page=="Video":return route("Directory","media","Video","Choose an original video reference")
    if page=="Radio":
        if i<=4:return route("Provider","radio",str(i),"Radio Browser station search")
        return route("Directory","media",str(i),"Browse this broadcast category")
    if page=="API" and label=="Telnyx":
        return route("Requires credentials","phone","","Alternative service for enrolled US enterprise numbers only.")
    if page=="API" and label=="Twilio":
        return route("Requires credentials","phone","","Authorized carrier data only. Credentials and confirmation required.")
    if page=="Vehicle" and label in ("VINDecoderz","FaxVIN","CheckThatVIN","VINCheck","CycleVIN","CanadaVIN"):
        return route("Public alternative","search","Vehicle","NHTSA vehicle specifications only")
    prefix=COMMUNITY.get(i) if page=="Communities" else LINKS.get(page,{}).get(label)
    if prefix:return route("External","topic","","Open this public topic search and cite a selected result","https://"+prefix)
    if page in PLATFORMS or page=="Communities" and label in {"User Posts","User Comments","Media","Likes","User Items","Favorites","Comments","User Videos","User Saved","User Created"}:
        return route("Offline alternative","records",PLATFORMS.get(page,"Community"),"Filter your supplied CSV or JSON by field or term. No live profile lookup.")
    return route("Unavailable",description=reason(page,i,label))


def inspect_forms(root,manifest):
    rows=[]
    prior={}
    baseline={}
    review={}
    last_review={}
    excluded_before=set()
    baseline_file=root/"baseline-266.csv"
    if baseline_file.is_file() and hashlib.sha256(baseline_file.read_bytes()).hexdigest()=="ead8a1a27b860940aa1eb8e6e0f43db0088e56019fa71e1d3f30df6549b15bb5":
        with baseline_file.open(encoding="utf-8-sig",newline="") as src:
            excluded_before={(x["page"],int(x["number"])) for x in csv.DictReader(src) if x["outcome"]=="Excluded"}
    last_file=root/"coverage-281.csv"
    if last_file.is_file() and hashlib.sha256(last_file.read_bytes()).hexdigest()=="bb2f07d080ab712611db94e86bafa88b1d04b42f076dd64a55bc769031d2e88b":
        with last_file.open(encoding="utf-8-sig",newline="") as src:
            last_review={(r["page"],int(r["number"])):r["status"] for r in csv.DictReader(src)}
    snapshot=root/"coverage-283.csv"
    if snapshot.is_file() and hashlib.sha256(snapshot.read_bytes()).hexdigest()=="6f907602c81efe4109ffc7309ba831c37fe34ae026d35bb02c8c14d1b0eea38d":
        with snapshot.open(encoding="utf-8-sig",newline="") as src:
            review={(r["page"],int(r["number"])):r["status"] for r in csv.DictReader(src)}
    latest=root/"coverage-312.csv"
    if latest.is_file() and hashlib.sha256(latest.read_bytes()).hexdigest()=="8fdb22e09936ca628736f0781d7987f4fd326e99df98ec0c2b4b0c27ad3eef07":
        with latest.open(encoding="utf-8-sig",newline="") as src:
            baseline={(r["page"],int(r["number"])):r["status"] for r in csv.DictReader(src)}
    path=root/"coverage-before.csv"
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()=="6fc86ca15582f996f151f5d5ff3b99568ff0c8fd16dbca2c66cf2dba49eb39da":
        with path.open(encoding="utf-8-sig",newline="") as src:
            prior={(row["page"],int(row["number"])):row["status"] for row in csv.DictReader(src)}
    for f in manifest["files"]:
        if f["group"]!="Pages":continue
        path=root/f["path"]
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=f["sha256"]:raise ValueError(path.name+" failed integrity check")
        parser=FormList()
        parser.feed(raw.decode("utf8"))
        parser.finish()
        if len(parser.forms)!=f["forms"]:raise ValueError(path.name+" count mismatch")
        for i,item in enumerate(parser.forms,1):
            page=path.stem
            if page=="Radio" and i>6:
                item["label"]=(["Directory","Aviation","Rail","Amateur","Marine","Other"][(i-7)//2]+(" by state" if i%2 else " by country"))
            route=action(page,i,item["label"])
            audit=dict(original_action="", original_task="", outcome="", needed_key="", original_note="")
            if last_review.get((page,i))=="Unavailable":
                audit=original_audit.review(page,i,item["label"],route["description"])
                if audit["outcome"]!="Live":
                    route["description"]=audit["original_note"]
            fallback=""
            if not audit["original_action"] and route["status"]=="Unavailable" and not any(word in route["description"] for word in ["breach","credential"]):
                fallback={"Name":"name","Username":"username","Address":"address","Telephone":"phone",
                          "Email":"email","Vehicle":"plate" if i<=4 else "vehicle"}.get(page,"")
                if page=="Communities" and "username" in item["controls"].lower():fallback="username"
            delivery=route["mode"]
            inside=route["option"]=="KiwiSDR" or delivery in {"publication","search","utility","convert","radio","phone","records","signals","evidence"}
            rows.append(dict(page=page,number=i,inside=inside,excluded_before=(page,i) in excluded_before,last_review=last_review.get((page,i),""),
                             related="" if audit["original_action"] else RELATED.get((page,i),""),review=review.get((page,i),""),
                             live=orig.LIVE_FORMS.get((page,i),orig.COLLECTIONS.get((page,i),DIRECT.get((page,i),""))),alternative=ALTERNATIVES.get((page,i),""),baseline=baseline.get((page,i),""),previous=prior.get((page,i),""),fallback=fallback,**audit,**item,**route))
    return rows
