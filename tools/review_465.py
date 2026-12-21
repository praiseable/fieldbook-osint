"""Reconcile the 271 + 194 baseline against the supplied ZIP and the authenticated portal tests."""
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from fieldbook.library import archive_forms
from fieldbook.library import collection
from fieldbook.providers import zip_access
from fieldbook.providers import zip_providers
from tools.audit_281 import DEFAULT
from tools.form_report import cell

PRIVATE = collection.PRIVATE.parent
BASELINE = PRIVATE/"coverage-271-194.csv"
DIGEST = "0c546ba9b4762664b89adcb3de5491140992364b46c1fe290e449c7ed25c8ac4"
NOTES = {}


def note(page, numbers, reason):
    for number in numbers:
        NOTES[page,number] = reason


note("Address",[2],"The original GISgraphy geocoder returned HTTP 404 for a public landmark. The earlier Google link is a different service.")
note("Address",[3],"Zillow property details require an authorized listing source. No personal property dossier is collected.")
note("Address",[5],"Address-based general search retained as a manual reference. No residential records are imported.")
note("Business",[2,16],"The US Courts search endpoint returned HTTP 202 with an empty response. No court result was available to verify.")
note("Business",[5,19],"JudyRecords case search has no verified authorized data connector in this installation.")
note("Business",[6,20],"The original search.foia.gov host failed to resolve. The replacement page did not supply matching search results.")
note("Business",[8,22],"Trellis rulings by jurisdiction require provider access. The web search alone supplies no ruling records to Fieldbook.")
note("Business",[9],"The original action searches officers. The company's public registry search on row 23 cannot provide this result.")
note("Business",[10,24],"The original AIHIT company endpoint returned HTTP 502 for the corresponding query field.")
note("Business",[12],"OpenSecrets returned HTTP 403. No provider record was imported.")
note("Communities",[16],"The original Imgur subreddit link redirects to a tag page. A tag page does not verify the original subreddit gallery.")
note("Communities",[17],"The original is a Reddit-scoped reverse image search. No image matching provider was available to verify it.")
note("Communities",[38],"The original is a Google search scoped to Meetup events. The direct Meetup page returned unrelated recommendations.")
note("Communities",[42,43],"The completed or sold listing filter cannot be verified with the active-listing Browse connector. Provider web access was refused.")
note("Communities",[51,52],"Pinterest search supplied a client-rendered shell without verifiable results. Single public publisher feeds are separate.")
note("Communities",[55],"Disboard returned HTTP 403. No access challenge was bypassed.")
note("Communities",[58],"The Discordbee directory timed out.")
note("Communities",[62],"Parler served the general site page without the requested hashtag results.")
note("Communities",[64,65,66],"Gab refused the public web check. No authenticated group or status directory is configured.")
note("Communities",[78],"Telemetr returned HTTP 403 on the directory search.")
note("Currencies",[10],"Chainabuse reports require separate approved access. A balance check provides no abuse evidence.")
note("Currencies",[11],"BitcoinWhosWho attribution or reports are not supplied by an address balance API.")
note("Currencies",[12],"OXT has no verified address response in this integration.")
note("Currencies",[19],"The ZIP button is labeled Bitcoin SV but its code opens a Bitcoin URL. No chain was guessed for automated queries.")
note("Currencies",[26],"No verified ScamSearch report interface is available. A transaction count does not establish fraud.")
note("Documents",[12,13],"Automated discovery of third-party drive or document contents is outside the public publication search.")
note("Documents",[18],"RefSeek refused the public document search with HTTP 403.")
note("Documents",[24],"The PowerShow public search timed out.")
note("Documents",[26],"Scribd returned a webpage without usable search results. No restricted documents are retrieved.")
note("Domain",[25],"The Archive.md snapshot request timed out. Alternate web archives remain separate.")
note("Domain",[27],"Library of Congress web archive requests returned HTTP 403. No snapshots verified.")
note("Domain",[57],"Similarweb traffic estimates need a licensed data plan and report parameters.")
note("Domain",[74],"No authenticated Web of Trust reputation endpoint was available for the requested scorecard.")
note("Facebook",[36,37,39,40,41,42,43,44,46],"The ZIP uses Facebook's site search. An authorized Page connection does not grant site-wide search for this category.")
note("Facebook",[55,56,57],"The ZIP encodes a historical date filter into Facebook web search. No approved site-wide historical search is available.")
note("Images",[1,2,3,4,5,7],"The provider must compare the image itself. No authorized matching interface was verified. No image was submitted.")
note("Images",[14],"This is Facebook-wide photo search. An authorized Page feed cannot reproduce it.")
note("Images",[18],"Tumblr search failed during connection. The existing public blog reader uses a specific publisher.")
note("LinkedIn",[2,6,7,8,9],"The original LinkedIn search category requires appropriate platform access. No authenticated search entitlement is configured.")
note("LinkedIn",[10],"A public LinkedIn job page was reachable. There is no authorized jobs-search API connection on this laptop.")
note("Location",[12,13,14,15],"The Bing embed returned hybrid imagery for the oblique mode. The requested directional aerial view was not verified.")
note("Location",[16,17,18,19],"Bing returned a road map for the street mode. It did not reproduce the requested heading.")
note("Location",[20,21,23,27,28],"The original map service did not display a usable embedded map in the browser check.")
note("Location",[25],"The Mapillary embed remained on its loading screen. No authorized imagery token is configured.")
note("Location",[29,30,31,32],"The original is a provider-specific land or real-estate map. No licensed parcel or listing data is available.")
note("Search",[14],"The Searx host returned a bot challenge instead of a JSON search response.")
note("Search",[16,17],"The provider returned a page without verifiable search results. The embedded page did not render usable results.")
note("Videos",[7,8,9,10,27,28,29],"The source sends a thumbnail to one or more reverse image services. No authorized image matching provider has been verified.")
note("Videos",[18],"No verified Yandex video results were obtained. Image search is a separate service.")
note("Videos",[21],"A Facebook Page connection cannot search all Facebook videos.")


def verify_source(archive_path, baseline):
    """Check every original form and function as data. Never execute or export the scripts."""
    result={}
    with ZipFile(archive_path) as z:
        files=[f for f in z.infolist() if not f.is_dir()]
        for entry in files:
            relative=Path(entry.filename)
            if relative.parts[0]=="tools":
                relative=Path(*relative.parts[1:])
            if relative.is_absolute() or ".." in relative.parts or relative.drive:
                raise ValueError("Invalid ZIP member path")
            data=z.read(entry)
            if data!=(collection.PRIVATE/relative).read_bytes():
                raise ValueError("File mismatch: "+relative.name)
            page=relative.stem
            if relative.suffix.lower()!=".html" or not any(k[0]==page for k in baseline):
                continue
            parsed=archive_forms.FormList()
            parsed.feed(data.decode("utf8"))
            parsed.finish()
            handlers={m[1]:m[2] for script in parsed.scripts
                      for m in re.finditer(r"function\s+([\w$]+)\s*\([^)]*\)\s*\{([^}]+)",script)}
            for i,control in enumerate(parsed.forms,1):
                key=page,i
                if key not in baseline:
                    continue
                for field in ("label","handler","controls","line","inputs","original","opens"):
                    if str(control[field])!=baseline[key][field]:
                        raise ValueError((key,field))
                body=handlers.get(control["handler"])
                if not body or key in result:
                    raise ValueError(("Check original handler",key))
                result[key]=dict(member=entry.filename,sha256=hashlib.sha256(data).hexdigest())
    if result.keys()!=baseline.keys():
        raise ValueError("A form is missing from the supplied ZIP")
    return result,len(files)


def export(name,rows):
    with (PRIVATE/name).open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(list(rows[0]))
        for r in rows:
            writer.writerow([cell(v) for v in r.values()])


def audit(archive_path=DEFAULT):
    if hashlib.sha256(BASELINE.read_bytes()).hexdigest()!=DIGEST:
        raise ValueError("The comparison list changed.")
    with BASELINE.open(encoding="utf-8-sig",newline="") as file:
        before={(r["page"],int(r["number"])):r for r in csv.DictReader(file) if r["status"] in ("Unavailable","External")}
    if Counter(r["status"] for r in before.values())!={"Unavailable":271,"External":194}:
        raise ValueError("Recheck starting inventory")
    source,files=verify_source(archive_path,before)
    checks=json.loads((PRIVATE/"verification-465.json").read_text(encoding="utf8"))
    current={(r["page"],r["number"]):r for r in collection.index()["forms"]}
    rows=[]
    for key,old in before.items():
        pg,n=key
        r=current[key]
        test=checks.get(f"{pg}-{n}",{})
        credential=zip_access.FORMS.get(key,"")
        requirement=r["needed_key"]
        if r["status"]=="Provider":
            if not(test.get("ok") and test.get("rows") and test.get("reports") and test["key"]==r["option"]):
                raise ValueError(("Missing live evidence",key))
            disposition="Live map" if pg=="Location" and n in zip_providers.MAPS else "Live result"
            reason=r["description"]
        elif credential:
            disposition="Connector awaiting access"
            requirement=zip_access.requirements(credential)
            reason=zip_access.CARDS[credential][0]+" requires approved access. The original external action remains available. Simulated response only."
        elif r["status"]=="External":
            disposition="External only"
            reason=NOTES[key]
        else:
            disposition=r["outcome"]
            reason=r["original_note"]
        rows.append(dict(page=pg,number=n,label=r["label"],before=old["status"],current=r["status"],
                         outcome=disposition,scope_or_blocker=reason,credential_names=requirement,
                         provider_key=test.get("key",credential or r["original_action"]),
                         browser_check_utc=test.get("checked",""),sample_rows=test.get("rows",""),
                         json_pdf="Passed" if test.get("reports") else "",original_type=r["original"],
                         inputs=r["controls"],line=r["line"],handler=r["handler"],**source[key]))
    export("review-465.csv",rows)
    export("live-465.csv",[r for r in rows if r["json_pdf"]])
    export("access-465.csv",[r for r in rows if r["outcome"]=="Connector awaiting access"])
    export("external.csv",[r for r in rows if r["current"]=="External"])
    print(files,"ZIP files matched.",len(rows),"original controls and handlers verified.")
    print(Counter(r["outcome"] for r in rows))
    return rows


if __name__=="__main__":
    audit()

