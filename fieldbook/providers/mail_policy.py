"""Summarize mail policy declarations for a domain the operator manages."""
import re
from urllib.parse import urlencode

from fieldbook.cases.review_reports import domain

URL = "https://dns.google/resolve"
CARD = ("Google Public DNS", "Domain you manage", "example.org",
        "Check SPF and DMARC declarations for your mail domain. Only the mail policy summaries are retained.")
ATTACH = {("Domain", i): "MailPolicy" for i in (7, 10, 14)}


def declaration(host, kind):
    from fieldbook.providers.sources import fetch
    name = ("_dmarc." if kind == "DMARC" else "") + host
    data = fetch(URL, {"name": name, "type": "TXT"}, timeout=10)
    question = data["Question"][0]
    if (question["type"] != 16 or question["name"].rstrip(".").lower() != name
            or data["Status"] not in (0, 3) or data.get("TC")):
        raise ValueError("mail_response")
    if data["Status"] == 3:
        return "No record at this name"
    records = []
    for answer in data.get("Answer", []):
        if answer["type"] != 16 or answer["name"].rstrip(".").lower() != name:
            continue
        text = re.sub(r'"\s+"', '', answer["data"].strip().strip('"'))
        if kind == "SPF" and re.match(r"^v=spf1(?:\s|$)", text, re.I):
            records.append(text)
        if kind == "DMARC" and re.match(r"^v=DMARC1\s*(?:;|$)", text, re.I):
            records.append(text)
    if not records:
        return "No direct declaration"
    if len(records) != 1:
        return "Multiple declarations, review required"
    if kind == "SPF":
        term = re.search(r"(?:^|\s)([?+~-]?all)(?=\s|$)", records[0], re.I)
        return "Contains " + term[1].lower() if term else "Present without an all term"
    policy = re.findall(r";\s*p\s*=\s*(none|quarantine|reject)\s*(?=;|$)", records[0], re.I)
    return "p=" + policy[0].lower() if len(policy) == 1 else "Review the policy declaration"


def check(query):
    from fieldbook.providers.sources import row
    try:
        host = domain(query)
    except ValueError:
        raise ValueError("warning_domain") from None
    if len(host) > 246 or host.rsplit(".", 1)[1] in {"internal", "arpa", "local", "lan", "localhost", "test", "invalid", "onion"}:
        raise ValueError("warning_domain")
    details = {}
    for kind in ("SPF", "DMARC"):
        try:
            details[kind] = declaration(host, kind)
        except (KeyError, TypeError, IndexError, ValueError, OSError):
            details[kind] = "Unavailable"
    if all(v == "Unavailable" for v in details.values()):
        raise ValueError("mail_response")
    yield dict(row("Mail policy · " + host, URL + "?" + urlencode({"name": "_dmarc." + host, "type": "TXT"}),
                   *[k + " · " + v for k, v in details.items()]),
               metadata=details, domains=[host],
               provider_note="Direct declarations only. This does not validate delivery, signatures or inherited policy.")

