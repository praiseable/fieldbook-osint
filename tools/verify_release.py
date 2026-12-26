"""Read-only deployment checks for the local Windows service."""
from pathlib import Path
import hashlib
import json
import sqlite3
import sys
import urllib.request
import urllib.error
from http.cookiejar import CookieJar

from fieldbook import access
from fieldbook.cases import snapshots


def state():
    with sqlite3.connect("file:cases.sqlite3?mode=ro",uri=True) as db:
        h=hashlib.sha256()
        for sql in ("select id,name from cases order by id","select id,cid,created,source,note,data from items order by id"):
            for row in db.execute(sql):
                h.update(json.dumps(row).encode())
        return h.hexdigest()


def check(preflight=False):
    base="http://127.0.0.1:8765"
    browser=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(CookieJar()))
    def invoke(url,body=None):
        with browser.open(urllib.request.Request(base+url, None if body is None else json.dumps(body).encode(),
                            headers={"X-Fieldbook":"1","Content-Type":"application/json"}),timeout=12) as r:
            return r.read()
    try:
        invoke("/api/cases")
        raise RuntimeError("Unauthenticated access was allowed")
    except urllib.error.HTTPError as exc:
        assert exc.code==401
    invoke("/access/open",dict(code=access.code_for(8765)))
    try:
        assert b"tools.js" in invoke("/")
        forms=json.loads(invoke("/api/collection"))["forms"]
        health=json.loads(invoke("/api/v1/modules"))
        info=json.loads(invoke("/api/sources"))
        assert len(forms)==746 and health["available"]
        if health["active"]:raise RuntimeError("Wait for active worker jobs before restarting")
        if not preflight:
            assert b"monitor.js" in invoke("/monitor")
            assert b"Review entry" in invoke("/monitor.js")
            assert b"Case monitor" in invoke("/")
            assert b"toolsLink" in invoke("/monitor")
            assert b"zipPages" in invoke("/?tools=Search")
            assert b"pendingReasons" in invoke("/?tools=pending")
            assert b"zipInput" in invoke("/tools.js")
            assert b"Research Library" in invoke("/inventory.html")
            assert b"Research Library" in invoke("/monitor")
            assert invoke("/?library=Search")==invoke("/")
            meta=json.loads(invoke("/api/monitor"))
            assert len(meta["feeds"])==12
            assert {case["id"] for case in meta["cases"]}=={case["id"] for case in json.loads(invoke("/api/cases"))}
            assert b"social.js" in invoke("/monitor") and b"Social monitoring" in invoke("/social.js")
            assert set(meta["networks"])=={"x","facebook","instagram","reddit","tiktok"}
            assert meta["networks"]["instagram"]["extra"]["key"]=="hashtag_instagram"
            assert meta["networks"]["tiktok"]["extra"]["key"]=="research_tiktok"
            print("Monitor assets, 12 feeds, social options and shared case IDs verified.")
            from fieldbook.providers import zip_access
            from fieldbook.providers import zip_providers
            assert b"zipPreview" in invoke("/research.js")
            assert b"registerZipSource" in invoke("/tools.js")
            assert set(info["zip_cards"])==set(zip_access.CARDS)
            mapped={(x["page"],x["number"]):x for x in forms}
            for key,name in {**zip_providers.RESTORED,**zip_providers.FORM_SOURCES,("Currencies",13):"WalletExplorer"}.items():
                r=mapped[key]
                assert r["inside"] and r["option"]==name and r["status"]=="Provider"
            for key,name in zip_access.FORMS.items():
                r=mapped[key]
                assert (r["inside"] and r["option"]==name) if name in info["names"] else r["status"]=="External"
            print("ZIP entries verified",len(zip_providers.FORM_SOURCES)+len(zip_providers.RESTORED)+1,
                  "Conditional entries",len(zip_access.FORMS),"Remaining external links",sum(r["status"]=="External" for r in forms))
        if preflight:
            if any(c["running"] for c in json.loads(invoke("/api/monitor"))["cases"]):
                raise RuntimeError("Wait for the current collection to finish.")
            assert json.loads(invoke("/api/cases"))
            print("Authenticated case service available. No active worker jobs.")
            return
        assert b"viewPublication" in invoke("/publication.js")
        if "Arquivo" in info["names"]:
            assert b"checkRecords" in invoke("/expanded.js")
            assert sum(f.get("previous")=="Unavailable" for f in forms)==438
            print("Forms with routes",sum(bool(f["mode"]) for f in forms),"Unavailable",sum(not f["mode"] for f in forms))
            print("FTC configured:",info["ftc"],"YouTube configured:",info["youtube"])
        if "Incidents" in info["names"]:
            assert b"findEvidence" in invoke("/inside.js")
            baseline=[f for f in forms if f.get("baseline")=="Unavailable"]
            assert len(baseline)==312
            print("Results within Fieldbook",sum(f["inside"] for f in forms),"new",sum(f["inside"] for f in baseline))
            print("Marketing credentials present", {k:info[k] for k in ("moz","spyfu","sharedcount")})
        if "live_cards" in info:
            review=[f for f in forms if f.get("review")=="Unavailable"]
            assert len(review)==283
            if "readers" in info:
                from fieldbook.providers import live_results
                assert set(info["live_cards"])==set(live_results.CARDS)
                assert sum(f["last_review"]=="Unavailable" for f in forms)==281
                if "original_cards" in info:
                    from fieldbook.providers import original_sources as original
                    assert set(info["original_cards"])==set(original.CARDS)
                    for pair,source in {**original.COLLECTIONS,**original.VERIFIED}.items():
                        form=next(f for f in forms if (f["page"],f["number"])==pair)
                        assert form["inside"] and form["option"]==source and source in info["names"]
                    expected = dict(original.LIVE_FORMS)
                    for f in forms:
                        if f.get("verified_at"):
                            pair = f["page"], f["number"]
                            expected[pair] = {**original.KEYED, **original.BLOCKED}[pair]
                    assert sum(bool(f["related"]) for f in forms)==len(set(live_results.RELATED)-set(original.FORMS))
                    assert sum(bool(f.get("excluded_before")) for f in forms)==266
                    assert sum(f["status"]=="Unavailable" for f in forms)==281-len(expected)
                    assert {(f["page"], f["number"]):f["option"] for f in forms if f["outcome"]=="Live"}==expected
                    print("Current original providers verified. Sender key presence:",info["original_keys"])
                else:assert sum(bool(f["related"]) for f in forms)==len(live_results.RELATED)
                assert b"offerReader" in invoke("/inside.js")
                print("Verified public readers, mail policy and related form mappings.")
            else:assert len(info["live_cards"])==6
            assert sum(bool(f["live"]) for f in review if not f.get("original_action"))==2
            assert sum(bool(f["alternative"]) for f in review)==8
            print("Earlier 283-form snapshot verified.")
        assert json.loads(invoke("/api/cases"))
        print("Paired access, form count, worker health and case read passed.")
        print(len(info["names"]),"public sources. Twilio configured:",info["twilio"],"Telnyx configured:",info["telnyx"])
    finally:
        invoke("/access/lock",{})


if __name__=="__main__":
    if sys.argv[1]=="snapshot":
        print(snapshots.snapshot(Path("cases.sqlite3").resolve()).name)
    elif sys.argv[1]=="state":
        print(state())
    else:
        check(preflight=sys.argv[1]=="preflight")
