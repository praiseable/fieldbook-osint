import json
import unittest
from unittest.mock import patch
import os
from fastapi import HTTPException
from fieldbook.library import collection
from unittest import skipUnless
from fieldbook.providers import public_catalogs as catalogs
from fieldbook.cases import signals
from fieldbook.providers import sources


class LocalTests(unittest.TestCase):
    def test_reports(self):
        raw=b"Company_Phone_Number,Violation_Date,Subject,Recorded_Message_Or_Robocall,Consumer_City\n2025550123,2026-01-02,Fraud,Y,Excluded\n202-555-0123,2026-01-01,Test,N,Excluded\n"
        item=signals.summarize(raw,"complaints","+12025550123","US")
        self.assertEqual(item["metadata"]["Exact matches"],2)
        self.assertEqual(item["metadata"]["Reported robocalls"],1)
        self.assertEqual(item["metadata"]["First dated match"],"2026-01-01")
        self.assertNotIn("Excluded",str(item))
        self.assertEqual(signals.summarize(raw,"complaints","+12025550199","US")["metadata"]["Exact matches"],0)

    def test_calls(self):
        item=signals.summarize(b'{"calls":[{"phone":"03001234567","direction":"in","duration":"01:05:01"},{"phone":"+923001234567","direction":"out","duration":10}]}',"calls","+923001234567")
        self.assertEqual(item["metadata"]["Incoming"],1)
        self.assertEqual(item["metadata"]["Duration in seconds"],3911)
        self.assertEqual(item["phones"],["+923001234567"])

    def test_exact(self):
        for kind,field,q in [("name","Full Name","A Test"),("email","Email","A@example.org"),("address","street","Main Rd"),
                             ("username","alias","@Demo"),("vehicle","VIN","5UXWX7C5XBA000000"),("plate","plate","DEMO")]:
            raw=json.dumps([{field:q.lower(),"other":"secret"},{field:q+"Z"}]).encode()
            result=signals.summarize(raw,kind,q)
            self.assertEqual(result["metadata"]["Exact matches"],1)
            self.assertNotIn("secret",str(result))

    def test_malformed(self):
        for raw in (b'{"bad":1}',b'bad,header\nrow',b'phone,phone\nx,y',b'\xff',b'\0',b''):
            with self.assertRaises(HTTPException):signals.summarize(raw,"calls","+12025550123","US")
        with self.assertRaises(HTTPException):signals.summarize(b'phone\n1234',"phone","bad")
        self.assertEqual(signals.summarize(b"ID\n2025550123","phone","+12025550123","US","ID")["metadata"]["Exact matches"],1)

    def test_rdap_dates(self):
        raw=b'{"objectClassName":"domain","ldhName":"EXAMPLE.ORG","events":[{"eventAction":"registration","eventDate":"2020-02-02T23:00:00Z","eventActor":"excluded"}]}'
        item=signals.summarize(raw,"registration","example.org")
        self.assertEqual(item["metadata"]["registration"],"2020-02-02")
        self.assertNotIn("excluded",str(item))
        with self.assertRaises(HTTPException):signals.summarize(raw,"registration","other.example")
        raw=b'{"objectClassName":"ip network","startAddress":"192.0.2.0","endAddress":"192.0.2.255","country":"US"}'
        self.assertEqual(signals.summarize(raw,"network","192.0.2.9")["addresses"],["192.0.2.9"])
        with self.assertRaises(HTTPException):signals.summarize(raw,"network","192.0.3.5")

    def test_offline_files(self):
        raw=b"network,country\n192.0.2.0/24,AA\n192.0.2.1/32,BB\n"
        self.assertEqual(signals.summarize(raw,"country","192.0.2.1")["metadata"]["Dataset country"],"BB")
        raw=b"ip,label\n2001:db8::1,Test\n"
        self.assertEqual(signals.summarize(raw,"blocklist","2001:db8::1")["metadata"]["List label"],"Test")
        raw=b"short_url,destination\nhttps://example.org/q,https://example.com/private?token=x\n"
        self.assertNotIn("token",str(signals.summarize(raw,"redirect","https://example.org/q")))
        raw=b'{"data":{"type":"domain","id":"example.org","attributes":{"last_analysis_stats":{"malicious":2,"harmless":17}}}}'
        self.assertEqual(signals.summarize(raw,"verdict","example.org")["metadata"]["harmless"],17)


class CatalogTests(unittest.TestCase):
    @patch("fieldbook.providers.sources.fetch")
    def test_wayback(self,fetch):
        for page in ["http://127.0.0.1","https://me@example.org/","a.local","https://a.example/?private","https://*.example","http://a.example:80/","https://a.example/#key"]:
            with self.assertRaises(ValueError):list(catalogs.wayback(page))
        fetch.assert_not_called()
        fetch.return_value={"archived_snapshots":{"closest":{"url":"http://web.archive.org/web/20261216000000/https://example.org/","status":"200","available":True,"timestamp":"20261216000000"}}}
        item=list(catalogs.wayback("example.org","2026-12-16"))[0]
        self.assertTrue(item["url"].startswith("https://web.archive.org/"))
        self.assertEqual(fetch.call_args.args[1]["timestamp"],"20261216")
        fetch.return_value["archived_snapshots"]["closest"]["url"]="https://example.net/web/"
        with self.assertRaises(ValueError):list(catalogs.wayback("example.org"))

    @patch("fieldbook.providers.sources.fetch")
    def test_youtube(self,fetch):
        # A missing environment value falls back to the user's encrypted key.
        with patch.dict(os.environ,{"YOUTUBE_API_KEY":""}), patch("fieldbook.accounts.provider_keys.location",side_effect=FileNotFoundError):
            with self.assertRaisesRegex(ValueError,"key"):list(catalogs.video_data("jNQXAC9IVRw"))
            fetch.assert_not_called()
        with patch.dict(os.environ,{"YOUTUBE_API_KEY":"synthetic"}):
            fetch.return_value={"items":[{"snippet":{"title":"Demo"},"contentDetails":{"regionRestriction":{"blocked":["CA"]}}}]}
            result=list(catalogs.video_data("jNQXAC9IVRw"))
            self.assertIn("CA",result[0]["summary"])
            self.assertNotIn("synthetic",str(result))
            self.assertNotIn("synthetic",str(fetch.call_args.args))
            fetch.return_value={"items":[{"snippet":{"topLevelComment":{"id":"abc","snippet":{"publishedAt":"2026","textDisplay":"Sample","author":"excluded"}}}}]}
            self.assertNotIn("excluded",str(list(catalogs.video_data("jNQXAC9IVRw","Sample"))))
            self.assertEqual(fetch.call_args.args[1]["searchTerms"],"Sample")

    @patch("fieldbook.providers.sources.fetch")
    def test_ftc(self,fetch):
        with patch.dict(os.environ,{"FTC_API_KEY":"test"}):
            fetch.return_value={"data":[{"attributes":{"company-phone-number":"2025550123","consumer-city":"excluded"}}]}
            data=catalogs.latest_complaints()
            item=signals.summarize(json.dumps(data).encode(),"complaints","+12025550123",online=True)
            self.assertNotIn("excluded",str(item))
            self.assertEqual(item["metadata"]["Exact matches"],1)
            self.assertNotIn("2025550123",str(fetch.call_args))

    @patch("fieldbook.providers.sources.fetch")
    def test_topics(self,fetch):
        fetch.return_value={"data":[{"permalink":"/r/reddit.com/comments/abc/test/","title":"Demo","created_utc":1231006505},{"permalink":"/r/test/comments/abc/test/","selftext":"[deleted]"}]}
        self.assertEqual(len(list(catalogs.topics("climate",False,"desc"))),1)
        fetch.return_value=1231006505
        self.assertIn("2009",list(catalogs.first_seen("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"))[0]["first_seen"])

    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_inventory(self):
        rows=collection.index()["forms"]
        self.assertEqual(len(rows),746)
        self.assertEqual(sum(x["previous"]=="Unavailable" for x in rows),438)
        for x in rows:
            self.assertTrue(x["description"])
            self.assertEqual(bool(x["mode"]),x["status"]!="Unavailable")
            if x["mode"]=="search":self.assertIn(x["option"],sources.SOURCES)
            if x["fallback"]:self.assertFalse(x["mode"])
            self.assertNotIn("api_key=",str(x).lower())
        self.assertEqual(len([x for x in rows if x["mode"]=="bundle"]),17)

