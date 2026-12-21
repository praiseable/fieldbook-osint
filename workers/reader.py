"""Subprocess entry point. Read a bounded byte stream and emit JSON."""
import io
import json
from pathlib import Path
import re
import sys
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fieldbook.cases.saved_page import SavedPage
from fieldbook.cases.extraction import extract


def office(buf):
    """Read selected XML parts only. Never extract files or follow relationships."""
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET
    with ZipFile(buf) as z:
        names=z.namelist()
        if len(names)>3000:
            return "Binary", {}, "", "limit"
        if "word/document.xml" in names:
            kind, parts="DOCX", ["word/document.xml"]
        elif "xl/workbook.xml" in names:
            kind="XLSX"
            parts=[n for n in names if n=="xl/sharedStrings.xml" or re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml",n)]
        elif "ppt/presentation.xml" in names:
            kind="PPTX"
            parts=[n for n in names if re.fullmatch(r"ppt/slides/slide[0-9]+\.xml",n)]
        else:
            return "Binary", {}, "", "unsupported"
        if "docProps/core.xml" in names:
            parts.insert(0,"docProps/core.xml")
        meta, text, used={}, [], 0
        reason="limit" if len(parts)>18 else None
        for name in parts[:18]:
            size=z.getinfo(name).file_size
            if size>2000000 or used+size>6000000:
                reason="limit"
                continue
            used+=size
            xml=z.read(name).decode("utf-8-sig")
            if "<!DOCTYPE" in xml.upper() or "<!ENTITY" in xml.upper():
                raise ValueError()
            root=ET.fromstring(xml)
            for el in root.iter():
                tag=el.tag.split("}")[-1]
                if not el.text: continue
                if name=="docProps/core.xml" and tag in {"title","subject","creator","lastModifiedBy","created","modified","description","keywords","revision"}:
                    meta[tag]=el.text[:600]
                elif tag=="t" and len(text)<10000:
                    text.append(el.text)
        if len(text)>=10000:reason="limit"
        return kind,meta," ".join(text),reason


def inspect(raw):
    meta, refs, text, reason = {}, [], "", None
    buf = io.BytesIO(raw)
    if raw.startswith(b"PK\x03\x04"):
        kind,meta,text,reason=office(buf)
    elif raw.startswith(b"%PDF"):
        from pypdf import PdfReader
        doc = PdfReader(buf)
        if doc.is_encrypted:
            raise ValueError("Encrypted")
        kind = "PDF"
        for k in ("/Author","/Title","/Subject","/Creator","/Producer","/CreationDate","/ModDate"):
            if (doc.metadata or {}).get(k):
                meta[k[1:]] = str(doc.metadata[k])[:600]
        if len(doc.pages) > 8:
            reason = "limit"
        for page in doc.pages[:8]:
            part = page.extract_text() or ""
            if len(part) > 10000:
                reason = "limit"
            text += part[:10000] + "\n"
    elif raw.startswith((b"\xff\xd8", b"\x89PNG", b"GIF8")) or raw[8:12] == b"WEBP":
        from PIL import Image, ExifTags
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(buf, formats=["JPEG","PNG","GIF","WEBP"]) as im:
            kind = im.format
            meta.update(width=str(im.width), height=str(im.height))
            for tag, value in im.getexif().items():
                if tag in (271,272,305,306,315,33432):
                    meta[ExifTags.TAGS[tag]] = str(value)[:600]
    elif b"\0" not in raw[:4096]:
        import codecs
        if len(raw)>1500000:
            reason="limit"
        text = codecs.getincrementaldecoder("utf-8-sig")().decode(raw[:1500000], final=not reason)
        kind = "Text"
        if re.search(r"<(?:!doctype html|html[ >])", text[:1024], re.I):
            kind = "HTML"
            parser = SavedPage()
            parser.feed(text)
            parser.close()
            text = " ".join(parser.parts)
            report = parser.report(lambda _: {"URLs": []})
            refs = report["URLs"]
            meta = {k:v[:600] for k,v in report["metadata"].items() if v}
            meta["title"] = report["title"]
            if len(parser.links)>50:
                reason="limit"
    else:
        kind,reason = "Binary","unsupported"
    if len(text)>80000:
        reason="limit"
    urls = re.findall(r'https?://[^\s<>"\x27]{1,600}',text[:80000],re.I)
    refs = list(dict.fromkeys(u[:600] for u in refs+urls))
    extracted=extract(text[:80000])
    extracted.pop("URLs")
    extracted.pop("excerpt")
    return dict(kind=kind,metadata=meta,excerpt=text[:3500],references=refs[:50],extracted=extracted,
                reason="limit" if len(refs)>50 else reason)


if __name__ == "__main__":
    print(json.dumps(inspect(sys.stdin.buffer.read(10485760))))

