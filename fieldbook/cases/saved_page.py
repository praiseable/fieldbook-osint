from html.parser import HTMLParser
from urllib.parse import urljoin

class SavedPage(HTMLParser):
    """Read saved public pages without executing scripts or loading resources."""
    def __init__(self):
        super().__init__()
        self.ignore = None
        self.title = False
        self.parts, self.headings, self.links = [], [], []
        self.info = {}

    def handle_starttag(self,tag,attrs):
        a = dict(attrs)
        if self.ignore: return
        if tag in ("script","style","noscript","svg","template"): self.ignore=tag
        if tag=="title": self.title=True
        if tag=="meta":
            key=(a.get("property") or a.get("name") or "").lower()
            if key in ("author","description","article:published_time","og:url","og:title"):
                self.info[key]=(a.get("content") or "")[:600]
        if tag=="link" and a.get("rel")=="canonical": self.info["canonical"]=a.get("href")
        if tag=="a" and a.get("href") and len(self.links)<500: self.links.append(a["href"][:600])

    def handle_endtag(self,tag):
        if tag==self.ignore: self.ignore=None
        if tag=="title": self.title=False

    def handle_data(self,data):
        if not self.ignore and data.strip():
            (self.headings if self.title else self.parts).append(data.strip())

    def report(self,extract):
        out=extract(" ".join(self.parts)[:80000])
        base=self.info.get("canonical") or self.info.get("og:url") or ""
        urls=set(out["URLs"])
        for href in self.links:
            try: u=urljoin(base,href)
            except ValueError: continue
            if u.startswith(("http://","https://")): urls.add(u)
        out["URLs"]=sorted(urls)[:50]
        return dict(kind="Saved webpage",title=" ".join(self.headings)[:300],metadata=self.info,**out)
