"""Auth-protected smoke checks on port 8765. Only built-in public examples, no case changes."""
from datetime import datetime,timezone
from http.cookiejar import CookieJar
import json
from pathlib import Path
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from fieldbook import access
from fieldbook.providers.live_results import CARDS, DIRECT
from fieldbook.providers import publication_reader


def request(path,body=None):
    data=json.dumps(body).encode() if body is not None else None
    req=urllib.request.Request("http://127.0.0.1:8765/"+path,data,
                               headers={"X-Fieldbook":"1","Content-Type":"application/json"})
    with client.open(req,timeout=55) as response:return json.load(response)


def run(key):
    name,_,example,_=CARDS[key]
    try:
        result=request("api/discover",{"providers":[key],"text":example})[0]
        if result.get("error") or not result.get("rows"):
            return key,name,example,False,result.get("error") or "Empty result"
        x=result["rows"][0]
        assert x["kind"]==key and x.get("retrieved")
        if key=="PublicInvite":summary=x["title"]+" · public community preview"
        elif key=="WalletExplorer":summary=f'{x["metadata"]["Transactions"]:,} transactions indexed, {len(x["activity"])} recent entries'
        elif key=="Committee":summary=f'{len(result["rows"])} reporting cycles returned'
        elif key=="AWSData":summary=f'{len(result["rows"])} public dataset results returned'
        elif key in publication_reader.CARDS:
            assert all(item["title"] and item["url"].startswith("https://") and item["metadata"]["Source format"] for item in result["rows"])
            title=" ".join(x["title"].replace("|"," ").split()[:8]).replace("<","&lt;")
            summary=f'{len(result["rows"])} returned · {title}'+(" …" if len(title)<len(x["title"]) else "")
        elif key=="MailPolicy":
            assert all(x["metadata"][field]!="Unavailable" for field in ("SPF","DMARC"))
            summary=x["summary"]
        else:
            assert isinstance(x["listed"],bool) and len(x["catalog"]["sha256"])==64
            summary=("Listed" if x["listed"] else "No match")+" · list downloaded "+x["catalog"]["downloaded"]
        return key,name,example,True,summary
    except Exception as exc:return key,name,example,False,type(exc).__name__


if __name__=="__main__":
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(CookieJar()))
    request("access/open",dict(code=access.code_for(8765)))
    try:
        cards=request("api/sources")["live_cards"]
        assert set(cards)==set(CARDS)
        with ThreadPoolExecutor(max_workers=4) as pool:
            checks=list(pool.map(run,CARDS))
        report=["# Fieldbook live verification","",
            "Checked on the running laptop service at "+datetime.now(timezone.utc).isoformat(timespec="seconds")+".",
            "These examples used only public data and reserved test indicators. The checks did not save evidence. Results can change.",
            "","| Provider | Coverage | Example | Outcome |","|---|---|---|---|"]
        for key,name,example,passed,summary in checks:
            role="Published content" if key in publication_reader.CARDS else "Defensive check" if key=="MailPolicy" else "Original provider" if key in DIRECT.values() else "Alternative source"
            print(name,passed,summary.encode("ascii","replace"))
            report.append(f'| {name} | {role} | {example} | {summary if passed else "Unavailable · "+summary} |')
        report+=["","A negative advisory check means no matching entry in one list. This is not proof of safety. The FEC example covers a US committee, not individual donors. The Bitcoin figures reflect the provider’s indexed data."]
        Path("phase1/private/live-verification.md").write_text("\n".join(report)+"\n",encoding="utf-8")
        if not all(x[3] for x in checks):raise SystemExit(1)
    finally:request("access/lock",{})
