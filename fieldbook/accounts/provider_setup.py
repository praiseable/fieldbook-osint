"""Interactive setup for the Research Library. Never pass a credential as an argument."""
import argparse
from dataclasses import dataclass
import getpass
import os
import sys
import webbrowser
from urllib.error import HTTPError

from fieldbook.accounts import provider_keys as vault
from fieldbook.monitoring import social
from fieldbook.providers import zip_access as library


@dataclass(frozen=True)
class Provider:
    title: str
    access: str
    join: str
    keys: str
    advice: str


PROVIDERS = {
    "serpapi": Provider("SerpApi", "Free account",
        "https://serpapi.com/users/sign_up", "https://serpapi.com/manage-api-key",
        "Select Free ($0), verify your account, then copy the private API key. Skip paid upgrades."),
    "youtube": Provider("YouTube Data API v3", "Default quota",
        "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
        "https://console.cloud.google.com/apis/credentials",
        "Select or create a project. Enable YouTube Data API v3. Create an API key and restrict it to this API."),
    "courtlistener": Provider("CourtListener", "Standard account",
        "https://www.courtlistener.com/", "https://www.courtlistener.com/profile/api-token/",
        "Register and sign in. Check your RECAP search permission. Copy your profile API token."),
    "muckrock": Provider("MuckRock", "Account access",
        "https://accounts.muckrock.com/", "https://help.muckrock.com/API-19ef8892696381e88627c50e4ee90ed4",
        "Use a MuckRock Accounts API v2 bearer access token only. Never enter a password or refresh token."),
    "core": Provider("CORE", "Eligibility check",
        "https://core.ac.uk/services/api/register", "https://core.ac.uk/services/api",
        "Request research access. Wait for confirmation of a no-cost allocation and an issued API key."),
    "opencorporates": Provider("OpenCorporates", "Open data approval",
        "https://opencorporates.com/", "https://api.opencorporates.com/documentation/API-Reference",
        "Check the open-data terms first. Never publish case files to qualify. Use only an approved token."),
    "reddit": Provider("Reddit", "Prior approval",
        "https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy",
        "https://www.reddit.com/prefs/apps",
        "Use only an approved app for permitted public topics. No profiling or identity matching."),
    "research_tiktok": Provider("TikTok Research", "Research approval",
        "https://developers.tiktok.com/products/research-api/", "https://developers.tiktok.com/",
        "Apply with your eligible institution. Use the Research API client key and secret after approval."),
    "hashtag_instagram": Provider("Instagram Hashtag", "Meta permissions",
        "https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/hashtag-search",
        "https://developers.facebook.com/apps/",
        "Use the approved professional-account numeric Instagram ID and scoped hashtag access token."),
    "ebay": Provider("eBay Browse", "Production approval",
        "https://developer.ebay.com/api-docs/buy/static/buy-requirements.html",
        "https://developer.ebay.com/",
        "Requires approved production Browse access. Use a short-lived application access token."),
    "google": Provider("Google Custom Search", "Existing customers",
        "https://developers.google.com/custom-search/v1/overview", "https://programmablesearchengine.google.com/",
        "Existing eligible projects only. Enter the restricted API key and search engine ID (cx)."),
    "brave": Provider("Brave Search", "Billing required",
        "https://api-dashboard.search.brave.com/documentation/resources/help-feedback",
        "https://api-dashboard.search.brave.com/", "Monthly credits require billing setup. Deferred."),
    "blockchair": Provider("Blockchair", "Plan required",
        "https://blockchair.com/api", "https://blockchair.com/api", "Anonymous access was rate-limited. Deferred."),
    "x": Provider("X", "Pay per use",
        "https://docs.x.com/x-api/getting-started/pricing", "https://console.x.com/",
        "Pay-per-use access is outside this free setup."),
}
DEFERRED = {"brave", "blockchair", "x"}


def routes():
    groups = {g: [] for g in PROVIDERS}
    for pair, key in library.FORMS.items():
        group = library.SOCIAL.get(key) or vault.OWNER[library.NEEDS[key].split(", ")[0]]
        groups[group].append((pair, key))
    return groups


ROUTES = routes()


def credentials(group):
    return vault.read_group(group) if group in vault.GROUPS else social.credentials(group)


def save(group, values):
    if group in DEFERRED:
        raise ValueError("Deferred provider")
    if group in vault.GROUPS:
        vault.store(group, values)
    else:
        if "IG_HASHTAG_USER_ID" in values and not values["IG_HASHTAG_USER_ID"].isdigit():
            raise ValueError("Numeric ID required")
        social.configure(group, social.Connection(values=values))


def remove(group):
    if group in vault.GROUPS:
        vault.location(group).unlink(missing_ok=True)
    else:
        social.configure(group, social.Connection(remove=True))


def status(detail=False):
    enabled = library.ready()
    total = len(library.FORMS)
    count = sum(key in enabled for key in library.FORMS.values())
    print(f"\nFieldbook | Research Library   {count}/{total} forms have settings. Live access requires testing.")
    for i, (group, info) in enumerate(PROVIDERS.items(), 1):
        entries = ROUTES[group]
        present = sum(k in enabled for _, k in entries)
        state = "set" if present == len(entries) else "missing"
        print(f"{i:2}  {info.title:21} {len(entries):2} forms   {state:7} {info.access}")
        if detail:
            for (page, number), key in entries:
                print(f"    {page} {number} | {library.CARDS[key][0]} | {library.requirements(key)}")
    return count


def check_free_serpapi(secret):
    from fieldbook.providers.sources import fetch
    data = fetch("https://serpapi.com/account.json", {"api_key": secret}, timeout=15)
    price = data.get("plan_monthly_price")
    remaining = data.get("plan_searches_left")
    # Never print the account response. It includes the private key and user details.
    return (type(price) in (int, float) and price == 0 and type(remaining) is int and remaining > 0
            and "free" in (str(data.get("plan_id", ""))+" "+str(data.get("plan_name", ""))).lower())



def sample(group, confirm):
    """Exercise exactly one registered form through the same worker as /api/discover."""
    if group in DEFERRED:
        return "Deferred. No request sent."
    (page, number), key = ROUTES[group][0]
    cfg = credentials(group)
    if not cfg or not all(cfg.values()):
        return "Missing credentials. No request sent."
    topic = library.CARDS[key][2]
    if not topic:
        return "No sample available. No request sent."
    message = f"Use approved free quota for {page} {number} with '{topic}'?"
    if group == "serpapi":
        message = "Check free plan and quota first. " + message
    if not confirm(message):
        return "Skipped. No request sent."
    from fieldbook.providers.sources import search_one
    try:
        if group == "serpapi" and not check_free_serpapi(cfg["SERPAPI_KEY"]):
            return "Free plan and available quota could not be confirmed. Search skipped."
        data = search_one(key, topic)
        failure = data.get("error", "")
        if failure:
            for code, reason in ((401, "check the token or its expiry"), (403, "check permissions or plan"),
                                 (429, "quota or rate limit reached")):
                if f"HTTP {code}" in failure:
                    return f"HTTP {code}. {reason}. No live result verified."
            return "No result verified. Check account access, quota or connectivity and retry later."
        rows = [r for r in data["rows"] if r.get("retrieved") and r.get("title")
                and r.get("url", "").startswith("https://")]
        if not rows:
            return "No usable rows returned. Live data remains unverified."
        # Avoid echoing credentials, returned content, or potentially sensitive query URLs.
        return f"Live result verified for {page} {number} only. {len(rows)} cited rows at {rows[0]['retrieved']}."
    except HTTPError as exc:
        return f"HTTP {exc.code}. Provider rejected the request. No live result verified."
    except Exception:
        return "Could not verify live results. Check access and connectivity."


def confirm(message):
    return input(message+" [y/N] ").strip().lower() == "y"


def collect(group):
    fields = credentials(group)
    required = [k for k in fields if not os.getenv(k, "").strip()]
    if not required:
        print("Environment settings have priority. Change them outside this wizard.")
        return
    if any(fields[k] for k in required) and not confirm("Replace the existing locally saved values?"):
        return
    print("Paste only the requested API value. Input is hidden. Enter on a blank line cancels this group.")
    values = {}
    for field in required:
        value = getpass.getpass(field+" (hidden) > ").strip()
        if not value:
            print("Cancelled. No changes saved.")
            return
        values[field] = value
    save(group, values)
    print("Saved with Windows account protection. Refresh the Research Library to reload settings.")
    print(sample(group, confirm))


def manage(group):
    p = PROVIDERS[group]
    while True:
        print(f"\n{p.title} | {p.access} | {len(ROUTES[group])} forms")
        print(p.advice)
        print("1. Register or check eligibility  "+p.join)
        print("2. Find the credential or instructions  "+p.keys)
        if group in DEFERRED:
            print("This free setup does not enable or test this provider.")
            return
        print("3. Enter credentials securely  4. Test one public sample  5. Forget saved values")
        cmd = input("Choose 1-5, or Enter for the provider list > ").strip()
        if not cmd:
            return
        try:
            if cmd in ("1","2"):
                webbrowser.open(p.join if cmd=="1" else p.keys)
            elif cmd == "3":
                collect(group)
            elif cmd == "4":
                print(sample(group, confirm))
            elif cmd == "5" and confirm("Remove this provider's locally saved credentials?"):
                remove(group)
                print("Removed. Environment settings are unchanged.")
        except (EOFError, KeyboardInterrupt):
            raise
        except Exception:
            print("Action failed. Check the fields, permissions and Windows account. No secret displayed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--status", action="store_true", help="Print counts only, with no network access")
    modes.add_argument("--audit", action="store_true", help="List each form and setting name offline")
    modes.add_argument("--test", action="store_true", help="Test configured providers after individual consent")
    modes.add_argument("--start", choices=list(PROVIDERS), help="Open a provider in the interactive menu")
    args = parser.parse_args()
    if args.status or args.audit:
        status(args.audit)
        return
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit("Run tools/windows/Configure-Free-APIs.cmd in an interactive Windows console.")
    print("Fieldbook | Free API setup. Never paste passwords or send keys in chat.")
    print("Use only approved free access. Skip payment, upgrade and billing prompts.")
    if args.test:
        for group, info in PROVIDERS.items():
            print(info.title, "-", sample(group, confirm))
        return
    if args.start:
        manage(args.start)
    while True:
        status()
        cmd = input("\nProvider number (1 for SerpApi), or Enter to quit > ").strip()
        if not cmd:
            return
        if cmd in map(str, range(1, len(PROVIDERS)+1)):
            manage(list(PROVIDERS)[int(cmd)-1])


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nSetup closed.")

