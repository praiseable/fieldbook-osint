"""Read the private collection as data, without loading scripts."""
from fieldbook import ROOT
from functools import lru_cache
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit
import re
import json
import hashlib
from fieldbook.library.archive_forms import inspect_forms

PRIVATE=ROOT/"phase1/private/tools"
# Destination, source selector and a plain description of the available subset.
ROUTES={
"Address":("search","Places","Place names and map links. No property owner records."),
"API":("phone","","Optional Twilio carrier lookup and enrolled Telnyx enterprise reputation."),
"APILinks":("search","Companies","Public catalog access. No legacy provider accounts imported."),
"Breaches":("search","Incidents","Public Have I Been Pwned incident disclosures by organization. No individual accounts."),
"Business":("search","Companies","Legal entity names, LEIs and registration status from GLEIF."),
"Communities":("search","Discussion","Public Hacker News discussions by topic."),
"Currencies":("search","Prices","Coinbase spot price pairs. No wallet attribution."),
"Documents":("search","Documents","Internet Archive texts and local PDF inspection."),
"Domain":("search","Wayback","Check archived captures. Record checks also supports saved RDAP and verdict files."),
"Email":("entities","email","Parse a supplied address and derive its domain locally."),
"Facebook":("capture","Facebook","Record a supplied post URL, quotation and date."),
"Images":("search","Commons","Wikimedia image descriptions and manual reverse-image services."),
"Instagram":("capture","Instagram","Record a supplied post URL, quotation and date."),
"IP":("entities","ip","IPv4 and IPv6 classification. Use Record checks for local country, registration and blocklist files."),
"LinkedIn":("capture","LinkedIn","Record a supplied public post and citation."),
"Location":("utility","coordinates","Convert coordinates and open a map."),
"Name":("capture","Attribution","Document an author credited by a supplied source."),
"Pastes":("text","","Inspect supplied text locally."),
"Radio":("media","Radio","Broadcast links and Radio Browser station catalog. No remote receiver control."),
"Search":("search","News","News, encyclopedia, research and manual web searches."),
"Telephone":("phone","","Plan metadata, opt-in US FCC complaints, call logs and contacts."),
"Twitter":("capture","X / Twitter","Record a supplied post URL, quotation and date."),
"Username":("capture","Attribution","Record a credited handle from a supplied source. No account discovery."),
"Vehicle":("search","Vehicle","Decode a VIN using NHTSA vehicle specifications."),
"Video":("media","Video","Private video directory. Availability depends on the original broadcasters."),
"Videos":("search","Video","Internet Archive films and local YouTube link parsing."),
"index":("text","","Original book landing page replaced by the case desk."),
"License":("","","Michael Bazzell © 2024. Private use only. No commercial use or distribution.")
}


@lru_cache(maxsize=1)
def index():
    if not PRIVATE.is_dir() or not (ROOT/"inventory.js").is_file():
        return dict(pages=[],media=[],forms=[])
    manifest=json.loads((ROOT/"inventory.js").read_text(encoding="utf8").split("=",1)[1].strip().rstrip(";"))
    for item in manifest["files"]:
        if item["group"]=="Streams":
            if hashlib.sha256((PRIVATE.parent/item["path"]).read_bytes()).hexdigest()!=item["sha256"]:
                raise ValueError("Broadcast file does not match the audited manifest")
    pages=[]
    for f in manifest["files"]:
        if f["group"]=="Pages":
            name=Path(f["path"]).stem
            mode,option,detail=ROUTES[name]
            pages.append(dict(name=name,mode=mode,option=option,detail=detail,forms=f["forms"]))
    media=[]
    def keep(title,link,group,section=0):
        link=unescape(link).strip()
        if link.startswith("https://www.hlsplayer.org/play?url="):
            link=link.split("?url=",1)[1]
        if link.startswith("https://www.youtube-nocookie.com/embed/"):
            link="https://www.youtube.com/watch?v="+link.split("/embed/")[1].split("?")[0]
        if urlsplit(link).scheme not in ("http","https"):return
        media.append(dict(title=title.strip(),url=link,group=group,section=section))
    for f in sorted((PRIVATE/"video").glob("*.html")):
        match=re.search(r'(?:<source src=|<iframe[^>]*?src=|file:\s*)"(https?://[^"]+)',f.read_text(encoding="utf8"),re.I)
        if match:keep(f.stem,match[1],"Video")
    radio=PRIVATE/"Radio.html"
    if radio.exists():
        blocks=re.findall("<select.*?</select>",radio.read_text(encoding="utf8"),re.S)
        for i,block in enumerate(blocks):
            if i==1:continue
            for link,label in re.findall(r'<option value="(https?://[^"]+)">([^<]+)',block):
                section=["News","Receiver","Directory","Directory","Aviation","Aviation","Rail","Rail","Amateur","Amateur","Marine","Marine","Other","Other"][i]
                keep(section+" · "+unescape(label),link,"Radio",i+5)
    return dict(pages=pages,media=media,forms=inspect_forms(PRIVATE.parent,manifest))
