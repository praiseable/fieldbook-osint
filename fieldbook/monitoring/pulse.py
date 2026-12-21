"""Fixed public feeds. No case name, query or imported link is sent to a provider."""
from fieldbook import ROOT
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import html
import json
import re
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlsplit, urlencode

from fieldbook.providers import sources

FEEDS = {
    "dawn": ("Dawn", "News", "https://www.dawn.com/feeds/home"),
    "ary": ("ARY News", "News", "https://arynews.tv/feed"),
    "geo": ("Geo News", "News", "https://www.geo.tv/rss/1/1"),
    "google": ("Google News PK", "News", "https://news.google.com/rss?hl=en-PK&gl=PK&ceid=PK:en"),
    "bbc": ("BBC World", "News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    "trends": ("Google Trends PK", "Search", "https://trends.google.com/trending/rss?geo=PK"),
    "ajvideo": ("Al Jazeera English", "YouTube", "https://www.youtube.com/feeds/videos.xml?channel_id=UCNye-wNBqNL5ZzHSJj3l8Bg"),
    "bbcvideo": ("BBC News", "YouTube", "https://www.youtube.com/feeds/videos.xml?channel_id=UC16niRr50-MSBwiO3YDb3RA"),
    "hn": ("Hacker News", "Community", "https://news.ycombinator.com/rss"),
    "tech": ("TechCrunch", "News", "https://techcrunch.com/feed/"),
    "un": ("UN News", "Institutions", "https://news.un.org/feed/subscribe/en/news/all/rss.xml"),
    "nasa": ("NASA", "Institutions", "https://www.nasa.gov/feed/"),
}

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def clean(text):
    return " ".join("".join(c for c in text if c.isprintable() or c.isspace()).split())

def link(value):
    try:
        x = urlsplit(value)
        if (x.scheme in ("http", "https") and x.hostname and x.username is None
                and len(value) <= 3000 and "\\" not in value and not re.search(r"[\s\x00-\x1f]", value)):
            return value
    except ValueError:
        pass
    return ""

def stamp(raw):
    try:
        try:
            date = datetime.fromisoformat(raw)
        except ValueError:
            date = parsedate_to_datetime(raw)
        return date.replace(tzinfo=date.tzinfo or timezone.utc).astimezone(timezone.utc).isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError, OSError):
        return ""

def identity(row):
    if row.get("external_id"):
        return sha256(json.dumps([row["feed"],row["external_id"]]).encode()).hexdigest()
    # Preserve independent coverage of a story on different feeds.
    parts = (row["feed"], row["platform"], row["publisher"], row["url"] or row["published"], row["title"].casefold())
    return sha256(json.dumps(parts).encode()).hexdigest()

def parse(key, root, checked):
    name, platform, _ = FEEDS[key]
    entries = root.findall("{*}entry") if platform == "YouTube" else root.findall("channel/item")
    found = {}
    for item in entries[:100]:
        title = clean(html.unescape(item.findtext("{*}title") or ""))[:500]
        url = link((item.findtext("link") or "").strip())
        publisher = clean(item.findtext("source") or name)[:100]
        published = stamp(item.findtext("pubDate") or item.findtext("{*}published") or "")
        volume = ""
        if platform == "YouTube":
            video = item.findtext("{*}videoId") or ""
            if re.fullmatch(r"[\w-]{11}", video):
                url = "https://www.youtube.com/watch?v=" + video
        if platform == "Search":
            volume = clean(item.findtext("{*}approx_traffic") or "")[:25]
            url = "https://trends.google.com/trends/explore?" + urlencode({"geo":"PK","q":title})
        if key == "hn" and url:
            publisher = urlsplit(url).hostname.removeprefix("www.")[:100]
        if key == "google":
            title = title.removesuffix(" - " + publisher)
        if title and url:
            row = dict(feed=key, platform=platform, publisher=publisher, title=title, url=url,
                       published=published, collected=checked, volume=volume)
            found[identity(row)] = row
    return list(found.values())

_LOCKS = {k:Lock() for k in FEEDS}
_CACHE = {}
_POOL = ThreadPoolExecutor(max_workers=6, thread_name_prefix="public-feed")

def read_feed(key):
    with _LOCKS[key]:
        cached = _CACHE.get(key)
        if cached and cached[0] > monotonic():
            return cached[1], dict(cached[2], cached=True)
        error, rows = "", []
        try:
            root = sources.fetch(FEEDS[key][2], rss=True, timeout=9)
            rows = parse(key, root, now())
            if not rows:
                error = "No readable entries"
        except HTTPError as e:
            error = "HTTP " + str(e.code)
        except (OSError, TimeoutError):
            error = "Connection unavailable"
        except Exception:
            error = "Unreadable feed"
        info = dict(key=key, checked=now(), count=len(rows), error=error, cached=False)
        _CACHE[key] = (monotonic() + (60 if error else 300), rows, info)
        return rows, info

def collect(keys, terms=""):
    words = [t.strip().casefold() for t in terms.split(",") if t.strip()]
    rows, checks = [], []
    for batch, status in _POOL.map(read_feed, keys):
        matches = [r for r in batch if not words or any(w in r["title"].casefold() for w in words)]
        checks.append(dict(status, matched=len(matches)))
        rows.extend(matches)
    return rows, checks

# Deliberately transparent title-only annotations, with no user modelling.
THEMES = {
    "Politics": "election elections parliament minister cabinet senate government vote president court law bill voting party policy political polls",
    "Economy": "economy economic trade stocks markets business jobs bank banks inflation exports money billion million oil gas budget tax prices finance rate rupee rates cost",
    "Technology": "technology app software tech ai google apple microsoft data internet openai chip cyber digital startup research science nasa space launch model robot",
    "Environment": "climate flood floods flooding heat water wildfire weather environment rain storm pollution energy earthquake emissions glaciers",
    "Health": "health hospital hospitals disease vaccine cancer outbreak patients medicine medical doctors virus flu",
    "Conflict": "war conflict military attack attacks strikes strike ceasefire troops drone killed kills violence deaths peace army fighting missile",
    "Sports": "sports cup pakistancricket cricket test football league match olympics team tournament coach goal worldcup",
    "Culture": "film music cinema art movie books awards media actor actress festival cultural culture",
}
CUES = {
    "Joy": "joy happy celebrate celebrates celebration welcome win wins success victory delight award victory wins won",
    "Hope": "hope hopes hopeful peace deal aid rescue rescued recovery recover boost breakthrough progress improves relief safe agreement support",
    "Fear": "risk fears fear crisis threat threats danger warns warning alarm collapse deadly attack attacks emergency disaster",
    "Anger": "anger fury outrage angry condemns protests protest violence backlash abuse corruption",
    "Sadness": "sad loss death killed kills die dies dead deaths mourning tragedy disaster suffering victims grief",
}
STOP = set("""a about after against ahead all also amid an and any are around as at back be been before being between but by can could day days did do does down during first for from get had has have her here him his how if in into is it its just last like live may more most new no not now of off on one only or other out over per says say said set she so some still than that the their them then there these they this time to two up us was we week were what when where which who why will with would year years you your via video watch news updates latest world today top after amid after report reports take over next people""".split())
THEMES = {k:set(v.split()) for k,v in THEMES.items()}
CUES = {k:set(v.split()) for k,v in CUES.items()}
COUNTRIES = {name.casefold():name for name in json.loads((ROOT/"web/world.json").read_text())}
COUNTRIES.update({"uk":"United Kingdom", "britain":"United Kingdom", "united states":"United States of America",
                  "usa":"United States of America","uae":"United Arab Emirates","türkiye":"Turkey",
                  "south sudan":"S. Sudan","dr congo":"Dem. Rep. Congo","czech republic":"Czechia"})
COUNTRY_RE = re.compile(r"(?<!\w)(?:"+"|".join(re.escape(n) for n in sorted(COUNTRIES,key=len,reverse=True))+r")(?!\w)")

def annotate(row):
    title = row["title"]
    folded = title.casefold()
    tokens = re.findall(r"#?\w+", folded)
    words = set(t.lstrip("#") for t in tokens)
    scores = {k:len(v & words) for k,v in CUES.items()}
    emotions = [k for k,v in scores.items() if v]
    total = scores["Joy"] + scores["Hope"] - scores["Anger"] - scores["Fear"] - scores["Sadness"]
    tone = "Positive" if total > 0 else "Negative" if total < 0 else "Neutral"
    countries = {COUNTRIES[m.group()] for m in COUNTRY_RE.finditer(folded)}
    if re.search(r"\b(?:US|U\.S\.?)(?!\w)",title):
        countries.add("United States of America")
    return dict(row, tone=tone, emotions=emotions, countries=sorted(countries),
                themes=[k for k,v in THEMES.items() if v & words] or ["Other"],
                words=sorted({t for t in tokens if t.startswith("#") or (len(t)>2 and not t.isdecimal() and t not in STOP)}))

def counts(rows, field):
    values = Counter()
    for row in rows:
        value = row[field]
        values.update(value if isinstance(value,list) else [value])
    return values

