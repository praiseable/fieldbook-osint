"""Generate the private coverage CSV and change report from the runtime inventory."""
from collections import Counter
import csv
from fieldbook.library.collection import index,PRIVATE

COLUMNS="page number line label handler original inputs controls opens previous baseline review last_review excluded_before original_task outcome needed_key original_action original_note live alternative related inside status description mode option fallback".split()


def cell(value):
    return "’"+value if isinstance(value,str) and value.startswith(("=","+","-","@")) else value


def generate():
    forms=index()["forms"]
    old=[x for x in forms if x["previous"]=="Unavailable"]
    if len(old)!=438 or len(forms)!=746:raise ValueError("Check the original and baseline inventory")
    latest=[x for x in forms if x["baseline"]=="Unavailable"]
    if len(latest)!=312:raise ValueError("Check the second inventory")
    current=[x for x in forms if x["review"]=="Unavailable"]
    if len(current)!=283:raise ValueError("Check the 283-form snapshot")
    remaining=[x for x in forms if x["last_review"]=="Unavailable"]
    if len(remaining)!=281:raise ValueError("Check the 281-form snapshot")
    private=PRIVATE.parent
    pending=[x for x in forms if not x["mode"]]
    counts=Counter(x["status"] for x in forms)
    reasons=Counter(x["outcome"] for x in pending)
    originals=Counter(x["original"] for x in pending)
    inside=sum(x["inside"] for x in forms)
    restored=sum(x["outcome"]=="Live" for x in remaining)
    for name,records in (("coverage",forms),("pending",pending),("remaining-review",old),("review-312",latest),("review-283",current),("review-281",remaining),("inside", [x for x in forms if x["inside"]])):
        with (private/(name+".csv")).open("w",encoding="utf-8-sig",newline="") as out:
            rows=csv.writer(out)
            rows.writerow(COLUMNS)
            for f in records:rows.writerow([cell(f[k]) for k in COLUMNS])
    lines=["# Original forms review","",
           "## Current availability","",
           f"Fieldbook lists [{len(forms)} original forms](coverage.csv). [{len(pending)} remain unavailable](pending.csv). "
           f"Of those, {originals['Browser links']} opened provider websites and {originals['Script']} used scripts. "
           "Provider websites and their underlying data are separate from the supplied HTML.","",
           "| Reason | Forms |","|---|---:|",
           *[f"| {name} | {amount} |" for name,amount in reasons.most_common()],"",
           f"Of {inside} in-app workflows, {counts['Provider']} are provider forms. The in-app count also includes local processing, alternatives and integrations requiring credentials. "
           "The current portal separates these options from the historical review groups.","",
           "Communities 19 and 71 now show a public Hacker News byline and directory-listed Mastodon matches. Communities 72 and Videos 24 and 25 now show public hashtag posts, Movies and Community Video search results inside Fieldbook. These last three previously opened external links.","",
           "## Follow-up on the 465 selected controls","",
           "[Full row-by-row review](review-465.csv) · [Browser-verified results](live-465.csv) · [Provider access](access-465.csv) · [Current external links](external.csv)","",
           "Five formerly unavailable publication forms and 31 former links now return content in Fieldbook. Ten of these use interactive embedded maps. The other 26 display provider data, public cards or imagery. Each sample was checked in an isolated case in Edge and exported to JSON and PDF. The coverage notes identify reduced scope, including the public Flickr stream and organization-only results.","",
           "Another 64 external controls have conditional API integrations. They keep the external route while credentials are missing. Fixture checks do not establish live access.","",
           "## The 266 previously excluded forms","",
           "The [266-row audit](review-266.csv) matches each entry to its original page, control, line, JavaScript handler and page digest. The originals consisted of 261 web launchers and five API scripts. Unknown providers were not called with personal data. The evidence column distinguishes inspection from a live test.",
           "",
           "The first three restored actions used limited inputs. Facebook Pages and Instagram publication cards render in publisher-controlled frames. Their contents stay with the publisher. The operator can confirm the visible page and save a citation. Email 19 retrieves Proton’s public key for a contact with a known fingerprint. The X timeline was rate-limited. The current Snapchat public page now provides a card. See the current reason counts above.",
           "",
           "## Original controls from the 281-form baseline","",
           "The [individual audit](original-281.csv) lists every control, its page and source line, operation, result status, and required key where applicable. [Live test results](original-verification.md) are from the authenticated laptop service.",
           "",
           "Three rows now accept the original publication name and return the page title with up to ten entries. These are Username 23 (Tumblr), 25 (Medium) and 26 (YouTube). Communities 28 and Username 21 share the original TikTok public creator card. The current list shows reasons for the remaining unavailable actions.",
           "",
           f"Use Tool directory → Original forms → Review outcome → Live to see all {restored} controls recovered from this baseline.",
           "",
           "## Earlier review of the 281 unavailable forms","",
           "The archive supplied 276 browser launchers and five Breach Directory API forms in this group. Fieldbook keeps unavailable originals separate from the narrower actions below. That review added eight checks linked from 13 rows. Eight other rows already had alternative public checks. Each result must be reviewed before saving.",
           "",
           "[All 281 rows](review-281.csv) · [Verification on this laptop](live-verification.md) · [Project update](../../README.md)","",
           "| Original row | New action | Required input |",
           "|---|---|---|",
           "| Username 18 | X excerpt | A public X status link |",
           "| Username 23 | Tumblr titles, dates and topics | Public blog URL |",
           "| Username 25 | Medium headlines, dates and topics | Publication URL on medium.com |",
           "| Username 26 | YouTube releases | Channel URL |",
           "| Communities 19 | Hacker News story, points and comment count | Story link |",
           "| Communities 71 | Mastodon post excerpt and date | Public post link on mastodon.social |",
           "| Email 25 and Images 20–22 | Flickr title, license and preview dimensions | Public photo URL |",
           "| Domain 7, 10 and 14 | SPF and DMARC declarations | A mail domain you administer |",
           "",
           "None of these readers searches for a person or maps an email to an account. Mail policy covers only direct declarations. Third-party DNS dashboards, scans and full DNS reports remain outside this workflow. This table describes the earlier review. Check coverage.csv for the current mapping.",
           "",
           "## Review of 283 unavailable forms","",
           "Of these 283 controls, 278 opened a third-party page and five used the Breach Directory API. Two original providers now return in-app results. At that point the 281 remaining provider actions included eight forms with a separate live alternative. The provider status stays unavailable for those eight.",
           "",
           "[283 forms with reasons and live alternatives](review-283.csv) · [Current coverage](coverage.csv) · [In-app workflows](inside.csv)","","| Original control | Live output | Scope |","|---|---|---|",
           "| Currencies 15 | [WalletExplorer](https://www.walletexplorer.com/api) | The archive label says wallet ID but the form submitted an address. Enter a public Bitcoin address to see indexed balance, transaction count and up to ten recent signed amounts. No owner attribution. |",
           "| Communities 54 | [Discord](https://docs.discord.com/developers/resources/invite) | Preview a published vanity invite for a discoverable community. Requires a full invite URL. No invite guessing, private groups or member details. |",
           "| IP 24 | [Spamhaus DROP](https://www.spamhaus.org/blocklists/do-not-route-or-peer/) | Local comparison against an advisory list. This is separate from ThreatCrowd. |",
           "| Domain 66, 69 and 73 | [CERT Polska](https://cert.pl/lista-ostrzezen/) | Exact local match against the public warning list. No site scan or reputation score. |",
           "| Documents 16 | [AWS Registry of Open Data](https://registry.opendata.aws/) | Search officially published dataset entries only. |",
           "| Business 13 | [OpenFEC](https://api.open.fec.gov/developers/) | Federal committee totals by cycle. No individual donation history. |",
           "| Business 27 and Telephone 24 | [FCC](https://opendata.fcc.gov/Consumer/Consumer-Complaints-Data-Unwanted-Calls/vakf-fz8e) | Opt-in aggregate complaint totals for a US number given during calls, separate from caller ID. No identity lookup. |",
           "",
           "The Telegram preview timed out in two connection tests. Other outstanding workflows are grouped by reason below. These limits describe what Fieldbook implements. They are not claims that each third-party service is offline.",
           "",
           "## Prior review of 312 forms","",
           "Of the 312 previously unavailable forms, 307 contained browser-opening statements. The other five were Breach Directory API controls. The HTML does not contain the underlying provider databases.",
           "",
           "Current totals appear at the top of this report. Multiple forms can use the same function.",
           "",
           "[Review all 312](review-312.csv) · [All in-app forms](inside.csv) · [All 746 forms](coverage.csv)","","| Scope | Forms | What changed |","|---|---:|---|",
           "| Public alternatives | 13 | Nine use the same public service-incident catalog, two handle public channel feeds, and two query published page archives. No personal accounts are checked. |",
           "| Offline alternatives | 13 | Five activity summaries, four vehicle inventory checks, two citation searches, one phone case search and one static privacy review. |",
           "| Credentialed integrations | 3 | Moz, SpyFu and SharedCount. Tested with simulated data only. Live provider behavior remains unverified. |",
           "| Unavailable at that review | 283 | See the specific reason per row. Of these, 123 also offer local case and file shortcuts. |",
           "",
           "None of the 29 new routes relies on an external search link. These are 17 distinct actions. Only three are connectors for the named commercial providers. Their credentials are missing. None of the 26 alternatives reproduces the full original service.",
           "",
           "The additional FCC complaint workflow improves three previously mapped telephone controls. It is outside the 312 and requires explicit confirmation. It sends the supplied US number to the FCC and returns aggregate reports. An absence of complaints cannot establish safety.",
           "",
           "## Earlier review","",
           "The original collection contains 746 HTML forms. The previous directory had no action for 438 of them. Each row in [the review](remaining-review.csv) includes the source line, handler, original inputs, current action and limitations. [Full coverage](coverage.csv) also includes the previously mapped forms.",
           "",
           "Counts are controls, not unique integrations. A browser link prepares a destination and requires the operator to review the external result. Some sites may reject it, request a login or have changed. A public or offline alternative uses a different source. An unavailable control can carry a separate local file shortcut without being counted as implemented.",
           "",
           "| Current status | Previously unavailable | Entire collection |",
           "|---|---:|---:|"]
    changes=Counter(x["status"] for x in old)
    for status in sorted(counts):lines.append(f"| {status} | {changes[status]} | {counts[status]} |")
    lines.extend(["| Total | 438 | 746 |","","## Review by original page","",
                  "| Page | Previously unavailable | Added routes | Still unavailable | Local shortcut on unavailable form |",
                  "|---|---:|---:|---:|---:|"])
    for page in sorted({x["page"] for x in old}):
        subset=[x for x in old if x["page"]==page]
        active=sum(bool(x["mode"]) for x in subset)
        shortcut=sum(bool(x["fallback"]) for x in subset)
        lines.append(f"| {page} | {len(subset)} | {active} | {len(subset)-active} | {shortcut} |")
    lines.extend(["","## Outstanding actions","","| Remaining | Reason |","|---:|---|"])
    for why,n in Counter(x["description"] for x in old if not x["mode"]).most_common():
        lines.append(f"| {n} | {why} |")
    lines.extend(["","## Reading the audit","",
                  "The static parser reads checked HTML, without running archived JavaScript or importing original keys. Handler and input names describe the source. The opens column counts literal window-opening statements identified in the first function block. It does not prove the service is online. External links were tested for input and URL construction, without submitting identifiers or checking the destinations for successful results.",
                  "",
                  "Open Tool directory → Unavailable now to see current reasons. For the previous groups, use Original forms → Historical snapshots. Related checks and in-app alternatives have their own filters. Filter by status and inspect Original control to see the old inputs. In the CSV, previous, baseline, review, last_review and status record the successive 438, 312, 283, 281 and current inventories. Live names the original provider integration from this review. Alternative indicates a different public result. The fallback field describes the separate local file shortcut."])
    (private/"Review.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    print(counts,changes)
    print("Local shortcuts",sum(bool(x["fallback"]) for x in old))


if __name__=="__main__":generate()
