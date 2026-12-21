"""Render a local, source-linked PDF from the exact inbox selection."""
from collections import Counter
from datetime import date, timedelta
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from fieldbook.cases.reports import FONT
from fieldbook.monitoring import pulse
from fieldbook.monitoring import social

def source_name(key):
    if key in social.KEYS:
        return social.source_name(key)
    return pulse.FEEDS.get(key,("Saved title" if key=="desk" else "Import",))[0]

INK, TEAL, MUTED, LIGHT, RED = "#172450", "#007e71", "#50637c", "#e9eff6", "#c85250"

def briefing(name,rows,filters,checked,checks):
    out = BytesIO()
    pdf = Canvas(out,pagesize=A4,pageCompression=1)
    pdf.setTitle(pulse.clean(name)+" | Fieldbook briefing")
    w,h = A4
    def rect(x,y,width,height,color):
        pdf.setFillColor(HexColor(color))
        pdf.rect(x,h-y-height,width,height,stroke=0,fill=1)
    def label(x,y,s,size=10,color=INK,font=FONT,limit=510):
        s = pulse.clean(str(s))
        if stringWidth(s,font,size)>limit:
            while s and stringWidth(s+"...",font,size)>limit:
                s = s[:-1]
            s += "..."
        pdf.setFillColor(HexColor(color))
        pdf.setFont(font,size)
        pdf.drawString(x,h-y,s)
    def start(title):
        rect(0,0,w,5,TEAL)
        label(42,40,"F I E L D B O O K     /     "+title.upper(),9,TEAL,"Helvetica-Bold")
        label(430,40,generated,9,MUTED)
        label(42,78,name,24,INK,"Times-Bold")
        rect(42,801,511,1,LIGHT)
        label(42,820,"PUBLIC SOURCE REVIEW     /     UTC",8,MUTED)
        label(514,820,"P.  "+str(pdf.getPageNumber()),9,INK)
    def ranks(x,y,title,values,color=TEAL):
        label(x,y,title,15,INK,"Times-Bold")
        top = max(values.values(),default=1)
        if not values:
            label(x,y+25,"No explicit matches",10,MUTED)
        for j,(key,n) in enumerate(values.most_common(5)):
            offset = y+22+20*j
            label(x,offset,key,9,INK,FONT,120)
            rect(x+125,offset-6,80,5,LIGHT)
            rect(x+125,offset-6,80*n/top,5,color)
            label(x+211,offset,n,9,INK)
    generated = pulse.now()[:16].replace("T"," ")+" UTC"
    start("Case briefing")
    label(42,101,"View  /  "+(filters or "All collected entries"),9,MUTED)
    rect(42,119,511,72,INK)
    for j,(v,k) in enumerate(((len(rows),"ENTRIES"),(len(pulse.counts(rows,"publisher")),"PUBLISHERS"),
                              (len(pulse.counts(rows,"platform")),"PLATFORMS"),(sum(bool(r["saved"]) for r in rows),"SAVED"))):
        label(57+126*j,155,v,23,"#ffffff","Helvetica-Bold")
        label(57+126*j,175,k,8,"#afe8db","Helvetica-Bold")
    label(42,222,"Publication activity",16,INK,"Times-Bold")
    days = Counter((r["published"] or r["collected"])[:10] for r in rows)
    end = date.fromisoformat(max(days))
    dates = [(end-timedelta(days=i)).isoformat() for i in reversed(range(7))]
    peak = max(days[d] for d in dates)
    label(324,222,"Seven days ending "+dates[-1]+"  /  UTC",9,MUTED)
    rect(42,318,511,1,LIGHT)
    for j,d in enumerate(dates):
        x = 54+j*74
        height = 65*days[d]/peak
        rect(x,318-height,42,height,TEAL if days[d]==peak else "#819cc3")
        label(x,310-height,days[d],9,INK)
        label(x,335,d[5:],9,MUTED)
    ranks(42,372,"Platforms",pulse.counts(rows,"platform"))
    ranks(311,372,"Publishers",pulse.counts(rows,"publisher"),INK)
    ranks(42,506,"Themes",pulse.counts(rows,"themes"),INK)
    ranks(311,506,"Country mentions",pulse.counts(rows,"countries"))
    label(42,643,"Headline sentiment",15,INK,"Times-Bold")
    x = 42
    for j,(key,color) in enumerate((("Positive",TEAL),("Neutral","#8594ab"),("Negative",RED))):
        n = pulse.counts(rows,"tone")[key]
        width = n/len(rows)*511
        rect(x,656,width,8,color)
        x += width
        label(42+j*165,683,f"{key}   {n}  ({n/len(rows):.1%})",10,INK)
    label(42,713,"Recurring terms",15,INK,"Times-Bold")
    label(42,732,"   /   ".join(f"{k} ({n})" for k,n in pulse.counts(rows,"words").most_common(10)),10,TEAL)
    label(42,762,"English keyword counts describe titles only. Neutral includes no signal. Themes and countries can overlap.",9,MUTED)
    label(42,778,"Dates use collection time when publication is missing. Counts measure entries, not audience or reach.",9,MUTED)
    pdf.showPage()
    start("Sources and method")
    label(42,115,"Last feed check   /   "+(checked or "No check recorded"),11)
    label(42,140,"SOURCE",9,MUTED)
    label(266,140,"RETRIEVED",9,MUTED)
    label(356,140,"MATCHED",9,MUTED)
    label(440,140,"STATUS",9,MUTED)
    for j,c in enumerate(checks):
        y = 161+j*min(24,279/max(1,len(checks)-1))
        rect(42,y+7,511,1,LIGHT)
        label(42,y,source_name(c["key"]),10)
        label(266,y,c["count"])
        label(356,y,c["matched"])
        label(440,y,c["error"] or ("Cached" if c.get("cached") else "Fetched"),9,RED if c["error"] else TEAL,FONT,110)
    label(42,465,"Emotional cues",16,INK,"Times-Bold")
    label(180,465,"Example keywords",9,MUTED)
    for j,(k,words) in enumerate(pulse.CUES.items()):
        label(42,495+25*j,k,10,INK)
        label(125,495+25*j,sum(k in r["emotions"] for r in rows),10,TEAL)
        label(180,495+25*j,", ".join(sorted(words)[:9]),9,MUTED,FONT,370)
    for i,s in enumerate([
        "The source table covers the latest collection, before dashboard filters. The inbox can include older runs",
        "and local imports or linked evidence. Indexed titles can lag. Hacker News dates refer to shares.",
        "Positive cues are Joy and Hope. Negative cues are Fear, Anger and Sadness. An equal score is neutral.",
        "Cue counts show how many entries contain at least one matching word. Check irony and context manually.",
        "Country names describe headline text only. They do not establish where a post or event originated.",
        "Separate publishers or feeds may cover the same story. Imported titles and dates are user-supplied.",
    ]):
        label(42,648+i*20,s,9,MUTED)
    pdf.showPage()
    y = 800
    for j,row in enumerate(rows,1):
        title = row["title"]
        lines = []
        while title:
            k = min(120,len(title))
            while k>1 and stringWidth(title[:k],FONT,11)>470:
                k-=1
            if k<len(title) and title.rfind(" ",0,k)>k//2:
                k = title.rfind(" ",0,k)
            lines.append(title[:k])
            title = title[k:].lstrip()
        if y+55+15*len(lines)>790:
            if j>1:
                pdf.showPage()
            start("Source register")
            y = 110
        label(42,y,str(j).zfill(2),9,TEAL,"Helvetica-Bold")
        label(81,y,row["publisher"]+"   /   "+row["platform"]+"   /   "+source_name(row["feed"]),9,MUTED,FONT,470)
        y += 18
        for line in lines:
            label(81,y,line,11,TEAL if row["url"] else INK)
            if row["url"]:
                pdf.linkURL(row["url"],(81,h-y-3,552,h-y+11),relative=0,thickness=0)
            y += 15
        label(81,y+2,(("HN share " if row["feed"]=="index_reddit" else "Indexed date " if row["feed"].startswith("index_") else "Published ") if row["published"] else "Collected ")+(row["published"] or row["collected"])[:16].replace("T"," ")+
              " UTC   /   "+row["tone"]+("   /   Evidence #"+str(row["saved"]) if row["saved"] else ""),9,MUTED)
        rect(42,y+14,511,1,LIGHT)
        y += 35
    pdf.save()
    return out.getvalue()

