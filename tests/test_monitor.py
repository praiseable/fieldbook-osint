import io
import gzip
from fieldbook.providers import sources
import json
import sqlite3
import tempfile
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from unittest.mock import patch
from xml.etree.ElementTree import fromstring

from fastapi import HTTPException
from pypdf import PdfReader
from fieldbook.monitoring import monitor
from fieldbook.monitoring import pulse

RSS = """<rss><channel>
<item><title>Pakistan flood relief brings hope #Water</title><link>https://example.org/a</link>
<pubDate>Fri, 13 Feb 2026 16:20:00 +0500</pubDate></item>
<item><title>US exports</title><link>https://example.org/b</link></item>
<item><title>Discard</title><link>javascript:alert(1)</link></item>
</channel></rss>"""

class FeedTests(unittest.TestCase):
    def setUp(self):
        pulse._CACHE.clear()
        self.addCleanup(pulse._CACHE.clear)

    def test_filter_cache_and_failure(self):
        def read(url,**kwargs):
            if url == pulse.FEEDS["geo"][2]:
                raise TimeoutError()
            return fromstring(RSS)
        with patch("fieldbook.monitoring.pulse.sources.fetch",side_effect=read) as request:
            a,checks=pulse.collect(["geo","dawn"],"flood relief, snow")
            self.assertTrue(checks[0]["error"])
            self.assertEqual(checks[1]["count"],2)
            self.assertEqual(checks[1]["matched"],1)
            b,checks=pulse.collect(["dawn"],"exports")
            self.assertEqual(request.call_count,2)
            self.assertTrue(checks[0]["cached"])
            self.assertNotIn("relief",str(request.call_args_list))
            self.assertTrue(a[0]["published"].startswith("2026-02-13T11:20"))
            r=pulse.annotate(a[0])
            self.assertEqual(r["countries"],["Pakistan"])
            self.assertEqual(r["tone"],"Positive")
            self.assertIn("#water",r["words"])
            self.assertEqual(pulse.annotate(b[0])["countries"],["United States of America"])

    def test_gzip_feeds_respect_expanded_limit_and_xml_checks(self):
        with patch("fieldbook.providers.sources.build_opener") as opener:
            def check(data):
                opener.return_value.open.return_value=io.BytesIO(gzip.compress(data))
                return sources.fetch("https://example.org/feed",rss=True)
            self.assertEqual(check(RSS.encode()).tag,"rss")
            with self.assertRaises(ValueError):
                check(b"<rss>"+b" "*2000001+b"</rss>")
            with self.assertRaises(ValueError):
                check(b'<!DOCTYPE a [<!ENTITY a "unsafe">]><rss/>')

    def test_atom_trends_and_links(self):
        xml=fromstring('<feed xmlns="urn:a" xmlns:v="urn:v"><entry><title>Story</title><v:videoId>01234567890</v:videoId></entry></feed>')
        self.assertEqual(pulse.parse("bbcvideo",xml,pulse.now())[0]["url"],"https://www.youtube.com/watch?v=01234567890")
        xml=fromstring('<rss xmlns:t="urn:t"><channel><item><title>energy &amp; heat</title><t:approx_traffic>5K+</t:approx_traffic></item></channel></rss>')
        trend=pulse.parse("trends",xml,pulse.now())[0]
        self.assertEqual(trend["volume"],"5K+")
        self.assertIn("energy+%26+heat",trend["url"])
        for url in ["javascript:test","file:///C:/","https://user@test/","http://[","//example.org","https://example.org/\n"]:
            self.assertFalse(pulse.link(url))

class MonitorTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path=Path(folder.name)/"cases.db"
        @contextmanager
        def connect():
            db=sqlite3.connect(path)
            db.row_factory=sqlite3.Row
            db.execute("pragma foreign_keys=on")
            try:
                with db:
                    yield db
            finally:
                db.close()
        self.connect=connect
        with connect() as db:
            db.executescript("""create table cases(id integer primary key,name text unique);
                           create table items(id integer primary key,cid,created,source,note,data,removed);""")
        self.engine=monitor.Monitor(connect,lambda *args:None)
        self.addCleanup(self.engine.pool.shutdown)
        self.cid=self.engine.plan(monitor.Plan(name="Review",feeds=["bbc"]))["cid"]
        self.upload=monitor.Upload(rows=[monitor.Headline(title="First report",url="https://example.org/",published="2026-02-12")])

    def test_upload_isolation_and_pdf(self):
        cid=self.cid
        for n in (1,0):
            self.assertEqual(self.engine.upload(cid,self.upload)["added"],n)
        with self.connect() as db:
            hid=monitor.inbox(db,cid)[0]["id"]
        second=self.engine.plan(monitor.Plan(name="Second",feeds=["geo"]))["cid"]
        with self.assertRaises(HTTPException):
            self.engine.report(second,monitor.Selection(ids=[hid]))
        with self.assertRaises(HTTPException):
            self.engine.save(second,hid,monitor.Save())
        for _ in range(2):
            self.engine.save(cid,hid,monitor.Save(note="Review note"))
        with self.connect() as db:
            self.assertEqual(db.execute("select count(*) from items").fetchone()[0],1)
            self.assertEqual(monitor.inbox(db,cid)[0]["saved"],1)
        pdf=self.engine.report(cid,monitor.Selection(ids=[hid]))
        pages=PdfReader(io.BytesIO(pdf.body)).pages
        self.assertEqual(len(pages),3)
        self.assertIn("First report",pages[-1].extract_text())
        self.assertTrue(pages[-1].get("/Annots"))
        with self.connect() as db:
            db.execute("update items set removed='yes'")
            self.assertIsNone(monitor.inbox(db,cid)[0]["saved"])

    def test_link_titles_and_keep_notes_private(self):
        doc = json.dumps(dict(kind="Article", title="An existing source",URLs=["https://example.org/story"]))
        with self.connect() as db:
            db.execute("insert into items(id,cid,data,note,created) values(1,?,?,?,?)",
                       (self.cid,doc,"Private note",pulse.now()))
        with self.assertRaises(HTTPException):
            self.engine.attach(self.cid+1,1)
        self.engine.attach(self.cid,1)
        self.engine.attach(self.cid,1)
        self.assertEqual(self.engine.index()["cases"][0]["total"],1)
        with self.connect() as db:
            row=monitor.inbox(db,self.cid)[0]
            self.assertEqual(row["id"],-1)
            self.assertNotIn("Private note",str(row))
        pdf=self.engine.report(self.cid,monitor.Selection(ids=[-1]))
        self.assertIn("An existing source",PdfReader(io.BytesIO(pdf.body)).pages[-1].extract_text())
        with self.connect() as db:
            db.execute("update items set removed='yes'")
            self.assertFalse(monitor.inbox(db,self.cid))
            db.execute("update items set removed=null")
        self.engine.detach(self.cid,1)
        with self.connect() as db:
            self.assertFalse(monitor.inbox(db,self.cid))
            self.assertEqual(db.execute("select note from items").fetchone()[0],"Private note")

    def test_due_scheduling_and_restart(self):
        with patch("fieldbook.monitoring.monitor.pulse.collect",return_value=([],[])) as collect:
            self.engine.tick()
            collect.assert_not_called()
            self.engine.plan(monitor.Plan(cid=self.cid,revision=1,feeds=["dawn"],minutes=30))
            with self.connect() as db:
                db.execute("update monitors set due=1")
            other=monitor.Monitor(self.connect,lambda *args:None)
            other.tick()
            other.pool.shutdown()
            collect.assert_called_once_with(["dawn"],"")
            self.assertGreater(self.engine.index()["cases"][0]["due"],time.time())
            self.engine.tick()
            self.assertEqual(collect.call_count,1)

    def test_busy_and_changed_plan(self):
        started,stop=Event(),Event()
        def fetch(*args):
            started.set()
            stop.wait(3)
            return pulse.parse("bbc",fromstring(RSS),pulse.now()),[]
        with patch("fieldbook.monitoring.monitor.pulse.collect",side_effect=fetch) as collect:
            self.engine.start(self.cid)
            self.assertTrue(started.wait(2))
            self.engine.start(self.cid)
            self.engine.plan(monitor.Plan(cid=self.cid,revision=1,feeds=["dawn"]))
            stop.set()
            self.engine.pool.shutdown()
            self.assertEqual(collect.call_count,1)
            self.assertEqual(self.engine.index()["cases"][0]["total"],0)
            with self.assertRaises(HTTPException):
                self.engine.plan(monitor.Plan(cid=self.cid,revision=1,feeds=["dawn"]))

    def test_reject_bad_rows_and_feeds(self):
        with self.assertRaises(HTTPException):
            self.engine.plan(monitor.Plan(name="Example",feeds=["http://unknown"]))
        with self.assertRaises(HTTPException):
            self.engine.upload(self.cid,monitor.Upload(rows=self.upload.rows+[monitor.Headline(title="bad",url="file:///C:/")]))
        self.assertEqual(self.engine.index()["cases"][0]["total"],0)

