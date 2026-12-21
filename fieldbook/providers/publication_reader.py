"""Readers for known published content. No account matching, scripts or embeds."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit

CARDS = {
    "TubeFeed": ("YouTube", "Public channel URL", "https://www.youtube.com/@YouTube",
                 "Read up to ten recent video titles and release dates from a published channel."),
    "MediumFeed": ("Medium", "Publication URL", "https://medium.com/medium-engineering",
                   "Read article headlines, dates and topics from a Medium publication."),
    "TumblrFeed": ("Tumblr", "Public blog URL", "https://staff.tumblr.com/",
                   "Read recent posts from the blog’s published RSS feed."),
    "MastodonPost": ("Mastodon", "Public mastodon.social post URL",
                     "https://mastodon.social/@Mastodon/117762358651459689",
                     "Review the text excerpt and publication date of one public post on mastodon.social."),
    "HNStory": ("Hacker News", "Story URL", "https://news.ycombinator.com/item?id=8863",
                "Read a public story’s headline, publication time, points and comment count."),
    "FlickrPhoto": ("Flickr", "Published Flickr photo URL", "https://www.flickr.com/photos/nasahqphoto/54709909023/",
                    "Review the title, published preview dimensions and license of one photo."),
    "XPost": ("X", "Published status URL", "https://x.com/Interior/status/463440424141459456",
              "Read a public post excerpt through X oEmbed. No embedded code runs."),
}
ATTACH = {
    ("Username", 18): "XPost", ("Username", 23): "TumblrFeed",
    ("Username", 25): "MediumFeed", ("Username", 26): "TubeFeed",
    ("Communities", 19): "HNStory", ("Communities", 71): "MastodonPost",
    ("Images", 20): "FlickrPhoto", ("Images", 21): "FlickrPhoto", ("Images", 22): "FlickrPhoto",
    ("Email", 25): "FlickrPhoto",
}
ERRORS = {
    "content_url": "Use a complete HTTPS link like the public example. Remove tracking parameters. Names alone cannot be searched.",
    "content_missing": "The provider did not return readable public content for this link.",
    "content_mismatch": "The returned item could not be matched to this public link.",
}


class Excerpt(HTMLParser):
    """Read text nodes only, optionally restricted to the first paragraph."""
    def __init__(self, paragraph):
        super().__init__()
        self.paragraph = paragraph
        self.active = not paragraph
        self.done = False
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "iframe", "template"):
            self.skip += 1
        if tag == "p" and not self.done and not self.skip:
            self.active = True

    def handle_endtag(self, tag):
        if tag in ("script", "style", "iframe", "template"):
            self.skip = max(0, self.skip - 1)
        if self.paragraph and tag == "p" and self.active and not self.skip:
            self.done = True
            self.active = False

    def handle_data(self, data):
        if self.active and not self.skip:
            self.parts.append(data)


def excerpt(value, paragraph=False):
    reader = Excerpt(paragraph)
    reader.feed((value or "")[:16_384])
    reader.close()
    text = " ".join(" ".join(reader.parts).split())
    short = " ".join(text.split()[:20])[:180]
    return short + ("…" if len(short) < len(text) else "")


def match(pattern, query):
    result = re.fullmatch(pattern, query)
    if not result:
        raise ValueError("content_url")
    return result[1]


def output(title, url, method, published="", **details):
    from fieldbook.providers.sources import row
    if not title or not title.strip():
        raise ValueError("content_missing")
    meta = {"Source format": method}
    if published:
        meta["Published"] = published
    meta.update(details)
    summary = [f"{k} · {v}" for k, v in details.items()]
    return dict(row(title, url, published, *summary), metadata=meta, published=published,
                provider_note=method + " · published content only")


def youtube(query):
    from fieldbook.providers.public_catalogs import channel
    from fieldbook.providers.sources import NoRedirect, Request, build_opener
    path = match(r"https://(?:www\.)?youtube\.com/(@[a-zA-Z0-9_.-]{3,30}|channel/UC[a-zA-Z0-9_-]{22})/?", query)
    if path.startswith("channel/"):
        channel_id = path[8:]
    else:
        req = Request("https://www.youtube.com/" + path, headers={
            "User-Agent": "FieldbookLocal/1.0 (public publication reader)", "Accept-Encoding": "identity"})
        with build_opener(NoRedirect).open(req, timeout=14) as resp:
            header = resp.read(2_000_000)
        pointer = re.search(rb'href="https://www\.youtube\.com/feeds/videos\.xml\?channel_id=(UC[a-zA-Z0-9_-]{22})"', header)
        if not pointer:
            raise ValueError("content_missing")
        channel_id = pointer[1].decode("ascii")
    videos = list(channel(channel_id))
    if not videos:
        raise ValueError("content_missing")
    for item in videos:
        yield output(item["title"], item["url"], "YouTube Atom", item["summary"])


def feed_items(endpoint, method, blog=None):
    from fieldbook.providers.sources import fetch
    doc = fetch(endpoint, rss=True, timeout=15)
    yield from extract_feed(doc, method, blog)


def extract_feed(doc, method, blog=None):
    seen = set()
    for item in doc.findall("channel/item")[:30]:
        link = (item.findtext("link") or "").strip().split("?", 1)[0]
        if not re.fullmatch(r"https://(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,63}/[^\s\\#<>]{1,1250}", link):
            continue
        if blog and (urlsplit(link).hostname != blog or not re.fullmatch(r"/post/\d+(?:/.*)?", urlsplit(link).path)):
            continue
        title = excerpt(item.findtext("title")) or excerpt(item.findtext("description"))
        if not title or link in seen:
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate") or "")
            if date.tzinfo is None:
                continue
            date = date.astimezone(timezone.utc).isoformat(timespec="seconds")
        except (TypeError, ValueError, OverflowError):
            continue
        topics = [excerpt(tag.text)[:48] for tag in item.findall("category")[:4] if tag.text]
        seen.add(link)
        yield output(title, link, method, date, **({"Topics": ", ".join(topics)} if topics else {}))
        if len(seen) == 10:
            break
    if not seen:
        raise ValueError("content_missing")


def medium(query):
    slug = match(r"https://medium\.com/([a-z0-9][a-z0-9-]{0,79})/?", query)
    yield from feed_items("https://medium.com/feed/" + slug, "Medium RSS")


def tumblr(query):
    blog = match(r"https://([a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?\.tumblr\.com)/?", query)
    if blog.split(".")[0] in {"assets", "www", "api", "static", "media", "secure", "login"}:
        raise ValueError("content_url")
    yield from feed_items("https://" + blog + "/rss", "Tumblr RSS", blog)


def mastodon(query):
    from fieldbook.providers.sources import fetch
    post = match(r"https://mastodon\.social/@[a-zA-Z0-9_]{1,30}/([1-9][0-9]{0,19})", query)
    data = fetch("https://mastodon.social/api/v1/statuses/" + post, timeout=14)
    if data.get("visibility") != "public" or data.get("sensitive") or data.get("reblog"):
        raise ValueError("content_missing")
    if data.get("url") != query or data.get("id") != post:
        raise ValueError("content_mismatch")
    yield output(excerpt(data.get("content")), query, "Mastodon public status", data["created_at"])


def hacker_news(query):
    from fieldbook.providers.sources import fetch
    story = match(r"https://news\.ycombinator\.com/item\?id=([1-9][0-9]{0,9})", query)
    data = fetch("https://hacker-news.firebaseio.com/v0/item/" + story + ".json", timeout=14)
    if not data or data.get("deleted") or data.get("dead") or data.get("type") != "story":
        raise ValueError("content_missing")
    if data["id"] != int(story):
        raise ValueError("content_mismatch")
    date = datetime.fromtimestamp(data["time"], timezone.utc).isoformat(timespec="seconds")
    yield output(excerpt(data["title"]), query, "Hacker News API", date,
                 Points=int(data["score"]), Comments=int(data.get("descendants", 0)))


def flickr(query):
    from fieldbook.providers.sources import fetch
    photo = match(r"https://www\.flickr\.com/photos/[A-Za-z0-9_@-]{1,64}/([1-9][0-9]{0,19})/?", query)
    data = fetch("https://www.flickr.com/services/oembed/", {"url": query, "format": "json"}, timeout=14)
    if data.get("type") != "photo" or not re.match(r"https://live\.staticflickr\.com/\d+/" + photo + "_", data.get("url", "")):
        raise ValueError("content_mismatch")
    width, height = int(data["width"]), int(data["height"])
    if min(width, height) <= 0:
        raise ValueError("content_missing")
    yield output(excerpt(data["title"]), query, "Flickr oEmbed", Preview=f"{width} × {height} px",
                 License=excerpt(data.get("license")) or "Unspecified")


def x_post(query):
    from fieldbook.providers.sources import fetch
    match(r"https://x\.com/[a-zA-Z0-9_]{1,15}/status/([1-9][0-9]{0,19})", query)
    data = fetch("https://publish.x.com/oembed", {"url": query, "omit_script": "true", "dnt": "true"}, timeout=16)
    if data.get("url") != query:
        raise ValueError("content_mismatch")
    yield output(excerpt(data.get("html"), paragraph=True), query, "X oEmbed")


PROVIDERS = {"TubeFeed": youtube, "MediumFeed": medium, "TumblrFeed": tumblr,
             "MastodonPost": mastodon, "HNStory": hacker_news, "FlickrPhoto": flickr, "XPost": x_post}

