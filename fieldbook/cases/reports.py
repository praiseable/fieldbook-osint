"""Printable case reports with plain-text evidence and source IDs."""
import io
import json
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer

FONT="Helvetica"
if Path("C:/Windows/Fonts/arial.ttf").exists():
    pdfmetrics.registerFont(TTFont("Desk","C:/Windows/Fonts/arial.ttf"))
    FONT="Desk"


def pdf_report(report):
    out=io.BytesIO()
    doc=SimpleDocTemplate(out,pagesize=A4,topMargin=57,bottomMargin=54,leftMargin=46,rightMargin=46,
                          title="Fieldbook case report")
    story=[]
    def line(value,size=10,color="#193840"):
        clean="".join(c for c in str(value) if c.isprintable() or c=="\n")
        for start in range(0,len(clean),1800):
            story.append(Paragraph(escape(clean[start:start+1800]).replace("\n","<br/>"),
                ParagraphStyle("text",fontName=FONT,fontSize=size,leading=size*1.38,
                               textColor=color,spaceAfter=5,splitLongWords=True)))
    def footer(c,d):
        c.setFont(FONT,9)
        c.drawString(46,28,"FIELDBOOK     /     LOCAL CASE REPORT")
        c.drawRightString(545,28,str(d.page))
    line(report["case"],22)
    line("Exported "+report["exported"])
    graph=report["graph"]
    line(f'{len(report["items"])} records   /   {len(graph["nodes"])} nodes   /   {len(graph["edges"])} links',12)
    line("Co-mentions indicate shared context only. Phone metadata cannot establish ownership, activity or physical location.")
    labels={n["id"]:n["label"] for n in graph["nodes"]}
    line("Relationships",15,"#106557")
    for e in graph["edges"]:
        if e["predicate"]!="recorded":
            line(f'{labels[e["subject"]]}  /  {e["predicate"]}  /  {labels[e["target"]]}   {e["records"]}')
    for n in graph["nodes"]:
        if len(n["records"])>1:
            line(f'Shared {n["kind"]}  {n["label"]}   {n["records"]}')
    for item in report["items"]:
        story.append(Spacer(1,12))
        data=item["data"]
        line(f'#{item["id"]}   {data["kind"]}',15,"#106557")
        line(item["source"],12)
        line(item["created"])
        if item["note"]:
            line("Assessment  /  "+item["note"])
        for k,v in data.items():
            if k=="kind": continue
            if k=="analysis" and isinstance(v,dict) and "entities" in v:
                line(f'Job {v.get("job_id")}   {v.get("status")}')
                for obs in v.get("observations",[]):
                    line(f'{labels.get(obs["entity_id"],"")}  /  {obs["attribute"]}  /  {obs["value"]}   ({obs["module"]} {obs["module_version"]}, {obs["observed_at"]})')
                for run in v.get("runs",[]):
                    line("  ".join(str(t) for t in run.values() if t))
            else:
                line(k+"   "+(v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return out.getvalue()
