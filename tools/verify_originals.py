"""Verify only the original publication inputs against the local authenticated service."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
import json
from pathlib import Path
from urllib.request import build_opener, Request, ProxyHandler, HTTPCookieProcessor
from fieldbook import access
from fieldbook.providers import original_sources as original


def request(path, body=None):
    req = Request("http://127.0.0.1:8765/" + path, None if body is None else json.dumps(body).encode(),
                  headers={"Content-Type": "application/json", "X-Fieldbook": "1"})
    with client.open(req, timeout=50) as r:
        return json.load(r)


def check(name):
    query = original.CARDS[name][2]
    result = request("api/discover", {"text": query, "providers": [name]})[0]
    if not result["rows"] or result.get("error"):
        return False, result.get("error", "Missing result")
    item = result["rows"][0]
    assert item["kind"] == name and item["query"] == query and item["retrieved"] and item["title"]
    if name == "ProtonKey":
        import hashlib
        assert item["public_key"].startswith("-----BEGIN PGP PUBLIC KEY BLOCK-----")
        assert hashlib.sha256(item["public_key"].encode("ascii")).hexdigest() == item["metadata"]["File SHA-256"]
        return True, "Verified public key · " + item["metadata"]["Primary fingerprint"] + " · " + item["retrieved"]
    if name == "TikTokCreator":
        assert item["url"] == "https://www.tiktok.com/@tiktoknewsroom" and item["metadata"]["Creator"] == "TikTok Newsroom"
        assert "html" not in item
        return True, f'{item["title"]} · {item["retrieved"]}'
    if name == "TelegramChannel":
        assert item["url"] == "https://t.me/telegram"
        return True, f'{item["title"][:80]} · public channel · {item["retrieved"]}'
    if name == "TelegramPreview":
        assert item["entries"] and all(p["url"].startswith("https://t.me/telegram/") for p in item["entries"])
        return True, f'{len(item["entries"])} broadcast entries · {item["retrieved"]}'
    if name in original.VERIFIED.values():
        expected = {"YouTubeChannel": "https://www.youtube.com/YouTube", "TumblrBlog": "https://staff.tumblr.com/",
                    "MediumStories": "https://medium.com/@Medium"}[name]
        assert item["url"] == expected
        assert 0 < len(item["entries"]) <= 10 and all(row["title"] and row["published"] and row["url"].startswith("https://")
                                                     for row in item["entries"])
    return True, f'{item["title"][:80]} · {len(item["entries"])} entries · {item["retrieved"]}'


if __name__ == "__main__":
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    request("access/open", {"code": access.code_for(8765)})
    try:
        sources = request("api/sources")
        assert set(sources["original_cards"]) == set(original.CARDS)
        archive = request("api/collection")["forms"]
        baseline = [x for x in archive if x["last_review"] == "Unavailable"]
        assert len(baseline) == 281 and len({(x["page"], x["number"]) for x in baseline}) == 281
        assert sum(x["status"] == "Unavailable" for x in baseline) == 281 - len(original.LIVE_FORMS) - sum(bool(f.get("verified_at")) for f in baseline)
        with ThreadPoolExecutor(max_workers=5) as pool:
            jobs = {name: pool.submit(check, name) for name in original.CARDS if name not in original.KEYS}
        lines = ["# Original form verification", "",
                 "Service checked on this computer at " + datetime.now(timezone.utc).isoformat(timespec="seconds") + ".",
                 "The public examples use the archived inputs. Sender keys are checked for presence only. No messages or personal data were submitted. No case changes were made.", "",
                 "| Source row | Provider | Input | Result |", "|---|---|---|---|"]
        passing = True
        for (page, n), name in original.FORMS.items():
            if name in original.EMBED_DESCRIPTION:
                sample = "10000 kHz AM" if name == "KiwiSDR" else "NASA"
                lines.append(f"| {page} {n} | {name} | {sample} | Browser viewer, requires a separate Edge test |")
                continue
            card = original.CARDS[name]
            if name in original.KEYS:
                note = "Present, unverified" if sources["original_keys"][name] else "Missing"
                summary = note + " · " + original.KEYS[name]
            else:
                ok, summary = jobs[name].result()
                if name in original.VERIFIED.values() and not ok:
                    passing = False
            print(name, summary.encode("ascii", "replace"))
            lines.append(f'| {page} {n} | {card[0]} | {card[2] or "No submission"} | {summary.replace("|", " ")} |')
        lines += ["", "The two TikTok controls share a single creator card request. The blog and channel results show up to ten entries, with the source and publication date. They do not reproduce the provider’s complete website. Telegram is limited to public broadcast content.", "",
                  "[Original handler audit](original-281.csv) · [Project update](../../README.md)"]
        Path("phase1/private/original-verification.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
        if not passing:
            raise SystemExit(1)
    finally:
        request("access/lock", {})

