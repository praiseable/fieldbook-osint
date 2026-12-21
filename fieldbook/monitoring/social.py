"""Read-only social coverage. Explicit public topics, indexed references and authorized APIs."""
from fieldbook import ROOT
import base64
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import html
import json
import os
import re
import secrets
from threading import Lock
from time import monotonic, time
from urllib.error import HTTPError
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, build_opener

from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict

from fieldbook.access import dpapi
from fieldbook.monitoring import pulse
from fieldbook.providers import sources

NETWORKS = {
    "x": ("X", "x.com", "Recent public posts matching your topic", ["X_BEARER_TOKEN"]),
    "facebook": ("Facebook", "facebook.com", "Published posts on an authorized Page",
                 ["FACEBOOK_PAGE_ID","FACEBOOK_PAGE_TOKEN"]),
    "instagram": ("Instagram", "instagram.com", "Media on an authorized professional account",
                  ["INSTAGRAM_USER_ID","INSTAGRAM_ACCESS_TOKEN"]),
    "reddit": ("Reddit", "reddit.com", "Recent public submissions via approved app access",
               ["REDDIT_USERNAME","REDDIT_CLIENT_ID","REDDIT_CLIENT_SECRET"]),
    "tiktok": ("TikTok", "tiktok.com", "Public videos on an authorized account", ["TIKTOK_ACCESS_TOKEN"]),
}
ADDITIONAL = {
    "hashtag_instagram": ("Instagram hashtag", "instagram.com", "Approved recent public hashtag media",
                          ["IG_HASHTAG_USER_ID","IG_HASHTAG_ACCESS_TOKEN"]),
    "research_tiktok": ("TikTok Research", "tiktok.com", "Approved research projects · delayed video data",
                        ["TIKTOK_RESEARCH_CLIENT_KEY","TIKTOK_RESEARCH_CLIENT_SECRET"]),
}
CONNECTIONS = {**NETWORKS,**ADDITIONAL}
KEYS = {prefix+k for k in NETWORKS for prefix in ("index_","api_")}|set(ADDITIONAL)
_LOCK = Lock()
_CACHE = OrderedDict()
_COOLDOWN = {}
_GATES = {k:Lock() for k in KEYS}
_POOL = ThreadPoolExecutor(max_workers=5,thread_name_prefix="social-reader")
_REDDIT = {}
_RESEARCH = {}
def source_name(key):
    if key in ADDITIONAL:
        return ADDITIONAL[key][0]
    prefix,network=key.split("_",1)
    name=NETWORKS[network][0]
    if prefix=="api":
        return name+" API"
    return "Reddit via Hacker News" if network=="reddit" else name+" via Google News"

def _path(network):
    if network not in CONNECTIONS:
        raise HTTPException(404,"Unknown network.")
    return ROOT/(".fieldbook-social-"+network+".dpapi")

def credentials(network):
    path=_path(network)
    local={}
    if path.is_file():
        try:
            record=json.loads(dpapi(path.read_bytes(),True))
            if record["network"]==network:
                local=record["values"]
        except (ValueError,OSError,KeyError,TypeError):
            pass
    return {key:(os.environ.get(key) or local.get(key,"")).strip() for key in CONNECTIONS[network][3]}

def catalog(all_connections=False):
    result={}
    for key,(label,domain,scope,fields) in CONNECTIONS.items():
        cfg=credentials(key)
        result[key]=dict(label=label,domain=domain,scope=scope,fields=fields,
                         configured=all(cfg.values()),stored=_path(key).is_file(),
                         environment=[k for k in fields if os.environ.get(k,"").strip()])
    if all_connections:
        return result
    for key in ADDITIONAL:
        result[key.split("_")[1]]["extra"]=dict(result.pop(key),key=key)
    return result

class Connection(BaseModel):
    model_config=ConfigDict(extra="forbid")
    values:dict[str,str]=Field(default_factory=dict,max_length=4)
    remove:bool=False

def _validate(key,value):
    if key in {"FACEBOOK_PAGE_ID","INSTAGRAM_USER_ID"}:
        return bool(re.fullmatch(r"[0-9]{3,30}",value))
    if key=="REDDIT_USERNAME":
        return bool(re.fullmatch(r"[a-zA-Z0-9_-]{2,32}",value))
    return bool(re.fullmatch(r"[!-~]{3,5000}",value))

def configure(network:str,x:Connection):
    path=_path(network)
    fields=CONNECTIONS[network][3]
    with _LOCK:
        if x.remove:
            path.unlink(missing_ok=True)
        else:
            required={k for k in fields if not os.environ.get(k,"").strip()}
            if not required or set(x.values)!=required or not all(_validate(k,v) for k,v in x.values.items()):
                raise HTTPException(422,"Fill all local fields. Check numeric IDs and remove spaces from tokens.")
            raw=json.dumps(dict(network=network,values=x.values)).encode("ascii")
            tmp=path.with_name(".fieldbook-social-"+secrets.token_hex(12)+".dpapi")
            try:
                encrypted=dpapi(raw)
                if dpapi(encrypted,True)!=raw:
                    raise ValueError()
                with tmp.open("xb") as f:
                    f.write(encrypted)
                tmp.replace(path)
            except (ValueError,OSError):
                raise HTTPException(500,"Windows could not protect this connection.")
            finally:
                tmp.unlink(missing_ok=True)
        _CACHE.clear()
        _REDDIT.clear()
        _RESEARCH.clear()
    return catalog(True)[network]

class Search(BaseModel):
    model_config=ConfigDict(extra="forbid")
    social:list[str]=Field(min_length=1,max_length=5)
    topic:str=Field(default="",max_length=90)

def validate(keys,topic):
    if set(keys)-KEYS or len(keys)!=len({k.split("_")[1] for k in keys}):
        raise HTTPException(422,"Select one source per platform.")
    topic=pulse.clean(topic)
    if topic and (not re.fullmatch(r"[\w #\-]{2,90}",topic) or not any(c.isalpha() for c in topic)
                  or re.search(r"\d{7}",topic) or topic.startswith("-")):
        raise HTTPException(422,"Use a public topic with words or a hashtag. Leave out URLs, handles and phone numbers.")
    if "api_x" in keys and not topic:
        raise HTTPException(422,"X recent search needs a public topic.")
    if "hashtag_instagram" in keys and not re.fullmatch(r"#?\w{1,70}",topic):
        raise HTTPException(422,"Instagram hashtag search needs a single hashtag without spaces.")
    if "research_tiktok" in keys and (not topic or (topic.startswith("#") and not re.fullmatch(r"#\w+",topic))):
        raise HTTPException(422,"TikTok Research needs a keyword or one hashtag.")
    return topic

def _host(link):
    return (urlsplit(link).hostname or "").lower() if link and pulse.link(link) else ""

def _row(key,title,link,published,*,origin,metrics=None,ref="",publisher="",ident=""):
    prefix,network=key.split("_")
    label,domain=NETWORKS[network][:2]
    host=_host(link)
    if prefix=="index" and network!="reddit":
        allowed=host=="news.google.com"
    else:
        allowed=host in {domain,"www."+domain,"m."+domain,"old."+domain}
    title=pulse.clean(html.unescape(title or ""))[:600]
    if not title or not allowed or not link.startswith("https://"):
        return None
    metrics={k:v for k,v in (metrics or {}).items() if type(v) is int and v>=0}
    return dict(feed=key,platform=label,publisher=publisher or domain,title=title,url=link,
                published=pulse.stamp(published or ""),collected=pulse.now(),volume="",
                origin=origin,metrics=metrics,reference=ref,external_id=str(ident or link)[:3000])

def _indexed(network,topic):
    key="index_"+network
    domain=NETWORKS[network][1]
    if network=="reddit":
        # These are public submissions referring to Reddit. They are never counted as Reddit API reads.
        data=sources.fetch("https://hn.algolia.com/api/v1/search_by_date",{
            "query":"reddit.com"+(" "+topic.lstrip("#") if topic else ""),
            "restrictSearchableAttributes":"url,title" if topic else "url","tags":"story",
            "hitsPerPage":100,"numericFilters":"created_at_i>"+str(int(time())-604800)},timeout=12)
        seen=set()
        for hit in data["hits"]:
            url=hit.get("url") or ""
            if _host(url) not in {"reddit.com","www.reddit.com","old.reddit.com","m.reddit.com"}:
                continue
            match=re.match(r"^/r/([A-Za-z0-9_]+)/comments/([A-Za-z0-9]+)(?:/|$)",urlsplit(url).path)
            if not match or match[2] in seen or not str(hit.get("objectID","")).isdigit():
                continue
            seen.add(match[2])
            ref="https://news.ycombinator.com/item?id="+str(hit["objectID"])
            yield _row(key,hit.get("title"),"https://www.reddit.com/r/"+match[1]+"/comments/"+match[2]+"/",
                       hit.get("created_at"),publisher="r/"+match[1],ident=match[2],ref=ref,
                       origin="Hacker News submission title and share time. Reddit discussion link only.")
        return
    query="site:"+domain+(" "+topic if topic else "")+" when:7d"
    root=sources.fetch("https://news.google.com/rss/search",
        {"q":query,"hl":"en-US","gl":"US","ceid":"US:en"},rss=True,timeout=12)
    if root.find("channel") is None:
        raise ValueError()
    for entry in root.findall("channel/item")[:100]:
        source=entry.find("source")
        if source is None or _host(source.get("url","")) not in {domain,"www."+domain}:
            continue
        title=(entry.findtext("title") or "").removesuffix(" - "+(source.text or ""))
        yield _row(key,title,(entry.findtext("link") or "").strip(),entry.findtext("pubDate"),
                   origin="Google News indexed title and date for "+domain+". Coverage can be delayed.",
                   ident=entry.findtext("guid"))

class ProviderIssue(Exception):
    pass

def _reddit(cfg,topic,*,field=""):
    user_agent="windows:fieldbook.case.monitor:v1.0 (by /u/"+cfg["REDDIT_USERNAME"]+")"
    fingerprint=sha256(json.dumps(cfg,sort_keys=True).encode()).digest()
    def request(url,auth,body=None):
        req=Request(url,data=body,headers={"User-Agent":user_agent,"Authorization":auth,
                                        "Content-Type":"application/x-www-form-urlencoded"})
        with build_opener(sources.NoRedirect).open(req,timeout=12) as res:
            data=res.read(2000001)
        if len(data)>2000000:
            raise ValueError()
        return json.loads(data)
    with _LOCK:
        token,until=_REDDIT.get(fingerprint,("",0))
    if monotonic()>=until:
        basic=base64.b64encode((cfg["REDDIT_CLIENT_ID"]+":"+cfg["REDDIT_CLIENT_SECRET"]).encode()).decode()
        r=request("https://www.reddit.com/api/v1/access_token","Basic "+basic,b"grant_type=client_credentials")
        token=r.get("access_token")
        if not token:
            raise ProviderIssue("Reddit denied application access. Check the approved app.")
        with _LOCK:
            _REDDIT[fingerprint]=(token,monotonic()+max(0,int(r.get("expires_in",3600))-60))
    params={"limit":50,"raw_json":1}
    if topic:
        params.update(q='"'+topic+'"',sort="new",t="week",type="link")
    if field in ("title","site","url","video","terms"):
        prefix={"terms":"","title":"title:","site":"site:","url":"url:","video":"site:v.redd.it AND "}[field]
        params.update(q=prefix+(topic if field in ("site","url") else '"'+topic+'"'),sort="relevance",t="all",type="link")
    if field=="communities":
        params=dict(q=topic,limit=15,include_over_18="false",raw_json=1)
    endpoint="subreddits/search" if field=="communities" else "search" if topic else "r/popular/new"
    url="https://oauth.reddit.com/"+endpoint+"?"+urlencode(params)
    result=request(url,"Bearer "+token)
    for hit in result["data"]["children"]:
        d=hit["data"]
        if field=="communities":
            name=d.get("display_name","")
            if (hit.get("kind")=="t5" and d.get("subreddit_type")=="public" and not d.get("over18")
                    and re.fullmatch("[a-zA-Z0-9_]{2,30}",name)):
                yield _row("api_reddit",d.get("title") or name,"https://www.reddit.com/r/"+name+"/","",
                           publisher="r/"+name,origin="Reddit Data API · public community",ident=name)
            continue
        path=d.get("permalink","")
        if (hit.get("kind")!="t3" or not path.startswith("/r/") or d.get("over_18")
                or d.get("removed_by_category") or d.get("subreddit_type") in {"private","employees_only"}):
            continue
        yield _row("api_reddit",d.get("title"),"https://www.reddit.com"+path,_epoch(d.get("created_utc")),
                   publisher="r/"+d["subreddit"],origin="Reddit Data API · public submission",
                   metrics={"Score":d.get("score"),"Comments":d.get("num_comments")},ident=d["id"])

def _epoch(value):
    if isinstance(value,(int,float)) or str(value).isdigit():
        return datetime.fromtimestamp(int(value),timezone.utc).isoformat()
    return ""

def _instagram_tag(topic,cfg):
    token=cfg["IG_HASHTAG_ACCESS_TOKEN"]
    user=cfg["IG_HASHTAG_USER_ID"]
    graph="https://graph.facebook.com/v27.0/"
    found=sources.fetch(graph+"ig_hashtag_search",{"user_id":user,"q":topic.lstrip("#")},bearer=token,timeout=12)
    if not found["data"]:
        return
    tag=found["data"][0]["id"]
    if not re.fullmatch(r"[0-9]+",tag):
        raise ValueError()
    params={"user_id":user,"fields":"id,caption,media_type,timestamp,permalink,like_count,comments_count","limit":50}
    result=sources.fetch(graph+tag+"/recent_media",params,bearer=token,timeout=12)
    for item in result["data"]:
        stamp=item.get("timestamp","")
        yield _row("hashtag_instagram",item.get("caption") or item.get("media_type") or "Hashtag media",
                   item.get("permalink",""),_epoch(stamp) if str(stamp).isdigit() else stamp,ident=item["id"],
                   origin="Instagram Graph API · recent hashtag media",
                   metrics={"Likes":item.get("like_count"),"Comments":item.get("comments_count")})

def _research_token(cfg):
    fingerprint=sha256(json.dumps(cfg,sort_keys=True).encode()).digest()
    with _LOCK:
        token,until=_RESEARCH.get(fingerprint,("",0))
    if until>monotonic():
        return token
    body=urlencode(dict(client_key=cfg["TIKTOK_RESEARCH_CLIENT_KEY"],client_secret=cfg["TIKTOK_RESEARCH_CLIENT_SECRET"],
                        grant_type="client_credentials")).encode()
    req=Request("https://open.tiktokapis.com/v2/oauth/token/",data=body,
                headers={"Content-Type":"application/x-www-form-urlencoded"})
    with build_opener(sources.NoRedirect).open(req,timeout=12) as res:
        result=json.loads(res.read(32000))
    if not result.get("access_token"):
        raise ProviderIssue("Check the approved TikTok Research application.")
    with _LOCK:
        _RESEARCH[fingerprint]=(result["access_token"],monotonic()+max(0,int(result.get("expires_in",7200))-90))
    return result["access_token"]

def _tiktok_query(topic,cfg):
    end=datetime.now(timezone.utc).date()
    field="hashtag_name" if topic.startswith("#") else "keyword"
    body={"query":{"and":[{"operation":"EQ","field_name":field,"field_values":[topic.lstrip("#")]}]},
          "start_date":(end-timedelta(days=6)).strftime("%Y%m%d"),"end_date":end.strftime("%Y%m%d"),"max_count":50}
    fields="id,video_description,create_time,like_count,view_count,comment_count,share_count"
    result=sources.fetch("https://open.tiktokapis.com/v2/research/video/query/",{"fields":fields},
                         bearer=_research_token(cfg),timeout=12,json_body=body)
    if result.get("error",{}).get("code","ok")!="ok":
        raise ProviderIssue("Check TikTok research.data.basic approval and quota.")
    for item in result["data"]["videos"]:
        ident=str(item["id"])
        if not ident.isdigit():
            continue
        yield _row("research_tiktok",item.get("video_description") or "Video "+ident,
                   "https://www.tiktok.com/player/v1/"+ident,_epoch(item.get("create_time")),
                   origin="TikTok Research API · archived video data with reporting delays",ident=ident,
                   metrics={s.title()+"s":item.get(s+"_count") for s in ("view","like","comment","share")})

def _direct(network,topic,cfg,*,media_filter=""):
    if not all(cfg.values()):
        raise ProviderIssue("Connection required. Add credentials in Social monitoring.")
    if not all(_validate(k,v) for k,v in cfg.items()):
        raise ProviderIssue("Check the connection settings.")
    if network=="hashtag_instagram":
        yield from _instagram_tag(topic,cfg)
        return
    if network=="research_tiktok":
        yield from _tiktok_query(topic,cfg)
        return
    if network=="reddit":
        yield from _reddit(cfg,topic)
        return
    key="api_"+network
    if network=="x":
        result=sources.fetch("https://api.x.com/2/tweets/search/recent",{
            "query":'"'+topic+'" -is:retweet'+{"image":" has:media","video":" has:videos","":""}[media_filter],"tweet.fields":"created_at,public_metrics","max_results":25},
            bearer=cfg["X_BEARER_TOKEN"],timeout=12)
        if "data" not in result and result.get("meta",{}).get("result_count")!=0:
            raise ProviderIssue("X could not complete the search. Check access and credits.")
        for post in result.get("data",[]):
            if not str(post["id"]).isdigit():
                continue
            m=post.get("public_metrics",{})
            yield _row(key,post["text"],"https://x.com/i/web/status/"+post["id"],post.get("created_at"),
                       origin="X API · recent public post",ident=post["id"],
                       metrics={"Likes":m.get("like_count"),"Replies":m.get("reply_count"),"Reposts":m.get("retweet_count")})
        return
    if network=="tiktok":
        result=sources.fetch("https://open.tiktokapis.com/v2/video/list/",
            {"fields":"id,title,video_description,share_url,create_time,view_count,like_count,comment_count,share_count"},
            bearer=cfg["TIKTOK_ACCESS_TOKEN"],timeout=12,json_body={"max_count":20})
        if result.get("error",{}).get("code","ok")!="ok":
            raise ProviderIssue("TikTok rejected this connection. Check video.list and token expiry.")
        for post in result["data"]["videos"]:
            yield _row(key,post.get("video_description") or post.get("title") or "Video "+post["id"],
                       post.get("share_url","").split("?")[0],_epoch(post.get("create_time")),
                       origin="TikTok Display API · authorized public video",ident=post["id"],
                       metrics={s.title()+"s":post.get(s+"_count") for s in ("view","like","comment","share")})
        return
    facebook=network=="facebook"
    if facebook:
        url="https://graph.facebook.com/v27.0/"+cfg["FACEBOOK_PAGE_ID"]+"/published_posts"
        token=cfg["FACEBOOK_PAGE_TOKEN"]
        fields="id,message,created_time,permalink_url"
    else:
        url="https://graph.instagram.com/v27.0/"+cfg["INSTAGRAM_USER_ID"]+"/media"
        token=cfg["INSTAGRAM_ACCESS_TOKEN"]
        fields="id,caption,media_type,permalink,timestamp,like_count,comments_count"
    result=sources.fetch(url,{"fields":fields,"limit":50},bearer=token,timeout=12)
    if "error" in result:
        raise ProviderIssue("Meta denied this request. Check the permissions and account ID.")
    for item in result["data"]:
        yield _row(key,item.get("message" if facebook else "caption") or item.get("media_type") or "Published Page post",
                   item.get("permalink_url" if facebook else "permalink",""),
                   item.get("created_time" if facebook else "timestamp"),ident=item["id"],
                   origin="Facebook Graph API · authorized Page" if facebook else "Instagram API · authorized media",
                   metrics={"Likes":item.get("like_count"),"Comments":item.get("comments_count")})


def _read(key,topic):
    prefix,network=key.split("_")
    with _GATES[key]:
        connection=key if key in ADDITIONAL else network
        cfg=credentials(connection) if prefix!="index" else {}
        fingerprint=sha256(json.dumps([key,topic,cfg],sort_keys=True).encode()).digest()
        with _LOCK:
            cached=_CACHE.get(fingerprint)
            if cached and cached[0]>monotonic():
                return cached[1],dict(cached[2],cached=True)
            paused=_COOLDOWN.get(key,0)>monotonic()
        rows,error=[], ""
        try:
            if paused:
                raise ProviderIssue("Rate limited. Waiting for the provider’s retry window.")
            source=_direct(connection,topic,cfg) if prefix!="index" else _indexed(network,topic)
            unique={row["external_id"]:row for row in source if row}
            rows=sorted(unique.values(),key=lambda r:r["published"],reverse=True)
        except ProviderIssue as e:
            error=str(e)
        except HTTPError as e:
            if e.code==429:
                wait=(e.headers or {}).get("Retry-After","")
                delay=int(wait) if wait.isdigit() and len(wait)<9 else 900
                with _LOCK:
                    _COOLDOWN[key]=monotonic()+max(delay,60)
                error="HTTP 429 · Rate limited. Retrying after cooldown."
            elif prefix!="index" and e.code in (400,401,403):
                error=f"HTTP {e.code} · Check credentials, permissions and API approval."
            elif prefix!="index" and e.code==402:
                error="API credits required."
            else:
                error=f"HTTP {e.code} · Source unavailable."
        except OSError:
            error="Could not connect to this source."
        except Exception:
            error="Unreadable response. No records imported."
        status=dict(key=key,checked=pulse.now(),count=len(rows),cached=False,error=error)
        with _LOCK:
            _CACHE[fingerprint]=(monotonic()+(60 if error else 300),rows,status)
            while len(_CACHE)>80:
                _CACHE.popitem(last=False)
        return rows,status

def collect(keys,topic="",terms=""):
    topic=validate(keys,topic)
    words=[w.strip().casefold() for w in terms.split(",") if w.strip()]
    rows,checks=[],[]
    for batch,status in _POOL.map(lambda k:_read(k,topic),keys):
        local_topic=status["key"] in {"api_facebook","api_instagram","api_tiktok"}
        filtered=[row for row in batch if (not local_topic or topic.casefold() in row["title"].casefold())
                  and (not words or any(w in row["title"].casefold() for w in words))]
        rows.extend(filtered)
        checks.append(dict(status,matched=len(filtered)))
    return rows,checks

def recent_row(fingerprint):
    with _LOCK:
        batches=[rows for until,rows,status in _CACHE.values() if until+600>monotonic()]
    for batch in reversed(batches):
        for row in batch:
            if pulse.identity(row)==fingerprint:
                return row
    raise HTTPException(409,"Result expired. Refresh social coverage before saving.")

def install(app):
    app.post("/api/monitor/connections/{network}")(configure)

    @app.post("/api/monitor/social")
    def review(x:Search):
        rows,checks=collect(x.social,x.topic)
        return dict(rows=[pulse.annotate(dict(r,id=i,saved=None,fingerprint=pulse.identity(r))) for i,r in enumerate(rows,1)],checks=checks)

