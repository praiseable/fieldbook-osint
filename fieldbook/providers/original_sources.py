"""Original archive input contracts. One explicitly selected service per request."""
import hashlib
from datetime import datetime, timezone
from html.parser import HTMLParser
from fieldbook.accounts import sender_keys
from fieldbook.accounts import contact_keys
from fieldbook.providers import zip_providers as zip_public
import re
from urllib.parse import quote

from fieldbook.providers.publication_reader import extract_feed, excerpt

# Browser widgets are isolated viewers, never part of the server query pool.
# Public listening details published by https://www.areg.org.au/remote-hf-rx
# Only these named receivers may be framed. Never load addresses from the archive.
RECEIVERS = (
    {"label": "Australia · AREG 1", "origin": "http://kiwisdr.areg.org.au:8073"},
    {"label": "Australia · AREG 2", "origin": "http://kiwisdr.areg.org.au:8074"},
)
EMBEDS = {("Username", 19): "FacebookPage", ("Username", 20): "InstagramPage",
          ("Radio", 6): "KiwiSDR"}
EMBED_DESCRIPTION = {
    "KiwiSDR": "Tune a public AM broadcast in kHz on an AREG receiver in Australia. Live reception depends on distance, interference and available seats.",
    "FacebookPage": "View a known public Facebook Page in the official Page plugin. Personal profiles are unsupported.",
    "InstagramPage": "View the published Instagram card and post grid when the publisher permits embedding.",
}
VERIFIED = {("Email", 19): "ProtonKey", ("Username", 21): "TikTokCreator", ("Communities", 28): "TikTokCreator",
            ("Username", 23): "TumblrBlog", ("Username", 25): "MediumStories",
            ("Username", 26): "YouTubeChannel", ("Communities", 19): "HNAuthor",
            ("Communities", 71): "MastodonDirectory"}
# These three used to open an external search, outside the 281-form audit.
COLLECTIONS = {("Communities", 72): "MastodonTag", ("Videos", 24): "MoviesCollection",
               ("Videos", 25): "CommunityMovies"}
VERIFIED.update(zip_public.RESTORED)
COLLECTIONS.update(zip_public.FORM_SOURCES)
BLOCKED = {("Communities", 73): "TelegramChannel", ("Communities", 74): "TelegramPreview"}
KEYED = {("Email", 5): "EmailRep", ("Email", 13): "CleanTalk"}
LIVE_FORMS = {**VERIFIED, **EMBEDS}
FORMS = {**LIVE_FORMS, **BLOCKED, **KEYED}
KEYS = {"EmailRep": "EMAILREP_API_KEY", "CleanTalk": "CLEANTALK_API_KEY"}
CARDS = {
    "HNAuthor": ("Hacker News", "Published author name", "pg",
                 "Look up one Hacker News byline to see its creation date and published karma."),
    "MastodonDirectory": ("Mastodon", "Public account name", "mastodon",
                          "Search for public names on mastodon.social. Only accounts listed in the directory are shown."),
    "MastodonTag": ("Mastodon", "Hashtag", "climate",
                    "Read recent public posts for a tag on mastodon.social. Sensitive posts are omitted."),
    "MoviesCollection": ("Internet Archive", "Film or topic", "news",
                         "Search the Internet Archive Movies collection and review matching films here."),
    "CommunityMovies": ("Internet Archive", "Film or topic", "climate",
                        "Search the Internet Archive Community Video collection and review matching films here."),
    "ProtonKey": ("Proton Mail", "Known recipient email address", contact_keys.EXAMPLE,
                  "Retrieve a public OpenPGP key from Proton for a contact with a saved fingerprint. Only the address goes to Proton."),
    "TikTokCreator": ("TikTok", "Published creator handle", "tiktoknewsroom",
                      "Show one published TikTok creator card. Load the interactive preview separately to view public videos."),
    "TumblrBlog": ("Tumblr", "Public blog username", "staff",
                   "Enter the published Tumblr blog name to read its title and latest posts."),
    "MediumStories": ("Medium", "Medium username", "Medium",
                      "Enter the published handle to read this writer’s Medium page and recent headlines."),
    "YouTubeChannel": ("YouTube", "YouTube channel name or @handle", "YouTube",
                       "Open a public channel by its published URL name to see the channel title and recent releases."),
    "TelegramChannel": ("Telegram", "Public channel name", "telegram",
                        "Read a public broadcast channel’s title and description."),
    "TelegramPreview": ("Telegram", "Public channel name", "telegram",
                        "Read the latest published messages from a public broadcast channel."),
    "EmailRep": ("EmailRep", "Sender address", "",
                 "Check the reputation and suspicious flag for one message sender. Sends the address to EmailRep."),
    "CleanTalk": ("CleanTalk", "Sender address", "",
                  "Check one sender against CleanTalk’s spam list. Sends a SHA-256 digest of the normalized address."),
}
ERRORS = {
    "pgp_contact": "Save the known contact’s fingerprint in .fieldbook-pgp-contacts.json first. No request was sent.",
    "pgp_unverified": "No verified public key returned. Check your saved fingerprint and connection. Never accept a changed key without independent verification.",
    "publisher": "Enter one published channel or blog name. Do not paste a URL, email or list.",
    "publication": "The provider did not return a readable public publication matching this input.",
    "broadcast": "A public broadcast channel preview was not available.",
    "sender": "Use one complete sender email address from a message you are authorized to check.",
    "sender_response": "The provider did not return a verifiable reputation result. Check your key, access and quota.",
    "EmailRep": "An existing EMAILREP_API_KEY is required. EmailRep has paused new key issuance. No request was sent.",
    "CleanTalk": "CLEANTALK_API_KEY is missing. No request was sent.",
}


CARDS.update(zip_public.CARDS)
ERRORS.update(zip_public.ERRORS)


def configured():
    return {name: bool(sender_keys.read(var)) for name, var in KEYS.items()}


def publisher(pattern, value):
    found = re.fullmatch(pattern, value)
    if not found:
        raise ValueError("publisher")
    return found[1]


def page(title, url, method, posts, description=""):
    from fieldbook.providers.sources import row
    title = excerpt(title)
    if not title:
        raise ValueError("publication")
    entries = [{"title": x["title"], "url": x["url"], "published": x.get("published", "")}
               for x in posts[:10]]
    info = {"Source": method, "Items shown": len(entries)}
    return dict(row(title, url, excerpt(description), f"{len(entries)} published items" if entries else ""),
                metadata=info, entries=entries, provider_note=method)


def tiktok_creator(query):
    """Use the provider's public creator card. Never store or render returned markup."""
    from fieldbook.providers.sources import fetch, row
    handle = publisher(r"@?([a-zA-Z0-9_][a-zA-Z0-9_.]{1,23})", query).lower()
    if handle.endswith(".") or ".." in handle:
        raise ValueError("publisher")
    url = "https://www.tiktok.com/@" + handle
    obj = fetch("https://www.tiktok.com/oembed", {"url": url}, timeout=14)
    if (not isinstance(obj, dict) or obj.get("type") != "rich" or obj.get("provider_name") != "TikTok"
            or obj.get("embed_type") != "profile" or str(obj.get("author_url")).lower() != url
            or not isinstance(obj.get("title"), str) or not isinstance(obj.get("author_name"), str)):
        raise ValueError("publication")
    title = excerpt(obj["title"])
    label = excerpt(obj["author_name"])
    if not title or not label:
        raise ValueError("publication")
    yield dict(row(title, url, label, "@" + handle), metadata={"Source": "TikTok oEmbed", "Creator": label},
               provider_note="Published creator card. Video playback stays with TikTok.")


def blog(query, platform):
    from fieldbook.providers.sources import fetch
    if platform == "Medium":
        name = publisher(r"@?([A-Za-z0-9_][A-Za-z0-9_.-]{0,63})", query)
        if name.endswith(".") or ".." in name:
            raise ValueError("publisher")
        origin = "https://medium.com/@" + name
        feed = "https://medium.com/feed/@" + name
        host = None
    else:
        name = publisher(r"([a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?)", query.lower())
        if name in {"api", "static", "media", "assets", "www", "login", "secure"}:
            raise ValueError("publisher")
        host = name + ".tumblr.com"
        origin = "https://" + host + "/"
        feed = origin + "rss"
    doc = fetch(feed, rss=True, timeout=15)
    link = (doc.findtext("channel/link") or "").split("?")[0]
    if link.rstrip("/").lower() != origin.rstrip("/").lower():
        raise ValueError("publication")
    title = doc.findtext("channel/title")
    body = doc.findtext("channel/description") or ""
    items = list(extract_feed(doc, platform + " RSS", host)) if doc.findall("channel/item") else []
    yield page(title, origin, platform + " · publisher RSS", items, body if title != body else "")


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = {}
        self.video_feed = None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "meta" and attr.get("property") in ("og:title", "og:description", "og:url"):
            self.tags[attr["property"]] = attr.get("content", "")
        if tag == "link":
            feed = re.fullmatch(r"https://www\.youtube\.com/feeds/videos\.xml\?channel_id=(UC[A-Za-z0-9_-]{22})",
                                attr.get("href") or "")
            if feed:
                self.video_feed = feed[1]


def read_page(url):
    from fieldbook.providers.sources import NoRedirect, build_opener, Request
    req = Request(url, headers={"User-Agent": "FieldbookLocal/1.0 (public publication viewer)",
                                "Accept-Encoding": "identity"})
    with build_opener(NoRedirect).open(req, timeout=12) as response:
        if response.headers.get_content_type() != "text/html":
            raise ValueError("publication")
        return response.read(2_000_000).decode("utf-8", "replace")


def youtube(query):
    from fieldbook.providers.public_catalogs import channel
    name = publisher(r"(@?[a-zA-Z0-9_][a-zA-Z0-9_.-]{2,29})", query)
    if ".." in name or name.endswith("."):
        raise ValueError("publisher")
    origin = "https://www.youtube.com/" + name
    doc = Head()
    doc.feed(read_page(origin))
    doc.close()
    if not doc.video_feed or doc.tags.get("og:url") != "https://www.youtube.com/channel/" + doc.video_feed:
        raise ValueError("publication")
    try:
        videos = [dict(x, published=x["summary"]) for x in channel(doc.video_feed)]
    except (OSError, ValueError):
        videos = []
    result = page(doc.tags.get("og:title"), origin, "YouTube · channel page", videos, doc.tags.get("og:description"))
    if not videos:
        result["provider_note"] += " · Recent video feed unavailable."
    yield result


class Broadcast(HTMLParser):
    """Accept only public broadcast HTML. Ignore private, group and contact pages."""
    def __init__(self, channel):
        super().__init__()
        self.channel = channel
        self.texts = {}
        self.nodes = []
        self.post_id = None
        self.posts = []
        self.dates = {}

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        classes = set((attr.get("class") or "").split())
        if tag == "time" and self.post_id:
            from datetime import datetime
            try:
                stamp = datetime.fromisoformat(attr.get("datetime") or "")
                if stamp.tzinfo:
                    self.dates[self.post_id] = stamp.isoformat(timespec="seconds")
            except ValueError:
                pass
        if tag == "br" and self.nodes:
            self.nodes[-1][2].append(" ")
        if tag != "div":
            return
        fields = {"tgme_page_title": "title", "tgme_channel_info_header_title": "title",
                  "tgme_page_extra": "audience", "tgme_channel_info_counter": "audience",
                  "tgme_page_description": "description", "tgme_channel_info_description": "description",
                  "tgme_widget_message_text": "message"}
        if "tgme_widget_message" in classes:
            link = re.fullmatch(re.escape(self.channel) + r"/([0-9]{1,15})", attr.get("data-post") or "", re.I)
            self.post_id = link[1] if link else None
        field = next((value for key, value in fields.items() if key in classes), "")
        self.nodes.append((field, self.post_id, []))

    def handle_data(self, data):
        if self.nodes:
            self.nodes[-1][2].append(data)

    def handle_endtag(self, tag):
        if tag != "div" or not self.nodes:
            return
        key, post_id, parts = self.nodes.pop()
        text = " ".join(" ".join(parts).split())
        if self.nodes and not key:
            self.nodes[-1][2].append(text)
        if key == "message" and post_id and text:
            self.posts.append({"title": excerpt(text), "url": f"https://t.me/{self.channel}/{post_id}"})
        elif key and text:
            self.texts.setdefault(key, []).append(text)


def telegram(query, preview):
    from urllib.error import HTTPError, URLError
    name = publisher(r"@?([A-Za-z][A-Za-z0-9_]{4,31})", query)
    suffix = ("/s/" if preview else "/") + name
    url = ("https://telegram.me" if preview else "https://t.me") + suffix
    canonical = "https://t.me" + suffix
    try:
        html = read_page(url)
    except HTTPError as err:
        if not preview or err.code not in {301, 302, 307, 308} or err.headers.get("Location") != canonical:
            raise
        html = read_page(canonical)
    except (TimeoutError, URLError) as err:
        # Retry a transport timeout once. Never follow an arbitrary redirect or retry an access refusal.
        if not isinstance(getattr(err, "reason", err), TimeoutError):
            raise
        html = read_page(canonical)
    doc = Broadcast(name)
    doc.feed(html)
    doc.close()
    if (not doc.texts.get("title") or not re.search(r"\bsubscribers?\b", " ".join(doc.texts.get("audience", [])), re.I)
            or (preview and not doc.posts)):
        raise ValueError("broadcast")
    entries = doc.posts[-10:][::-1] if preview else []
    for post in entries:
        post["published"] = doc.dates.get(post["url"].rsplit("/", 1)[1], "")
    item = page(doc.texts["title"][0], canonical, "Telegram · public broadcast",
                entries, (doc.texts.get("description") or [""])[0])
    if not preview:
        item["metadata"].pop("Items shown")
    yield item


def sender(query, name):
    from fieldbook.providers.sources import fetch, row
    from fieldbook.cases.review_reports import domain
    key = sender_keys.read(KEYS[name])
    if not key:
        raise ValueError(name)
    local, sep, host = query.lower().partition("@")
    if (not sep or not re.fullmatch(r"[a-z0-9_+.-]{1,64}", local) or ".." in local or
            local.startswith(".") or local.endswith(".") or host.strip() != host):
        raise ValueError("sender")
    try:
        address = local + "@" + domain(host)
    except ValueError:
        raise ValueError("sender") from None
    if name == "EmailRep":
        doc = fetch("https://emailrep.io/" + quote(address, safe="@"), api_header=("Key", key), timeout=14)
        if (doc.get("email", "").lower() != address or doc.get("reputation") not in {"high", "medium", "low", "none"}
                or type(doc.get("suspicious")) is not bool):
            raise ValueError("sender_response")
        meta = {"Reputation": doc["reputation"], "Suspicious": "Yes" if doc["suspicious"] else "No"}
        source = "https://emailrep.io/"
    else:
        digest = "email_" + hashlib.sha256(address.encode()).hexdigest()
        doc = fetch("https://api.cleantalk.org/", {"method_name": "spam_check", "email": digest,
                                                  "auth_key": key}, timeout=14)
        record = doc.get("data")
        if not isinstance(record, dict) or not isinstance(record.get(digest), dict):
            raise ValueError("sender_response")
        record = record[digest]
        listed = str(record.get("appears"))
        if listed not in ("1", "0"):
            raise ValueError("sender_response")
        meta = {"Currently listed": "Yes" if listed == "1" else "No"}
        if re.fullmatch(r"[0-9]{1,14}", str(record.get("frequency"))):
            meta["Frequency"] = int(record["frequency"])
        if record.get("spam_rate") is not None:
            rate = float(record["spam_rate"])
            if not 0 <= rate <= 1:
                raise ValueError("sender_response")
            meta["Spam rate"] = f"{rate:.1%}"
        source = "https://cleantalk.org/help/api-spam-check"
    yield dict(row(name + " · sender reputation", source, *[f"{k} · {v}" for k, v in meta.items()]),
               metadata=meta, provider_note="Sender reputation alone cannot establish that a message is safe.")


def hn_author(query):
    from fieldbook.providers.sources import fetch, row
    name = publisher(r"([A-Za-z0-9_-]{2,32})", query)
    obj = fetch("https://hacker-news.firebaseio.com/v0/user/" + name + ".json", timeout=15)
    if obj is None:
        return
    if (not isinstance(obj, dict) or obj.get("id") != name or type(obj.get("karma")) is not int
            or type(obj.get("created")) is not int or not 0 < obj["created"] < 253402300800):
        raise ValueError("publication")
    date = datetime.fromtimestamp(obj["created"], timezone.utc).date().isoformat()
    yield dict(row(name, "https://news.ycombinator.com/user?id=" + name, "Joined " + date,
                   f"Karma {obj['karma']}"), metadata={"Joined (UTC)": date, "Karma": obj["karma"]})


def mastodon_directory(query):
    from fieldbook.providers.sources import fetch, row
    name = publisher(r"@?([A-Za-z0-9_][A-Za-z0-9_-]{1,63})", query)
    result = fetch("https://mastodon.social/api/v2/search",
                   {"q": name, "type": "accounts", "limit": 40, "resolve": "false"}, timeout=15)
    if not isinstance(result, dict) or not isinstance(result.get("accounts"), list):
        raise ValueError("publication")
    for account in result["accounts"][:40]:
        if not isinstance(account, dict) or account.get("discoverable") is not True or account.get("suspended"):
            continue
        acct = account.get("acct", "")
        if not isinstance(acct, str) or not re.fullmatch(r"[\w.-]{1,64}(?:@[A-Za-z0-9.-]{1,253})?", acct):
            continue
        display = excerpt(account.get("display_name", ""))
        if name.casefold() not in (acct + " " + display).casefold():
            continue
        yield row(display or "@" + acct, "https://mastodon.social/@" + acct, "@" + acct)


def mastodon_tag(query):
    from fieldbook.providers.sources import fetch, row
    tag = publisher(r"#?(\w{2,80})", query)
    posts = fetch("https://mastodon.social/api/v1/timelines/tag/" + quote(tag), {"limit": 10}, timeout=15)
    if not isinstance(posts, list):
        raise ValueError("publication")
    for post in posts[:10]:
        if (not isinstance(post, dict) or post.get("visibility") != "public" or post.get("sensitive")
                or post.get("spoiler_text") or post.get("reblog")):
            continue
        if not any(isinstance(t, dict) and str(t.get("name", "")).casefold() == tag.casefold()
                   for t in post.get("tags", [])):
            continue
        status = str(post.get("id", ""))
        text = excerpt(post.get("content"))
        if text and re.fullmatch(r"[0-9]{1,22}", status):
            yield row(text, "https://mastodon.social/web/statuses/" + status, "#" + tag, post.get("created_at"))


def archive_movies(query, collection):
    from fieldbook.providers.sources import fetch, row
    if not re.fullmatch(r"[\w][\w '’-]{1,89}", query):
        raise ValueError("topic")
    result = fetch("https://archive.org/advancedsearch.php",
                   {"q": f'collection:{collection} AND mediatype:movies AND ("{query}")',
                    "fl[]": "identifier,title,date,collection,mediatype", "rows": 10, "output": "json"}, timeout=15)
    docs = result.get("response", {}).get("docs") if isinstance(result, dict) else None
    if not isinstance(docs, list):
        raise ValueError("publication")
    for item in docs[:10]:
        if not isinstance(item, dict) or item.get("mediatype") != "movies":
            continue
        memberships = item.get("collection")
        if collection not in (memberships if isinstance(memberships, list) else [memberships]):
            continue
        identifier = str(item.get("identifier", ""))
        if re.fullmatch(r"[\w-][\w.-]{0,199}", identifier):
            yield row(item.get("title") or identifier, "https://archive.org/details/" + identifier,
                      collection, str(item.get("date") or "")[:10])


PROVIDERS = {
    "HNAuthor": hn_author, "MastodonDirectory": mastodon_directory, "MastodonTag": mastodon_tag,
    "MoviesCollection": lambda q: archive_movies(q, "movies"),
    "CommunityMovies": lambda q: archive_movies(q, "opensource_movies"),
    "ProtonKey": contact_keys.public_key,
    "TikTokCreator": tiktok_creator,
    "TumblrBlog": lambda q: blog(q, "Tumblr"), "MediumStories": lambda q: blog(q, "Medium"),
    "YouTubeChannel": youtube, "TelegramChannel": lambda q: telegram(q, False),
    "TelegramPreview": lambda q: telegram(q, True), "EmailRep": lambda q: sender(q, "EmailRep"),
    "CleanTalk": lambda q: sender(q, "CleanTalk"),
}


PROVIDERS.update(zip_public.PROVIDERS)
