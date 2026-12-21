import unittest
from unittest.mock import patch
from fastapi import HTTPException
from fieldbook.providers import sources
from fieldbook.library import collection
from unittest import skipUnless


class IntegrationTests(unittest.TestCase):
    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_inventory(self):
        data=collection.index()
        self.assertEqual(len(data["pages"]),28)
        self.assertEqual(sum(x["forms"] for x in data["pages"]),746)
        self.assertEqual(sum(x["group"]=="Video" for x in data["media"]),79)

    @patch("fieldbook.providers.sources.credentials",return_value=(None,None))
    @patch("fieldbook.providers.sources.fetch")
    def test_missing(self,fetch,credentials):
        with self.assertRaises(HTTPException) as error:
            sources.live_phone(sources.Phone(number="+12025550123",authorized=True))
        self.assertEqual(error.exception.status_code,503)
        fetch.assert_not_called()

    @patch("fieldbook.providers.sources.credentials",return_value=("test","secret"))
    @patch("fieldbook.providers.sources.fetch",return_value={"line_type_intelligence":{"carrier_name":"Demo","type":"mobile"}})
    def test_authorization(self,fetch,credentials):
        req=sources.Phone(number="+12025550123",authorized=False)
        with self.assertRaises(HTTPException):
            sources.live_phone(req)
        fetch.assert_not_called()
        req.authorized=True
        self.assertEqual(sources.live_phone(req)["carrier"],"Demo")
        self.assertEqual(fetch.call_count,1)

    @patch("fieldbook.providers.sources.fetch",side_effect=TimeoutError)
    def test_timeout(self,fetch):
        result=sources.search_one("Discussion","news")
        self.assertIn("error",result)
        self.assertFalse(result["rows"])
    @patch("fieldbook.providers.sources.enterprise",return_value=("demo","key"))
    @patch("fieldbook.providers.sources.fetch")
    def test_telnyx(self,fetch,enterprise):
        x=sources.Phone(number="+12025550123",authorized=True)
        fetch.return_value={"data":{"enterprise_id":"demo","phone_number":x.number,"reputation_data":{"spam_risk":"low"}}}
        self.assertEqual(sources.reputation(x)["spam_risk"],"low")
        fetch.return_value["data"]["enterprise_id"]="another"
        with self.assertRaises(HTTPException):
            sources.reputation(x)
        x.authorized=False
        with self.assertRaises(HTTPException):
            sources.reputation(x)
        self.assertEqual(fetch.call_count,2)

    def test_export(self):
        from fieldbook.cases.export_review import review
        data=b'{"posts":[{"date":"yesterday","body":"notice"},{"date":"today","body":"event"}]}'
        self.assertEqual(review(data,"notice","posts",1,"Community")["total"],1)
        self.assertEqual(review(data,"notice","today",1,"Community")["total"],0)
        with self.assertRaises(HTTPException):
            review(b'[invalid',"test","",1,"General")

    def test_checksum(self):
        from fieldbook.cases.references import bitcoin_address
        self.assertEqual(bitcoin_address("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"),"Base58Check")
        with self.assertRaises(ValueError):
            bitcoin_address("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNb")

    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_form_integrity(self):
        forms=collection.index()["forms"]
        self.assertEqual(len(set((x["page"],x["number"]) for x in forms)),746)
        for f in forms:
            if f["url"]:self.assertTrue(f["url"].startswith("https://"))
            if f["mode"]=="search":self.assertIn(f["option"],sources.SOURCES)
            if f["status"]=="Unavailable":self.assertFalse(f["mode"])
