"""Fixed public catalog endpoints. The original URL is only a search term."""
from datetime import datetime, timezone
import os
import re
from urllib.parse import urlsplit, urlunsplit, quote
from fieldbook.cases.references import video_id


def public_page(value):
    if "://" not in value:value="https://"+value
    u=urlsplit(value)
    host=(u.hostname or "").encode("idna").decode().lower()
    if (u.scheme not in ("http","https") or u.netloc.lower()!=u.hostname
        or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",host)
        or host.endswith((".local",".internal",".localhost",".test",".invalid",".onion",".home",".lan"))
        or any(c in value for c in "*\\?#") or any(c.isspace() or ord(c)<32 for c in value)):
        raise ValueError("page")
    return urlunsplit((u.scheme,host,u.path or "/","",""))


def wayback(q,stamp="",video=False):
    from fieldbook.providers.sources import row,fetch
    original="https://www.youtube.com/watch?v="+video_id(q) if video else public_page(q)
    params={"url":original}
    if stamp:
        try:params["timestamp"]=datetime.strptime(stamp,"%Y-%m-%d").strftime("%Y%m%d")
        except ValueError:raise ValueError("date")
    data=fetch("https://archive.org/wayback/available",params)
    hit=data["archived_snapshots"].get("closest")
    if not hit or hit.get("available") is not True:return
    link=urlsplit(hit["url"])
    if link.netloc!="web.archive.org" or not link.path.startswith("/web/") or link.scheme not in {"http","https"}:
        raise ValueError()
    when=datetime.strptime(hit["timestamp"],"%Y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M:%S UTC")
    yield dict(row("Archived page · "+when,link._replace(scheme="https").geturl(),original,
                   "Archive HTTP status "+str(hit["status"]),"Closest capture, not a publication date"),
               captured=when,requested_date=stamp,original=original,domains=[urlsplit(original).hostname])


def learn(q):
    from fieldbook.providers.sources import row,fetch
    data=fetch("https://learn.microsoft.com/api/search",{"search":q,"locale":"en-us","$top":6})
    for entry in data["results"][:6]:
        if urlsplit(entry["url"]).netloc=="learn.microsoft.com":
            yield row(entry["title"],entry["url"],entry.get("description"))


def channel(q):
    from fieldbook.providers.sources import row,fetch
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",q):raise ValueError("channel")
    doc=fetch("https://www.youtube.com/feeds/videos.xml",{"channel_id":q},rss=True)
    for entry in doc.findall("{*}entry")[:10]:
        vid=video_id(entry.findtext("{*}videoId") or "")
        yield dict(row(entry.findtext("{*}title"),"https://www.youtube.com/watch?v="+vid,
                       entry.findtext("{*}published")),video_id=vid,channel_id=q)


def video_data(q,term=None):
    from fieldbook.providers.sources import row,fetch
    vid=video_id(q)
    from fieldbook.accounts import provider_keys
    key=provider_keys.read("YOUTUBE_API_KEY")
    if not key:raise ValueError("key")
    page="https://www.youtube.com/watch?v="+vid
    if term is not None:
        params={"part":"snippet","videoId":vid,"maxResults":12,"textFormat":"plainText","order":"relevance"}
        if term.strip():params["searchTerms"]=term.strip()
        data=fetch("https://www.googleapis.com/youtube/v3/commentThreads",params,api_header=("X-Goog-Api-Key",key))
        for item in data["items"][:12]:
            comment=item["snippet"]["topLevelComment"]
            snippet=comment["snippet"]
            yield dict(row("Public comment · "+snippet["publishedAt"],page+"&lc="+quote(comment["id"],safe=""),
                           snippet["textDisplay"]),video_id=vid,published=snippet["publishedAt"],filter_term=term)
        return
    data=fetch("https://www.googleapis.com/youtube/v3/videos",{"part":"contentDetails,snippet","id":vid},
               api_header=("X-Goog-Api-Key",key))
    for item in data["items"][:1]:
        details=item["contentDetails"]
        regions=details.get("regionRestriction",{})
        message="No region list supplied"
        if "allowed" in regions:
            message="Allowed only in "+", ".join(regions["allowed"]) if regions["allowed"] else "Blocked in all regions"
        elif "blocked" in regions:
            message="Blocked in "+", ".join(regions["blocked"]) if regions["blocked"] else "No blocked regions listed"
        yield dict(row(item["snippet"]["title"],page,message,details.get("duration")),
                   video_id=vid,region_restriction=regions,ratings=details.get("contentRating",{}))


def latest_complaints():
    """A bounded optional sample. No user phone is submitted to this API."""
    from fieldbook.providers.sources import fetch
    key=os.getenv("FTC_API_KEY","").strip()
    if not key:raise ValueError("ftckey")
    data=fetch("https://api.ftc.gov/v0/dnc-complaints",{"items_per_page":50,"sort_order":"DESC"},
               api_header=("X-Api-Key",key))
    return [x["attributes"] for x in data["data"][:50]]


def arquivo(q):
    from fieldbook.providers.sources import row,fetch
    original=public_page(q)
    data=fetch("https://arquivo.pt/textsearch",dict(versionHistory=original,maxItems=8))
    for item in data["response_items"][:8]:
        page=item["linkToArchive"]
        if urlsplit(page).netloc!="arquivo.pt" or not page.startswith("https://arquivo.pt/wayback/"):continue
        date=datetime.strptime(item["tstamp"],"%Y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M:%S UTC")
        result=dict(row(item.get("title") or original,page,date,item.get("mimeType"),"Archived version"),
                    captured=date,original=original,domains=[urlsplit(original).hostname])
        screenshot=item.get("linkToScreenshot") or ""
        if screenshot.startswith("https://arquivo.pt/screenshot?url="):result["screenshot"]=screenshot
        yield result


def first_seen(q):
    from fieldbook.providers.sources import row,fetch,bitcoin_address
    bitcoin_address(q)
    url="https://blockchain.info/q/addressfirstseen/"+q
    epoch=fetch(url)
    if epoch==0:return
    if type(epoch)!=int or epoch<1231006505:raise ValueError()
    date=datetime.fromtimestamp(epoch,timezone.utc).isoformat(timespec="seconds")
    yield dict(row("First recorded activity",url,date,"Not a wallet creation or owner record"),first_seen=date)


def topics(q,comments,order):
    from fieldbook.providers.sources import row,fetch
    endpoint="comment" if comments else "submission"
    data=fetch("https://api.pullpush.io/reddit/search/"+endpoint+"/",dict(q=q,sort=order,size=12),timeout=20)
    if data.get("error"):raise ValueError()
    for item in data["data"][:12]:
        path=item.get("permalink") or ""
        if not re.fullmatch(r"/r/[\w.-]+/comments/[a-zA-Z0-9]+/[^\s?#\\]*",path):continue
        text=(item.get("body" if comments else "selftext") or "").strip()
        if text in ("[deleted]","[removed]") or item.get("removed_by_category"):continue
        date=datetime.fromtimestamp(int(item["created_utc"]),timezone.utc).isoformat(timespec="seconds")
        yield dict(row("Public discussion" if comments else item.get("title"),"https://www.reddit.com"+path,
                       date,text[:550]),published=date,provider_note="Archived index. Verify the current discussion before citing.")
