"""One original ZIP operation per request. Public sources only, no imported scripts or archive secrets."""
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import math
import re
from urllib.parse import parse_qs, quote, urlsplit

from fieldbook.providers.publication_reader import excerpt
from fieldbook.cases.references import bitcoin_address

RESTORED = {("Communities", 48): "PinterestFeed", ("Username", 16): "GravatarPage"}
FORM_SOURCES = {
    ("Business", 11): "LittleSisOrg", ("Business", 25): "LittleSisOrg",
    ("Communities", 26): "ForumArchive",
    ("Currencies", 9): "BlockchainAddress",
    ("Documents", 30): "BookVolumes", ("Images", 17): "FlickrTags",
    ("Search", 9): "BingPages", ("Search", 10): "BingNews",
    ("Images", 11): "BingPictures", ("Videos", 17): "BingClips",
    ("Videos", 26): "TVNews", ("Location", 26): "KartaPhotos",
}
CARDS = {
    "GravatarPage": ("Gravatar", "Published Gravatar slug", "wordpress",
                     "Open one known public Gravatar by name. Shows the published display name and card link only."),
    "PinterestFeed": ("Pinterest", "Published Pinterest name", "nasa",
                      "Read the published Pinterest page and its recent public pins from the publisher feed."),
    "LittleSisOrg": ("LittleSis", "Organization name", "Microsoft",
                     "Search LittleSis for public organizations. Only organization summaries are shown."),
    "ForumArchive": ("4plebs", "Public topic", "climate",
                     "Read public thread references matching a topic, oldest first. Text only, no deleted posts, names or media."),
    "BlockchainAddress": ("Blockchain.com", "Bitcoin address", "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
                          "Read address totals in BTC and the transaction count from Blockchain.com."),
    "BookVolumes": ("Google Books", "Book title or subject", "climate",
                    "Read Google Books volume titles, authors, publication dates and excerpts."),
    "FlickrTags": ("Flickr", "Public photo tags", "moon",
                   "Show recent Flickr photos matching all tags from the public feed. This feed is limited to recent uploads."),
    "BingPages": ("Bing", "Public search phrase", "NASA",
                  "Search the original quoted phrase on Bing and read the web result feed."),
    "BingNews": ("Bing News", "Public news phrase", "climate",
                 "Search Bing News for the quoted phrase. Review headlines, dates, excerpts and citations."),
    "BingPictures": ("Bing Images", "Image topic", "NASA",
                     "Search public image results and review titles and source pages. No images are downloaded."),
    "BingClips": ("Bing Videos", "Video topic", "NASA",
                  "Read public video matches from Bing with their titles and source links."),
    "TVNews": ("Internet Archive", "TV news keywords", "climate",
               "Search the Internet Archive TV News collection for broadcasts by indexed metadata. No transcript claims."),
    "KartaPhotos": ("KartaView", "Latitude, longitude", "48.8584, 2.2945",
                    "List processed, blurred KartaView street photos within 200 m of a public landmark with capture date and distance."),
}
ERRORS = {
    "zip_response": "This provider returned an unexpected response. No result was verified.",
    "zip_topic": "Enter a plain public topic or title. URLs, advanced search operators and lists are not supported.",
    "zip_coords": "Enter a valid latitude and longitude separated by a comma, for example 48.8584, 2.2945.",
    "zip_map": "No verified imagery was returned for this location.",
}


def words(value):
    if (not re.fullmatch(r"[\w][\w .’'&-]{1,89}", value) or ".." in value
            or re.search(r"\b(?:AND|OR|NOT)\b", value)):
        raise ValueError("zip_topic")
    return " ".join(value.split())


def public_link(value):
    if not isinstance(value, str) or re.search(r"[\s\\\x00-\x1f]", value) or len(value) > 1450:
        return ""
    try:
        p = urlsplit(value)
        if (p.scheme != "https" or p.username is not None or p.password is not None or p.port
                or not p.hostname or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,63}", p.hostname)):
            return ""
    except ValueError:
        return ""
    return value


def handle(query):
    from fieldbook.providers.original_sources import publisher
    name = publisher(r"@?([a-zA-Z0-9][a-zA-Z0-9_-]{1,49})", query).lower()
    if re.fullmatch("[0-9a-f]{32}", name):
        raise ValueError("publisher")
    return name


def gravatar(query):
    from fieldbook.providers.sources import fetch, row
    name = handle(query)
    obj = fetch("https://api.gravatar.com/v3/profiles/" + name, timeout=13)
    target = "https://gravatar.com/" + name
    if not isinstance(obj, dict) or str(obj.get("profile_url", "")).lower().rstrip("/") != target:
        raise ValueError("zip_response")
    yield row(excerpt(obj.get("display_name")) or name, target, "Gravatar", name)


def pinterest(query):
    from fieldbook.providers.sources import fetch
    from fieldbook.providers.original_sources import page
    name = handle(query)
    target = "https://www.pinterest.com/" + name + "/"
    feed = fetch(target+"feed.rss", rss=True, timeout=14).find("channel")
    if feed is None or feed.findtext("link","").lower().rstrip("/")+"/" != target:
        raise ValueError("zip_response")
    posts = []
    for item in feed.findall("item"):
        link = item.findtext("link","")
        if re.fullmatch(r"https://www\.pinterest\.com/pin/\d+/?", link):
            posts.append(dict(title=excerpt(item.findtext("title")) or "Public pin", url=link,
                              published=item.findtext("pubDate","")[:60]))
    if not posts:
        raise ValueError("zip_response")
    yield page(feed.findtext("title") or name, target, "Pinterest · public feed", posts)


def littlesis(query):
    from fieldbook.providers.sources import fetch, row
    result = fetch("https://littlesis.org/api/entities/search", {"q": words(query)}, timeout=15)
    if not isinstance(result.get("data"), list):
        raise ValueError("zip_response")
    for item in result["data"][:20]:
        obj = item.get("attributes", {})
        link = public_link(item.get("links", {}).get("self"))
        if (obj.get("primary_ext") != "Org" or not obj.get("name") or type(item.get("id")) is not int
                or not link.startswith("https://littlesis.org/entities/"+str(item["id"])+"-")):
            continue
        yield row(excerpt(obj["name"]), link, "LittleSis · organization", excerpt(obj.get("blurb")),
                  str(obj.get("updated_at") or "")[:10])


def blockchain(query):
    from fieldbook.providers.sources import fetch, row
    bitcoin_address(query)
    obj = fetch("https://blockchain.info/rawaddr/" + query, {"limit": 1}, timeout=14)
    if obj.get("address") != query or any(type(obj.get(k)) is not int or obj[k] < 0
            for k in ("n_tx","total_received","total_sent","final_balance")):
        raise ValueError("zip_response")
    if obj["total_received"]-obj["total_sent"] != obj["final_balance"]:
        raise ValueError("zip_response")
    def btc(value):
        return f"{value//100000000}.{value%100000000:08d}"
    meta = {"Balance (BTC)": btc(obj["final_balance"]), "Received (BTC)": btc(obj["total_received"]),
            "Sent (BTC)": btc(obj["total_sent"]), "Transactions": obj["n_tx"]}
    yield dict(row("Blockchain.com · address totals", "https://www.blockchain.com/explorer/addresses/btc/"+query,
                   meta["Balance (BTC)"]+" BTC", str(obj["n_tx"])+" transactions"), metadata=meta)


def google_books(query):
    from fieldbook.providers.sources import fetch, row
    feed = fetch("https://books.google.com/books/feeds/volumes", {"q": words(query), "max-results": 10},
                 rss=True, api_header=("Accept","application/atom+xml, application/xml, */*;q=0.3"), timeout=15)
    if feed.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("zip_response")
    for entry in feed.findall("{*}entry")[:10]:
        link = next((l.get("href","") for l in entry.findall("{*}link") if l.get("rel")=="alternate"),"")
        parts = urlsplit(link)
        key = parse_qs(parts.query).get("id", [""])[0]
        if parts.hostname != "books.google.com" or not re.fullmatch(r"[\w-]{4,48}",key):
            continue
        authors = ", ".join(excerpt(a.text) for a in entry.findall("{*}creator")[:4])
        yield row(excerpt(entry.findtext("{*}title")), "https://books.google.com/books?id="+key,
                  authors, entry.findtext("{*}date"), excerpt(entry.findtext("{*}description")))


def flickr_tags(query):
    from fieldbook.providers.sources import fetch, row
    tags = words(query).lower().split()
    if len(tags)>5 or any(not re.fullmatch(r"[\w-]{1,45}",t) for t in tags):
        raise ValueError("zip_topic")
    feed = fetch("https://www.flickr.com/services/feeds/photos_public.gne",
                 {"tags":",".join(tags),"tagmode":"all","format":"atom"},rss=True,timeout=14)
    if feed.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("zip_response")
    for entry in feed.findall("{*}entry")[:20]:
        cats = {c.get("term","").lower() for c in entry.findall("{*}category")}
        url = next((l.get("href","") for l in entry.findall("{*}link") if l.get("rel")=="alternate"),"")
        if set(tags)<=cats and re.fullmatch(r"https://www\.flickr\.com/photos/[\w@-]+/\d+/?",url):
            yield row(excerpt(entry.findtext("{*}title")) or "Public photo", url,
                      "Flickr · "+", ".join(tags), entry.findtext("{*}published"))


def bing(query, news=False):
    from fieldbook.providers.sources import fetch, row
    phrase = '"'+words(query)+'"'
    href = "https://www.bing.com/"+("news/" if news else "")+"search"
    root = fetch(href, {"format":"rss","q":phrase}, rss=True, timeout=15)
    channel = root.find("channel")
    if channel is None:
        raise ValueError("zip_response")
    for entry in channel.findall("item")[:12]:
        url = entry.findtext("link","")
        parsed = urlsplit(url)
        if news and parsed.hostname=="www.bing.com" and parsed.path=="/news/apiclick.aspx":
            url = parse_qs(parsed.query).get("url",[""])[0]
        if public_link(url) and entry.findtext("title"):
            yield row(excerpt(entry.findtext("title")), url, entry.findtext("{*}Source"),
                      entry.findtext("pubDate"), excerpt(entry.findtext("description")))


def tv_news(query):
    from fieldbook.providers.original_sources import archive_movies
    yield from archive_movies(query, "tvnews")


def coords(value):
    m = re.fullmatch(r"(-?\d{1,2}(?:\.\d{1,9})?)(?:,\s*|\s+)(-?\d{1,3}(?:\.\d{1,9})?)", value.strip())
    if not m or abs(float(m[1]))>90 or abs(float(m[2]))>180:
        raise ValueError("zip_coords")
    return float(m[1]),float(m[2])


def karta(query):
    from fieldbook.providers.sources import fetch, row
    lat, lon = coords(query)
    obj = fetch("https://api.kartaview.org/2.0/photo/",
                {"lat":lat,"lng":lon,"radius":200,"itemsPerPage":10}, timeout=15)
    photos = obj.get("result",{}).get("data")
    if not isinstance(photos, list):
        raise ValueError("zip_response")
    for photo in photos[:10]:
        if photo.get("autoImgProcessingResult") != "BLURRED":
            continue
        seq,idx = str(photo.get("sequenceId")),str(photo.get("sequenceIndex"))
        if not seq.isdigit() or not idx.isdigit():
            continue
        a,b = float(photo["lat"]),float(photo["lng"])
        d = math.hypot(lat-a, (lon-b)*math.cos(math.radians(lat)))*111195
        if not 0<=d<=202:
            continue
        url = "https://kartaview.org/details/"+seq+"/"+idx
        yield dict(row("KartaView · photo "+str(photo["id"]),url,photo.get("shotDate"),f"{d:.0f} m from point"),
                   metadata={"Latitude":a,"Longitude":b,"Sequence":seq,"Image position":idx})



class MediaResults(HTMLParser):
    """Read only the public results' metadata. Ignore all scripts, trackers, and media bytes."""
    def __init__(self, videos):
        super().__init__()
        self.videos = videos
        self.rows = {}
        self.pending = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if len(self.rows) >= 10:
            return
        if tag == "div" and self.videos and "mc_vtvc" in classes:
            self.pending = ""
            try:
                meta = json.loads(a.get("mmeta") or "{}")
            except ValueError:
                return
            if isinstance(meta, dict):
                self.pending = public_link(meta.get("pgurl")) or public_link(meta.get("murl"))
        if tag != "a":
            return
        if self.videos and self.pending and "mc_vtvc_link" in classes:
            title = excerpt((a.get("aria-label") or "").split(" · ")[0])
            if title:
                self.rows[self.pending] = (title, "")
            self.pending = ""
        elif not self.videos and "iusc" in classes:
            try:
                meta = json.loads(a.get("m") or "{}")
            except ValueError:
                return
            if not isinstance(meta,dict):
                return
            page, asset = public_link(meta.get("purl")),public_link(meta.get("murl"))
            title = excerpt(meta.get("t"))
            if page and asset and title:
                self.rows[page] = (title,asset)


def bing_media(query, videos=False):
    from fieldbook.providers.original_sources import read_page
    from fieldbook.providers.sources import row
    kind = "videos" if videos else "images"
    parser = MediaResults(videos)
    parser.feed(read_page("https://www.bing.com/"+kind+"/search?q="+quote(words(query))))
    parser.close()
    if not parser.rows:
        raise ValueError("zip_response")
    for url,(title,asset) in parser.rows.items():
        result = row(title,url,"Bing "+kind,urlsplit(url).hostname)
        if asset:
            result["original"] = asset
        yield result


def forum_archive(query):
    from fieldbook.providers.sources import fetch,row
    query = words(query)
    obj = fetch("https://archive.4plebs.org/_/api/chan/search/", {"text":query,"order":"asc"}, timeout=15)
    posts = obj.get("0",{}).get("posts")
    if not isinstance(posts,list):
        raise ValueError("zip_response")
    seen = set()
    for post in posts:
        board = post.get("board",{}).get("shortname","")
        if (not re.fullmatch("[a-z0-9]{1,12}", board) or post.get("deleted") or post.get("soft_removed")
                or type(post.get("thread_num")) is not int or type(post.get("num")) is not int):
            continue
        thread = post["thread_num"]
        if (board,thread) in seen or len(seen)>=10:
            continue
        when = datetime.fromtimestamp(post["timestamp"],timezone.utc).date().isoformat()
        url = f"https://archive.4plebs.org/{board}/thread/{thread}/#{post['num']}"
        seen.add((board,thread))
        yield row(excerpt(post.get("title")) or f"/{board}/ · thread {thread}",url,when,
                  "Matching post "+str(post["num"]), "4plebs · oldest first")


def wayback_tile(query):
    """Load only Esri's original 20337 release. A tile can point to an unchanged earlier tile."""
    from fieldbook.providers.sources import NoRedirect, Request, build_opener, row, HTTPError
    from urllib.parse import urljoin
    import base64, hashlib, io
    from PIL import Image
    lat,lon = coords(query)
    if abs(lat)>85.05112878:
        raise ValueError("zip_coords")
    scale = 2**18
    x = min(scale-1,max(0,int((lon+180)/360*scale)))
    y = min(scale-1,max(0,int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*scale)))
    base = "https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/MapServer/tile/"
    suffix = f"/18/{y}/{x}"
    target = base+"20337"+suffix
    client = build_opener(NoRedirect)
    for _ in range(4):
        try:
            with client.open(Request(target, headers={"User-Agent":"FieldbookLocal/1.0"}),timeout=12) as response:
                data = response.read(250001)
                if response.headers.get_content_type()!="image/jpeg" or len(data)>250000:
                    raise ValueError("zip_map")
                break
        except HTTPError as exc:
            if exc.code not in (301,302,307,308):
                raise
            target=urljoin(target,exc.headers.get("Location",""))
            if not re.fullmatch(re.escape(base)+r"\d{1,7}"+re.escape(suffix),target,re.I):
                raise ValueError("zip_map")
    else:
        raise ValueError("zip_map")
    with Image.open(io.BytesIO(data),formats=["JPEG"]) as image:
        if image.size!=(256,256):
            raise ValueError("zip_map")
        image.verify()
    cite=f"https://livingatlas.arcgis.com/wayback/#active=20337&mapCenter={lon}%2C{lat}%2C18"
    yield dict(row("Esri · World Imagery Wayback",cite,"Release 2024-09-19","Tile containing the supplied point"),
               metadata={"Layer":"20337","Tile":f"18/{y}/{x}","SHA-256":hashlib.sha256(data).hexdigest()},
               tile=base64.b64encode(data).decode("ascii"),
               provider_note="Imagery © Esri and imagery contributors. The release date is not the capture date.")


FORM_SOURCES["Location",24] = "WaybackImagery"
CARDS["WaybackImagery"] = ("Esri Wayback","Latitude, longitude","48.8584, 2.2945",
                            "Read the original World Imagery archive layer at zoom 18. Only the tile reference and digest are saved.")

PROVIDERS = {
    "GravatarPage":gravatar,"PinterestFeed":pinterest,"LittleSisOrg":littlesis,"BlockchainAddress":blockchain,
    "BookVolumes":google_books,"FlickrTags":flickr_tags,"BingPages":bing,"BingNews":lambda q:bing(q,True),
    "BingPictures":bing_media,"BingClips":lambda q:bing_media(q,True),"TVNews":tv_news,"KartaPhotos":karta,
    "ForumArchive":forum_archive,"WaybackImagery":wayback_tile,
}



def public_card(query, service):
    """Verify the public publisher's own canonical card. No contact or follower information."""
    from fieldbook.providers.original_sources import Head, read_page
    from fieldbook.providers.sources import row
    name = handle(query)
    base = {"GETTR":"https://gettr.com/user/","Snapchat":"https://www.snapchat.com/@","Threads":"https://www.threads.com/@"}[service]
    url = base+name
    parsed = Head()
    parsed.feed(read_page(url))
    parsed.close()
    title = excerpt(parsed.tags.get("og:title"))
    if parsed.tags.get("og:url","").lower().rstrip("/") != url or not title or service.lower() not in title.lower():
        raise ValueError("zip_response")
    yield row(title,url,service+" · published page", "@"+name)


class Listing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.href = ""
        self.parts = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag=="a":
            self.href = dict(attrs).get("href") or ""
            self.parts = []

    def handle_data(self, data):
        if self.href and data.strip() and len(self.parts)<15:
            self.parts.append(data.strip()[:200])

    def handle_endtag(self, tag):
        if tag=="a" and self.href:
            if self.parts:
                self.links.append((self.href," ".join(self.parts)))
            self.href=""


LISTS = {
    "IssuuSearch": ("https://issuu.com/search?q=", "https://issuu.com",r"/[\w.-]+/docs/[\w.-]+"),
    "DiscordMe": ("https://discord.me/explore?search=", "https://discord.me",r"/[a-zA-Z0-9_-]{2,64}"),
    "DiscordServers": ("https://discordservers.com/search/","https://discordservers.com",r"/server/\d{8,22}"),
    "TelegramDirectory": ("https://telegramchannels.me/search?type=all&search=", "https://telegramchannels.me",
                           r"/(?:[a-z]{2}/)?(?:channels|groups|bots)/[a-zA-Z0-9_-]+"),
}


def directory(query, key):
    from fieldbook.providers.sources import row
    from fieldbook.providers.original_sources import read_page
    prefix,base,pattern=LISTS[key]
    term=words(query)
    parser=Listing()
    parser.feed(read_page(prefix+quote(term)))
    parser.close()
    seen=set()
    for href,title in parser.links:
        if href.startswith(base+"/"):
            href=href[len(base):]
        elif not href.startswith("/") and key=="IssuuSearch":
            href="/"+href
        href=href.rstrip("/")
        if href in seen or not re.fullmatch(pattern,href) or len(seen)>=10:
            continue
        if not all(t in (title+" "+href).casefold() for t in term.casefold().split()):
            continue
        if re.search(r"\b(?:nsfw|adult|18\+|explicit|porn)",title,re.I):
            continue
        seen.add(href)
        yield row(excerpt(title),base+href,CARDS[key][0]+" · public directory")
    if not seen and len(parser.links)<4:
        raise ValueError("zip_response")


RESTORED.update({("Communities",67):"GettrCard",("Username",24):"SnapchatCard"})
FORM_SOURCES.update({("Documents",23):"IssuuSearch",("Communities",56):"DiscordMe",
                     ("Communities",57):"DiscordServers",("Communities",77):"TelegramDirectory"})
CARDS.update({
    "SnapchatCard":("Snapchat","Public publisher name","nasa","Read a published Snapchat card. No private content or messages."),
    "GettrCard":("GETTR","Public publisher name","gettr","Read the title of one published GETTR page."),
    "IssuuSearch":("Issuu","Publication topic","climate","Read matching Issuu publication titles and citations."),
    "DiscordMe":("Discord.me","Public server topic","chess","Search Discord.me for public server listings. No joining or member searches."),
    "DiscordServers":("DiscordServers","Public server topic","chess","Read matching public DiscordServers community listings."),
    "TelegramDirectory":("TelegramChannels.me","Public directory topic","climate","Search published channel, bot and group listings. This directory does not retrieve messages."),
})
PROVIDERS.update({"GettrCard":lambda q:public_card(q,"GETTR"),"SnapchatCard":lambda q:public_card(q,"Snapchat")})
PROVIDERS.update({key:(lambda q,k=key:directory(q,k)) for key in LISTS})

# The actual interactive content is loaded from the map provider by the results panel.
MAPS = {
    3:("Google Maps","road map"),4:("Google Maps","satellite"),
    5:("Google Maps","Street View · down"),6:("Google Maps","Street View · north"),
    7:("Google Maps","Street View · east"),8:("Google Maps","Street View · south"),
    9:("Google Maps","Street View · west"),10:("Bing Maps","road map"),
    11:("Bing Maps","aerial"),22:("Yandex Maps","satellite"),
}


def map_view(query, number):
    from fieldbook.providers.sources import row
    lat,lon=coords(query)
    point=f"{lat},{lon}"
    name,mode=MAPS[number]
    if number in (3,4):
        style="roadmap" if number==3 else "satellite"
        url=f"https://www.google.com/maps/@?api=1&map_action=map&center={point}&zoom=18&basemap={style}"
        widget=f"https://www.google.com/maps?q={point}&z=18&t={'m' if number==3 else 'k'}&output=embed"
    elif 5<=number<=9:
        heading=max(0,number-6)*90
        pitch=-90 if number==5 else 0
        url=f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={point}&heading={heading}&pitch={pitch}&fov={100 if number==5 else 90}"
        widget=f"https://www.google.com/maps?layer=c&cbll={point}&cbp=12,{heading},0,0,{-pitch}&output=svembed"
    elif number in (10,11):
        mode_code="a" if number==11 else "r"
        url=f"https://www.bing.com/maps?cp={lat}~{lon}&lvl=20&sty={mode_code}"
        widget=f"https://www.bing.com/maps/embed?h=380&w=500&cp={lat}~{lon}&lvl=20&typ=d&sty={mode_code}&src=SHELL&FORM=MBEDV8"
    elif number==22:
        url=f"https://yandex.com/maps/?l=sat&ll={lon}%2C{lat}&z=18"
        widget=url.replace("/maps/","/map-widget/v1/")
    else:
        raise ValueError("zip_map")
    yield dict(row(name+" · "+mode,url,point),coordinates=point,widget=widget,
               provider_note="Interactive map. Check the visible location and coverage before saving. The case stores the requested view and citation only.")


for _number,(_name,_style) in MAPS.items():
    _key = "ZipMap"+str(_number)
    FORM_SOURCES["Location",_number]=_key
    CARDS[_key]=(_name,"Latitude, longitude","48.8584, 2.2945",
                 f"Open {_name} · {_style} here. Your browser sends these coordinates to {_name} when you search.")
    PROVIDERS[_key]=lambda q,n=_number:map_view(q,n)



def patents(query):
    from fieldbook.providers.sources import fetch,row
    from urllib.parse import urlencode
    obj=fetch("https://patents.google.com/xhr/query",{"url":urlencode({"q":words(query)}),"exp":""},timeout=16)
    groups=obj.get("results",{}).get("cluster")
    if not isinstance(groups,list):
        raise ValueError("zip_response")
    for group in groups[:1]:
        for item in group.get("result",[])[:10]:
            record=item.get("patent",{})
            key=item.get("id","")
            if not re.fullmatch(r"patent/[\w.-]+/[a-z]{2,3}",key):
                continue
            yield row(excerpt(record.get("title")) or key,"https://patents.google.com/"+key,
                      record.get("publication_number"),record.get("publication_date"),excerpt(record.get("snippet")))


def flickr_public(query):
    """Verify an existing published NSID using the self link, never a private Flickr key."""
    from fieldbook.providers.original_sources import page,publisher
    from fieldbook.providers.sources import fetch
    nsid=publisher(r"(\d{1,16}@N\d{2})",query)
    feed=fetch("https://www.flickr.com/services/feeds/photos_public.gne",{"id":nsid,"format":"atom"},rss=True,timeout=15)
    links={l.get("rel"):l.get("href","") for l in feed.findall("{*}link")}
    href=links.get("alternate","")
    if (parse_qs(urlsplit(links.get("self","")).query).get("id")!=[nsid]
            or not re.fullmatch(r"https://www\.flickr\.com/photos/[\w@-]+/?",href)):
        raise ValueError("zip_response")
    entries=[]
    for entry in feed.findall("{*}entry")[:10]:
        post=next((l.get("href","") for l in entry.findall("{*}link") if l.get("rel")=="alternate"),"")
        if re.fullmatch(r"https://www\.flickr\.com/photos/[\w@-]+/\d+/?",post):
            entries.append(dict(title=excerpt(entry.findtext("{*}title")) or "Flickr photo",
                                url=post,published=entry.findtext("{*}published","")))
    if not entries:
        raise ValueError("zip_response")
    yield page(feed.findtext("{*}title"),href,"Flickr · published photo stream",entries,nsid)


def telegram_group(query):
    from fieldbook.providers.original_sources import read_page
    from fieldbook.providers.sources import row
    lookup=words(query)
    parser=Listing()
    parser.feed(read_page("https://www.telegram-group.com/en?s="+quote(lookup)))
    parser.close()
    found=set()
    for href,title in parser.links:
        if (not re.fullmatch(r"https://(?:www\.)?telegram-group\.com/en/[\w-]+/[\w%-]+/?",href)
                or "/search/" in href or href in found or not all(w in title.casefold() for w in lookup.casefold().split())
                or re.search(r"nsfw|18\+|adult|porn",title,re.I)):
            continue
        found.add(href)
        yield row(excerpt(title),href,"Telegram Group · public listing")
        if len(found)==10:
            break


RESTORED["Images",22]="FlickrStream"
FORM_SOURCES.update({("Instagram",19):"ThreadsPublic",("Search",8):"PatentSearch",("Communities",76):"TelegramGroup"})
CARDS.update({
    "ThreadsPublic":("Threads","Published Threads name","nasa","The original form opens an exact public Threads name. Read its published card."),
    "FlickrStream":("Flickr","Published Flickr user number","44494372@N05",
                    "Read a published Flickr stream by NSID with its title and recent photos. Limited public feed, no full getInfo fields."),
    "PatentSearch":("Google Patents","Invention or topic","solar energy","Search Google Patents for publication titles, snippets and references."),
    "TelegramGroup":("Telegram Group","Public group topic","news","Search the original public group directory by title. No membership data or message history."),
})
PROVIDERS.update({"ThreadsPublic":lambda q:public_card(q,"Threads"),"FlickrStream":flickr_public,
                  "PatentSearch":patents,"TelegramGroup":telegram_group})

