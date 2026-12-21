"""Offline provider fixtures. No credentialed API is contacted by these tests."""
import io
import json
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from xml.etree.ElementTree import fromstring

from fastapi import HTTPException
from pypdf import PdfReader

from fieldbook.monitoring import briefing
from fieldbook.monitoring import pulse
from fieldbook.monitoring import social
from tests import test_monitor
from fieldbook.monitoring import monitor

INDEX="""<rss><channel>
<item><title>Climate &amp; energy - X</title><source url="https://x.com">X</source><link>https://news.google.com/rss/articles/abcd</link><pubDate>Wed, 12 Aug 2026 11:00:00 GMT</pubDate><guid>A</guid></item>
<item><title>Unrelated</title><source url="https://help.x.com">X</source><link>https://news.google.com/b</link></item>
<item><title>Fake domain</title><source url="https://x.com.example.org">X</source><link>https://news.google.com/c</link></item>
<item><title>Fake link</title><source url="https://x.com">X</source><link>https://example.org/c</link></item>
</channel></rss>"""

def settings(k):
    return {field:"123456" if field.endswith("_ID") else "mocktestvalue" for field in social.CONNECTIONS[k][3]}

class SocialTests(unittest.TestCase):
    def setUp(self):
        for cache in (social._CACHE,social._COOLDOWN,social._REDDIT,social._RESEARCH):
            cache.clear()
            self.addCleanup(cache.clear)
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for change in (patch.object(social,"ROOT",Path(folder.name)),patch.dict(os.environ,{},clear=True)):
            change.start()
            self.addCleanup(change.stop)

    def test_network_validation(self):
        for keys,topic in [(["api_x"],""),(["index_x","api_x"],"climate"),(["unknown"],"test"),(["index_x"],"https://wrong"),
                           (["index_x"],"@user"),(["index_x"],"climate OR from:user")]:
            with self.assertRaises(HTTPException):
                social.validate(keys,topic)
        self.assertEqual(social.validate(["index_x"]," #climate "),"#climate")

    def test_public_index_source_validation_and_filter_cache(self):
        with patch("fieldbook.providers.sources.fetch",return_value=fromstring(INDEX)) as fetch:
            rows,checks=social.collect(["index_x"],"climate","private phrase")
            self.assertFalse(rows)
            self.assertEqual(checks[0]["count"],1)
            self.assertNotIn("private phrase",str(fetch.call_args))
            rows,checks=social.collect(["index_x"],"climate")
            self.assertEqual(rows[0]["title"],"Climate & energy")
            self.assertTrue(checks[0]["cached"])
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(social.recent_row(pulse.identity(rows[0])),rows[0])

    def test_hn_is_a_reference_only(self):
        submission={"url":"https://www.reddit.com/r/science/comments/xyz/something/?q=tag",
                    "objectID":"223","title":"Editorial headline","created_at":"2026-01-01T01:00:00Z"}
        with patch("fieldbook.providers.sources.fetch",return_value={"hits":[submission,dict(submission,url="https://other.com/r/test/comments/other")] }):
            rows,checks=social.collect(["index_reddit"])
            self.assertEqual(len(rows),1)
            self.assertIn("Hacker News",rows[0]["origin"])
            self.assertEqual(rows[0]["publisher"],"r/science")
            self.assertFalse(rows[0]["metrics"])
            self.assertIn("item?id=223", rows[0]["reference"])

    def test_direct_apis(self):
        payloads={
            "api.x.com":{"data":[dict(id="123",text="Climate report",created_at="2026-02-01",public_metrics={"like_count":18})]},
            "graph.facebook.com":{"data":[dict(id="456",message="Climate news",created_time="2026-02-01",permalink_url="https://www.facebook.com/press/posts/456")]},
            "graph.instagram.com":{"data":[dict(id="345",timestamp="2026-02-01",caption="Climate story",permalink="https://www.instagram.com/p/abc/",like_count=3)]},
            "open.tiktokapis.com":{"data":{"videos":[dict(id="777",video_description="Climate video",share_url="https://www.tiktok.com/@news/video/777",create_time=1700000000,like_count=2)]}}
        }
        def reply(url,params,**kwargs):
            self.assertEqual(kwargs.get("bearer"),"mocktestvalue")
            self.assertNotIn("mocktestvalue",url+json.dumps(params))
            if "api.x.com" not in url:
                self.assertNotIn("climate",str(params))
            return payloads[social.urlsplit(url).hostname]
        keys=["api_x","api_facebook","api_instagram","api_tiktok"]
        with patch("fieldbook.providers.sources.fetch",side_effect=reply),patch("fieldbook.monitoring.social.credentials",side_effect=settings):
            rows,checks=social.collect(keys,"climate")
            self.assertEqual([x["error"] for x in checks],[""]*4)
            self.assertEqual(len(rows),4)
            self.assertEqual(rows[0]["metrics"]["Likes"],18)
            self.assertNotIn("mocktestvalue",json.dumps([rows,checks]))

    def test_reddit_client_credentials(self):
        post=dict(title="Climate science",id="abc",permalink="/r/science/comments/abc/news/",
                  subreddit="science",created_utc=1700000000,num_comments=25)
        def read(req,timeout):
            if req.full_url.startswith("https://www.reddit.com/api/v1/access_token"):
                self.assertEqual(req.data,b"grant_type=client_credentials")
                return io.BytesIO(b'{"access_token":"example","expires_in":3600}')
            self.assertTrue(req.full_url.startswith("https://oauth.reddit.com/search?"))
            self.assertEqual(req.get_header("Authorization"),"Bearer example")
            return io.BytesIO(json.dumps(dict(data={"children":[{"kind":"t3","data":post}]})).encode())
        with patch("fieldbook.monitoring.social.build_opener") as op,patch("fieldbook.monitoring.social.credentials",side_effect=settings):
            op.return_value.open.side_effect=read
            rows,checks=social.collect(["api_reddit"],"climate")
            self.assertFalse(checks[0]["error"])
            self.assertEqual(rows[0]["metrics"]["Comments"],25)

    def test_missing_access_no_fallback(self):
        with patch("fieldbook.providers.sources.fetch") as fetch:
            rows,checks=social.collect(["api_reddit","api_x","api_instagram","api_facebook","api_tiktok"],"environment")
            fetch.assert_not_called()
            self.assertFalse(rows)
            self.assertTrue(all(c["error"] for c in checks))

    def test_approved_research_and_hashtag(self):
        with self.assertRaises(HTTPException):
            social.validate(["hashtag_instagram"],"not single")
        def reply(url,params,**kw):
            if "ig_hashtag_search" in url:
                self.assertEqual(params["q"],"climate")
                return {"data":[{"id":"2121"}]}
            if "recent_media" in url:
                self.assertIn("/2121/",url)
                return {"data":[dict(id="56",caption="climate",timestamp=1700000000,permalink="https://www.instagram.com/p/abc/")]}
            self.assertEqual(kw["json_body"]["query"]["and"][0]["field_name"],"hashtag_name")
            return {"data":{"videos":[dict(id=4567,video_description="climate",create_time=1700000000)]}}
        with patch("fieldbook.monitoring.social._research_token",return_value="fake"),patch("fieldbook.monitoring.social.credentials",side_effect=settings),patch("fieldbook.providers.sources.fetch",side_effect=reply):
            rows,checks=social.collect(["hashtag_instagram","research_tiktok"],"#climate")
            self.assertEqual([s["error"] for s in checks],["",""])
            self.assertEqual(rows[0]["platform"],"Instagram")
            self.assertIn("archived",rows[1]["origin"])

    def test_rate_limit_does_not_leak(self):
        error=HTTPError("https://example.org/",429,"secret",{"Retry-After":"600"},None)
        with patch("fieldbook.providers.sources.fetch",side_effect=error) as fetch:
            _,checks=social.collect(["index_facebook"])
            self.assertIn("429",checks[0]["error"])
            self.assertNotIn("secret",str(checks))
            social.collect(["index_facebook"],"different")
            self.assertEqual(fetch.call_count,1)

    def test_encrypted_local_connections(self):
        value="mockcredential_test_1234"
        result=social.configure("x",social.Connection(values={"X_BEARER_TOKEN":value}))
        self.assertTrue(result["configured"])
        self.assertNotIn(value,json.dumps(social.catalog()))
        self.assertNotIn(value.encode(),social._path("x").read_bytes())
        self.assertEqual(social.credentials("x")["X_BEARER_TOKEN"],value)
        self.assertFalse(social.configure("x",social.Connection(remove=True))["configured"])

    def test_social_case_and_report(self):
        fixture=test_monitor.MonitorTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        engine=fixture.engine
        with patch("fieldbook.providers.sources.fetch",return_value=fromstring(INDEX)):
            cid=engine.plan(monitor.Plan(name="Coverage",social=["index_x"],topic="climate"))["cid"]
            engine.start(cid)
            engine.pool.shutdown()
            case=engine.index()["cases"][0]
            self.assertEqual(case["unread"],1)
            with fixture.connect() as db:
                row=monitor.inbox(db,cid)[0]
            engine.mark_read(cid,row["id"])
            self.assertEqual(engine.index()["cases"][0]["unread"],0)
            payload=monitor.Capture(fingerprint=pulse.identity(row),note="Review")
            self.assertFalse(engine.capture(cid,payload)["existing"])
            self.assertTrue(engine.capture(cid,payload)["existing"])
            self.assertEqual(engine.index()["cases"][0]["total"],1)
            pdf=engine.report(cid,monitor.Selection(ids=[row["id"]]))
            self.assertIn("X via Google News",PdfReader(io.BytesIO(pdf.body)).pages[1].extract_text())
            with self.assertRaises(HTTPException):
                engine.mark_read(fixture.cid,row["id"])
            with self.assertRaises(HTTPException):
                engine.capture(cid,monitor.Capture(fingerprint="0"*64))

