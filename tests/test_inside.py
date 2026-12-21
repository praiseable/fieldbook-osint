import os
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from fieldbook.library import collection
from unittest import skipUnless
from fieldbook.cases.case_review import EvidenceQuery,search
from fieldbook.cases.signals import summarize
from fieldbook.providers import native_sources as native
from fastapi import HTTPException


class ProviderChecks(unittest.TestCase):
    @patch("fieldbook.providers.sources.fetch")
    def test_fcc(self,call):
        for n,auth in (("+12025550123",False),("+923001234567",True)):
            with self.assertRaises(HTTPException):native.complaint_summary(n,auth)
        call.assert_not_called()
        call.return_value=[dict(type_of_call_or_messge="Live Voice",reports="4",earliest="2026-01-01",latest="2026-03-01",state="excluded"),dict(reports="2")]
        item=native.complaint_summary("+12025550123",True)
        self.assertEqual(item["metadata"]["Matching reports"],6)
        self.assertEqual(item["metadata"]["Latest complaint"],"2026-03-01")
        self.assertNotIn("excluded",str(item))
        self.assertNotIn("caller_id_number",call.call_args.args[1]["$select"])
        call.return_value={}
        with self.assertRaises(HTTPException):native.complaint_summary("+12025550123",True)

    @patch("fieldbook.providers.sources.fetch")
    @patch.object(native,"_catalog",(0,[]))
    def test_incidents_local_only(self,call):
        base=dict(Title="Demo",Name="Demo",Domain="example.org",BreachDate="2025-03-04",PwnCount=51,IsVerified=True)
        call.return_value=[base,dict(base,IsMalware=True),dict(base,IsSensitive=True),dict(base,IsStealerLog=True)]
        self.assertEqual(len(list(native.site_incidents("example.org"))),1)
        self.assertEqual(len(list(native.site_incidents("demo"))),1)
        with self.assertRaises(ValueError):list(native.site_incidents("test@example.org"))
        call.assert_called_once_with(native.INCIDENTS,timeout=16)

    @patch("fieldbook.providers.sources.fetch")
    def test_paid(self,call):
        for fn in (native.shares,native.traffic,native.moz):
            with patch.dict(os.environ,{},clear=True):
                with self.assertRaises(ValueError):list(fn("example.org"))
        call.assert_not_called()
        with patch.dict(os.environ,{"MOZ_ACCESS_ID":"id","MOZ_SECRET_KEY":"testsecret","SPYFU_API_KEY":"testsecret","SHAREDCOUNT_KEY":"testsecret"}):
            call.return_value={"Facebook":{"total_count":7},"Pinterest":0}
            item=list(native.shares("example.org"))[0]
            self.assertNotIn("testsecret",str(item))
            self.assertEqual(item["metadata"]["Facebook total count"],7)
            call.return_value={"results":[{"seoClicks":55,"extra":"excluded"}]}
            self.assertEqual(list(native.traffic("example.org"))[0]["metadata"],{"seo Clicks":55})
            call.return_value={"results":[{"domain_authority":90,"page_authority":33,"other":"excluded"}]}
            item=list(native.moz("example.org/story"))[0]
            self.assertEqual(item["metadata"]["domain authority"],90)
            self.assertNotIn("excluded",str(item))
            self.assertEqual(call.call_args.kwargs["json_body"],{"targets":["https://example.org/story"]})

    @patch("fieldbook.providers.sources.fetch")
    def test_publications(self,call):
        row=dict(originalURL="https://example.org/story",title="Example",linkToArchive="https://arquivo.pt/wayback/123/https://example.org/story",
                 tstamp="20251201000000",digest="a")
        call.return_value={"response_items":[row,dict(row,originalURL="https://example.net/story"),dict(row,tstamp="20241201000000")]}
        self.assertEqual(len(list(native.publisher("example.org","public news"))),1)
        item=list(native.timeline("example.org/story"))[0]
        self.assertEqual(len(item["snapshots"]),2)
        self.assertTrue(item["snapshots"][0]["time"].startswith("2024"))
        with self.assertRaises(ValueError):list(native.publisher("example.org",""))

    @patch("fieldbook.providers.sources.fetch")
    def test_channels(self,call):
        with self.assertRaises(ValueError):list(native.channel_summary("@person"))
        call.assert_not_called()
        call.return_value=ElementTree.fromstring("<feed><title>Public channel</title><entry><videoId>jNQXAC9IVRw</videoId><title>Sample</title><published>2025-01-01</published><statistics views='8'/></entry></feed>")
        result=list(native.channel_summary("https://www.youtube.com/channel/UCBR8-60-B28hp2BmDPdntcQ"))[0]
        self.assertEqual(result["videos"][0]["views"],8)


class LocalChecks(unittest.TestCase):
    def test_case(self):
        entries=[{"id":i,"source":"Example","created":"2025","data":{"excerpt":s}} for i,s in enumerate([
              "One two zero two five five five zero one two three", "202-555-0123", "202-555-01234", "https://example.org/news", "https://example.org.fake/"])]
        entries.append(dict(entries[0],data={"kind":"Case review","phones":["+12025550123"]}))
        self.assertEqual(search(entries,EvidenceQuery(mode="phone",term="+12025550123"))["total"],2)
        self.assertEqual(search(entries,EvidenceQuery(mode="citations",term="example.org"))["total"],1)
        self.assertEqual(search(entries,EvidenceQuery(mode="phrase",term="five five"))["total"],1)
        self.assertEqual(search(entries*4,EvidenceQuery(mode="name",term="Example",page=2))["total"],20)

    def test_plate(self):
        data=b"plate,state,owner,make\nA123,CA,hidden,Demo\nA123,FL,hidden,Other\n"
        result=summarize(data,"plate","a123",column="ca")
        self.assertNotIn("hidden",str(result))
        self.assertNotIn("Other",str(result))
        self.assertEqual(result["metadata"]["Exact matches"],1)
        with self.assertRaises(HTTPException):summarize(b"plate\nA123","plate","A123",column="CA")

    def test_activity(self):
        data=b"date,type,likes,views,rating\n2026-01-01,video,10,120,5\n2026-01-02,post,0,0,1\n"
        for method in ("activity","posts","media","engagement","feedback"):
            r=summarize(data,method,"2026-01")
            self.assertEqual(r["metadata"]["Matching records"],1 if method=="media" else 2)
        self.assertEqual(summarize(data,"engagement","all")["metadata"]["Views"],120)
        self.assertEqual(summarize(data,"feedback","all")["metadata"]["Negative"],1)
        with self.assertRaises(HTTPException):summarize(data,"posts","2025-14")

    def test_privacy(self):
        data=b'<html><script src="https://assets.example.org/x"></script><img src="https://external.example/p?token=secret" width="1" height="1"><script src="https://www.google-analytics.com/test"></script></html>'
        r=summarize(data,"privacy","example.org")
        self.assertEqual(r["metadata"]["Distinct external hosts"],2)
        self.assertEqual(r["metadata"]["Possible 1 × 1 pixels"],1)
        self.assertNotIn("secret",str(r))

    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_coverage(self):
        data=collection.index()["forms"]
        previous=[x for x in data if x["baseline"]=="Unavailable"]
        self.assertEqual(len(previous),312)
        self.assertTrue(all(x["inside"] for x in previous if x["mode"]))
        self.assertTrue(all(not x["inside"] for x in data if x["status"]=="External"))
        self.assertEqual(sum(x["original"]=="Browser links" for x in previous),307)

