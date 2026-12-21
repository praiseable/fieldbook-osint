import base64
import io
import json
import subprocess
import unittest
from unittest.mock import patch
from PIL import Image
from pypdf import PdfWriter
from jsonschema import ValidationError

from .core import ROOT, analyze, REGISTRY, Plugin, RESULT
from .documents import inspect_file
from .evidence import combine


def sample():
    return json.loads((ROOT/"workers/contracts/request.json").read_text())


def request(kind, value, region=None):
    req=sample()
    req.update(seeds=[dict(kind=kind,value=value,region=region)], modules=["normalize"])
    return req


def file_request(raw):
    return dict(version="1.0",request_id="f1",source_id="doc",case_id="case_1",
                content_base64=base64.b64encode(raw).decode())


class EntityTests(unittest.TestCase):
    def test_fixture(self):
        out=analyze(sample())
        RESULT.validate(out)
        self.assertEqual(len(out["entities"]),4)
        self.assertEqual(out["edges"][0]["target"],out["entities"][3]["id"])

    def test_phone(self):
        req=request("phone","0300 1234567","PK")
        req["modules"].append("phone_metadata")
        out=analyze(req)
        self.assertEqual(out["entities"][0]["canonical"],"+923001234567")
        attrs={o["attribute"]:o["value"] for o in out["observations"]}
        self.assertEqual(attrs["numbering_region"],"PK")
        self.assertIn("line_type",attrs)
        self.assertEqual(analyze(request("phone","+12025550123","PK"))["entities"][0]["canonical"],"+12025550123")

    def test_contract_boundary(self):
        with self.assertRaises(ValidationError):
            analyze(request("phone","03001234567"))
        with self.assertRaises(ValidationError):
            analyze(dict(sample(),modules=["other"]))

    def test_bad_values(self):
        for kind,val in [("domain","https://example.org"),("domain","127.0.0.1"),
                         ("email","x..y@example.org"),("ip","fe80::1%eth0"),
                         ("ip","192.168.01.1"),("phone","+12025550123x12")]:
            with self.subTest(val=val):
                self.assertEqual(analyze(request(kind,val))["status"],"failed")

    def test_canonical(self):
        for kind,val,expected in [("ip","2001:0db8::01","2001:db8::1"),
                                  ("domain","BÜCHER.example.","xn--bcher-kva.example"),
                                  ("email","Editor@EXAMPLE.ORG","Editor@example.org")]:
            self.assertEqual(analyze(request(kind,val))["entities"][0]["canonical"],expected)

    def test_mixed(self):
        req=sample()
        req["seeds"][2]["value"]="invalid"
        out=analyze(req)
        self.assertEqual(out["status"],"partial")
        self.assertEqual(out["runs"][1]["status"],"completed")

    def test_isolation(self):
        def broken(ctx):
            ctx.entity("domain","orphan.example")
            raise RuntimeError()
        with patch.dict(REGISTRY,{"normalize":Plugin(broken)}):
            out=analyze(sample())
        self.assertEqual(out["status"],"partial")
        self.assertEqual(len(out["entities"]),4)
        self.assertEqual(len(out["edges"]),1)

    def test_cap(self):
        req=sample()
        req.update(modules=["evidence_match"],seeds=[dict(kind="ip",value=f"192.0.2.{i}",region=None) for i in range(25)])
        out=analyze(req)
        self.assertEqual(len(out["edges"]),200)
        self.assertEqual(out["runs"][0]["reason"],"limit")

    def test_dedup(self):
        one=analyze(sample())
        two=analyze(dict(sample(),source_id="doc_2"))
        out=combine("case_1",[one,one,two])
        self.assertEqual(len(out["entities"]),4)
        self.assertEqual(len(out["edges"]),2)
        self.assertEqual(len(out["observations"]),2*len(one["observations"]))
        with self.assertRaises(ValueError):
            combine("case_2",[one])


class FileTests(unittest.TestCase):
    def test_html(self):
        out=inspect_file(file_request(b'<html><title>Hello</title><script>hidden</script><a href="https://example.org">Read</a></html>'))
        self.assertEqual(out["excerpt"],"Read")
        self.assertEqual(out["references"],["https://example.org"])
        self.assertEqual(out["metadata"]["title"],"Hello")

    def test_pdf(self):
        doc=PdfWriter()
        doc.add_blank_page(100,100)
        doc.add_metadata({"/Title":"Test"})
        buf=io.BytesIO()
        doc.write(buf)
        self.assertEqual(inspect_file(file_request(buf.getvalue()))["metadata"]["Title"],"Test")

    def test_image(self):
        buf=io.BytesIO()
        exif=Image.Exif()
        exif[271]="Example"
        Image.new("RGB",(8,6)).save(buf,"JPEG",exif=exif)
        meta=inspect_file(file_request(buf.getvalue()))["metadata"]
        self.assertEqual(meta["Make"],"Example")
        self.assertEqual(meta["width"],"8")

    def test_timeout(self):
        with patch("workers.documents.subprocess.run",side_effect=subprocess.TimeoutExpired("reader",12)):
            out=inspect_file(file_request(b"abc"))
        self.assertEqual(out["reason"],"timeout")
        self.assertEqual(out["sha256"],"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_hash_only(self):
        out=inspect_file(file_request(b"%PDF bad"))
        self.assertEqual(out["status"],"partial")
        self.assertEqual(len(out["sha256"]),64)

    def test_file_duplicate(self):
        out=inspect_file(file_request(b"abc"))
        other=dict(out,source_id="doc_2")
        group=combine("case_1",[out,out,other])["files"]
        self.assertEqual(len(group),1)
        self.assertEqual(len(group[0]["sources"]),2)

    def test_office_xml(self):
        from zipfile import ZipFile
        for kind,marker,part in [('DOCX',None,'word/document.xml'),('PPTX','ppt/presentation.xml','ppt/slides/slide1.xml'),('XLSX','xl/workbook.xml','xl/sharedStrings.xml')]:
            buf=io.BytesIO()
            with ZipFile(buf,'w') as z:
                if marker:z.writestr(marker,'<root/>')
                z.writestr('docProps/core.xml','<root><creator>Sample</creator></root>')
                z.writestr(part,'<root><t>Evidence</t></root>')
            result=inspect_file(file_request(buf.getvalue()))
            self.assertEqual(result['kind'],kind)
            self.assertEqual(result['metadata']['creator'],'Sample')
            self.assertEqual(result['excerpt'],'Evidence')
