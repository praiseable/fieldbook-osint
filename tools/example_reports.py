"""Rebuild the synthetic examples without opening a case database or accessing providers."""
from fieldbook import ROOT
import json

from fieldbook.pipeline import graph
from fieldbook.cases.reports import pdf_report
from fieldbook.monitoring.briefing import briefing
from fieldbook.monitoring.pulse import annotate


def main():
    out = ROOT / "output" / "examples"
    out.mkdir(parents=True, exist_ok=True)
    titles = [
        'New river survey begins in Canada',
        'Flood risk delays river survey',
        'River survey volunteers celebrate success',
    ]
    rows, items = [], []
    for i, title in enumerate(titles, 1):
        when = f"2026-12-{14+i:02}T12:00:00Z"
        url = f"https://example.org/research/{i}"
        rows.append(annotate(dict(title=title, url=url, platform="Training", feed="import",
                                  published=when, collected=when, publisher="Example Gazette", saved=i)))
        items.append(dict(id=i, cid=1, source=url, created=when, note="Synthetic training record.",
                          data=dict(kind="Sample citation", title=title, query="river survey",
                                    domains=["example.org"], URLs=[url])))
    case = {"case":"Training case | Synthetic records","exported":"2026-12-18T00:00:00Z",
            "items":items,"graph":graph(items)}
    (out/"case.json").write_text(json.dumps(case,indent=2)+"\n",encoding="utf8")
    (out/"case.pdf").write_bytes(pdf_report(case))
    (out/"monitor.pdf").write_bytes(briefing("Synthetic coverage",rows,"Training","",[]))


if __name__ == "__main__":
    main()


