"""Check each 281-baseline form against tools.zip as data. No browser automation or original code execution."""
from fieldbook import ROOT
from collections import Counter
import csv
import hashlib
from pathlib import Path
import re
import sys
import zipfile

from fieldbook.library import archive_forms
from fieldbook.library.collection import PRIVATE, index
from tools.form_report import cell
from fieldbook.library import original_audit

DEFAULT = ROOT / "phase1/private/tools.zip"


def audit(path):
    forms = [x for x in index()["forms"] if x["last_review"] == "Unavailable"]
    if len(forms) != 281 or {(x["page"], x["number"]) for x in forms} != set(original_audit.TASK):
        raise ValueError("Recheck the baseline before reporting.")
    checked = []
    with zipfile.ZipFile(path) as archive:
        for page in sorted({x["page"] for x in forms}):
            matches = [p for p in archive.namelist() if Path(p).name == page + ".html"]
            if len(matches) != 1:
                raise ValueError(page + " must occur once.")
            raw = archive.read(matches[0])
            if raw != next(PRIVATE.rglob(page + ".html")).read_bytes():
                raise ValueError("ZIP mismatch for " + page)
            parser = archive_forms.FormList()
            parser.feed(raw.decode("utf-8"))
            parser.finish()
            scripts = {m[1]: m[2] for script in parser.scripts
                       for m in re.finditer(r"function\s+([\w$]+)\s*\([^)]*\)\s*\{([^}]+)", script)}
            for record in (r for r in forms if r["page"] == page):
                original = parser.forms[record["number"] - 1]
                if any(original[key] != record[key] for key in ("line", "label", "handler", "controls", "original", "inputs", "opens")):
                    raise ValueError(f'{page} #{record["number"]} differs from source')
                if not scripts.get(original["handler"]):
                    raise ValueError("Missing archived handler.")
                checked.append(dict(record, zip_file=matches[0], page_sha256=hashlib.sha256(raw).hexdigest(),
                                    inspection="Matched source and handler"))
    columns = "page number line label handler controls original_task outcome needed_key original_note original_action status original inspection zip_file page_sha256".split()
    output = PRIVATE.parent / "original-281.csv"
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for row in checked:
            writer.writerow([cell(row[key]) for key in columns])
    prior = [f for f in checked if f["excluded_before"]]
    if len(prior) != 266 or sum(f["original"]=="Browser links" for f in prior) != 261:
        raise ValueError("Could not verify the 266-form snapshot")
    with (PRIVATE.parent/"review-266.csv").open("w", encoding="utf-8-sig", newline="") as dest:
        writer=csv.writer(dest)
        headings="page number line label controls handler original original_task outcome evidence original_note status original_action zip_file page_sha256".split()
        writer.writerow(headings)
        # Test claims correspond to the samples verified in the isolated browser.
        evidence={
            ("Username", 19): "Edge rendered the NASA Facebook Page. Operator-confirmed citation exported.",
            ("Username", 20): "Edge rendered the NASA Instagram grid. Operator-confirmed citation exported.",
            ("Email", 19): "Proton security team public key matched the first-seen fingerprint. Download and report checked.",
            ("Communities", 19): "Hacker News returned the published pg byline, creation date and karma. Verified in Edge and reports.",
            ("Communities", 71): "Mastodon returned directory-listed names for mastodon. Verified in Edge and reports.",
            ("Username", 18): "Public X timeline returned a rate-limit notice.",
            ("Username", 24): "The public NASA Snapchat card was verified on the provider's current canonical URL.",
            ("Username", 16): "Gravatar public card for wordpress confirmed in Edge and exported.",
            ("Communities", 48): "Pinterest public feed for nasa verified in Edge and exported.",
            ("Communities", 67): "Public GETTR official page title verified in Edge and exported.",
            ("Images", 22): "Public Flickr feed verified using the published NASA Commons NSID. Limited public fields.",
        }
        for f in prior:
            record=dict(f,evidence=evidence.get((f["page"], f["number"]), "Source and handler inspected. No live target request."))
            writer.writerow([cell(record[k]) for k in headings])
    print("266-form review",Counter(x["outcome"] for x in prior))
    print(len(checked), "verified source controls,", len({r['page'] for r in checked}), "pages")
    print(Counter(r["outcome"] for r in checked))


if __name__ == "__main__":
    audit(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)

