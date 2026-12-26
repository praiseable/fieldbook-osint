"""Per-control disposition for the 281-form baseline. No archived JavaScript runs."""
from fieldbook.providers import original_sources as orig

# These are the provider operations in the source, which sometimes differ from the
# button text. Keys are the form ordinals in the checked HTML, not function numbers.
TASKS = {
    "API": {
        "Caller name or subscriber record": [3, 4, 5, 6],
        "Personal record enrichment": [7, 8, 9, 10, 11],
        "Breach Directory record lookup": [12, 13, 14, 15, 16]},
    "Address": {"Residential record search": [4, *range(6, 19)]},
    "Breaches": {
        "Breach record or exposed credential search": [*range(2, 8), 9, 10, *range(15, 25), 34],
        "Password hash reversal": list(range(25, 30)),
        "External index discovery or access": [30, 31, 32, 33]},
    "Business": {"Individual political contributions": [13], "Personal payroll records": [14],
                 "Individual voter registration": [15], "Reverse contact search": [26, 27],
                 "Social Security death records": [28]},
    "Communities": {
        "Public TikTok creator card": [28],
        "Hacker News byline": [19], "Mastodon directory": [71],
        "Pinterest publisher page": [48], "GETTR publisher page": [67],
        "Social account or member discovery": [3, 29, 37, 44, 47, 60, 61, 63],
        "Account activity history": [6, 7, 8],
        "Public broadcast channel page": [73], "Public broadcast message preview": [74]},
    "Documents": {"Exposed storage search": [14, 16, 17, 20], "Leaked document search": [28]},
    "Domain": {
        "Infrastructure discovery or correlation": [3, 4, 6, 12, 13, 38, 39, 40, 41, 42, 43, 44, 45, 46, 48,
                                                    50, 51, 52, 53, 54, 56, 66, 67, 68, 69, 71, 72, 75],
        "Domain DNS report": [7, 10, 14],
        "Network probing": [5, 8], "Website path discovery": [47, 64],
        "Contact harvesting": [55, 79], "Spam.org blocklist and complaints": [73],
        "Site correlation by advertising identifier": [83, 84, 85],
        "Site correlation by analytics identifier": [86, 87, 88, 89]},
    "Email": {
        "Personal contact or account discovery": [2, 3, 4, 6, 15, 16, 17, 18, 23, 24, 25],
        "Public OpenPGP key for a known recipient": [19],
        "Breach or exposed record search": [7, 8, 9, 10, 11, 12, 14],
        "Domain ownership correlation": [20, 21, 22],
        "EmailRep sender reputation": [5], "CleanTalk sender blocklist": [13]},
    "IP": {
        "Network probing": [4, 6], "IP registration lookup": [9, 11],
        "Infrastructure discovery or correlation": [2, 7, 14, 20, 21, 22, 23, 24, 25, 26],
        "Subscriber or activity attribution": [16, 17], "Wireless location lookup": [18, 19],
        "Breach record lookup": [27]},
    "Images": {"Biometric identification": [6], "Flickr account resolution": [20, 21], "Flickr public stream by NSID": [22]},
    "Name": {"Personal record or social profile search": list(range(2, 29))},
    "Radio": {"Remote radio tuning": [6]},
    "Search": {"Exposed file index discovery": [5, 6], "Hidden service discovery": list(range(20, 36))},
    "Telephone": {
        "Personal number or subscriber lookup": [2, 4, 5, 7, *range(9, 23), 24, 25],
        "Breach record lookup": [8], "Phone to account or listing correlation": [26, 27, 28, 29, 30, 32]},
    "Username": {
        "Public TikTok creator card": [21],
        "Gravatar public page": [16], "Snapchat public page": [24],
        "Social account or member discovery": [*range(2, 14), 18, 22, 27, 28, 30],
        "Public Facebook Page": [19], "Public Instagram publication": [20],
        "Public Linktree page": [17], "Breach record lookup": [14, 15, 29],
        "Public Tumblr blog": [23], "Medium stories by published handle": [25], "YouTube channel page": [26]},
    "Videos": {"Restriction bypass": [1], "Third-party video downloader": [14]},
}
TASK = {(page, i): kind for page, groups in TASKS.items() for kind, ids in groups.items() for i in ids}
NOTES = {
    ("Username", 18): ("Provider access", "The official X timeline widget returned a rate-limit message for a public organization. No timeline was verified."),
    ("Domain", 73): ("Provider access", "Spam.org requires its API for automation. The web form returned HTTP 403. No approved API access details are configured."),
    ("Username", 17): ("Provider access", "Linktree restricts automated profile collection. No authorized feed for this operation was verified."),
    ("Videos", 14): ("Unsupported service", "The ZIP delegates downloads to a third-party website. No authorized provider download interface was verified."),
    ("Username", 27): ("Provider access", "The Reddit example returned a generic page without the requested content."),
    ("Communities", 44): ("Provider access", "The eBay public sample was refused with HTTP 403. No authenticated access was used."),
}


def review(page, number, label, previous_reason):
    pair = (page, number)
    key = orig.FORMS.get(pair, "")
    if pair in orig.EMBEDS:
        outcome, note = "Live", orig.EMBED_DESCRIPTION[key]
    elif pair in orig.VERIFIED:
        outcome, note = "Live", orig.CARDS[key][3]
    elif pair in orig.BLOCKED:
        outcome, note = "Connection failed", orig.CARDS[key][3] + " The original connection timed out. Retry to verify access."
    elif pair in orig.KEYED:
        outcome, note = "Key required", orig.CARDS[key][3] + " Live response unverified."
        if key == "EmailRep":
            note += " EmailRep currently accepts existing keys only."
        note += " Use tools/windows/Configure-Sender-Keys.cmd and confirm a check."
    elif pair in NOTES:
        outcome, note = NOTES[pair]
    else:
        outcome = "Excluded"
        note = previous_reason.split(". ")[0].rstrip(".") + "."
        if TASK[pair] == "IP registration lookup":
            note = "This control asks for IP registration records. Automated target registration lookups are excluded from this multi-source workflow."
        if TASK[pair] == "Domain DNS report":
            note = "The provider’s full domain report is not implemented. A mail-policy check cannot verify this operation."
        if TASK[pair] == "Website path discovery":
            note = "Automated discovery of paths on third-party sites is excluded."
        if TASK[pair] in {"Individual political contributions", "Individual voter registration", "Personal payroll records", "Social Security death records"}:
            note = "Individual record searches are excluded. No live search or credential test was performed."
        if TASK[pair] == "Breach record lookup":
            note = "Automated retrieval of leaked data is excluded. No provider credentials were used."
    return dict(original_action=key, original_task=TASK[pair], outcome=outcome,
                needed_key=orig.KEYS.get(key, ""), original_note=note)

