import unittest
from unittest.mock import patch
from fieldbook.library import collection
from unittest import skipUnless
from fieldbook.providers import live_results as live
from fieldbook.providers import native_sources
from ipaddress import ip_network
from fastapi import HTTPException


class LiveSources(unittest.TestCase):
    @patch("fieldbook.providers.sources.fetch")
    def test_community(self,fetch):
        for query in ("randomcode","https://discord.gg/demo?x=1","https://example.org/demo","https://discord.gg/demo/test"):
            with self.assertRaises(ValueError):list(live.community_invite(query))
        fetch.assert_not_called()
        link="https://discord.gg/community"
        fetch.return_value={"type":0,"guild":{"name":"Test","vanity_url_code":"community","features":[]}}
        with self.assertRaisesRegex(ValueError,"visibility"):list(live.community_invite(link))
        fetch.return_value["guild"]["features"]=["DISCOVERABLE"]
        fetch.return_value["inviter"]={"username":"excluded"}
        record=list(live.community_invite(link))[0]
        self.assertNotIn("excluded",str(record))
        self.assertEqual(record["metadata"]["Community"],"Test")

    @patch("fieldbook.providers.sources.fetch")
    def test_wallet(self,fetch):
        addr=live.CARDS["WalletExplorer"][2]
        with self.assertRaises(ValueError):list(live.address_stats("invalid"))
        fetch.assert_not_called()
        fetch.return_value={"found":True,"address":addr,"wallet_id":"excluded","txs_count":100,
                            "txs":[dict(amount_sent=0.3,amount_received=0.2,balance=0.11,time=1700000000,block_height=7)]}
        item=list(live.address_stats(addr))[0]
        self.assertEqual(item["activity"][0]["net_btc"],"-0.10000000")
        self.assertNotIn("excluded",str(item))
        fetch.return_value["address"]="wrong"
        with self.assertRaises(ValueError):list(live.address_stats(addr))
        fetch.return_value={"found":False}
        self.assertEqual(list(live.address_stats(addr)),[])

    @patch("fieldbook.providers.sources.fetch")
    def test_committee(self,fetch):
        cid="C00000935"
        fetch.return_value={"results":[{"committee_id":cid,"name":"Example","agent_name":"excluded"}]}
        item=list(live.committee("Example"))[0]
        self.assertNotIn("excluded",str(item))
        self.assertEqual(item["drilldown"],cid)
        fetch.return_value={"results":[{"committee_name":"Example","committee_id":cid,"receipts":2500.08,"cycle":2026}]}
        result=list(live.committee(cid))[0]
        self.assertEqual(result["metadata"]["Receipts"],"$2,500.08")
        self.assertNotIn("DEMO_KEY",str(result))

    @patch("fieldbook.providers.sources.fetch")
    def test_fcc_advertiser(self,fetch):
        with self.assertRaises(HTTPException):native_sources.complaint_summary("+12025550123",False,True)
        fetch.assert_not_called()
        fetch.return_value=[]
        item=native_sources.complaint_summary("+12025550123",True,True)
        self.assertEqual(item["metadata"]["Compared against"],"Number given by advertiser")
        self.assertTrue(fetch.call_args.args[1]["$where"].startswith("advertiser_business_phone_number in ("))

    @patch("fieldbook.providers.live_results.snapshot")
    def test_no_remote_indicator(self,snap):
        snap.return_value=({"example.org"},{"downloaded":"today"})
        self.assertTrue(list(live.warnings("EXAMPLE.ORG"))[0]["listed"])
        snap.assert_called_once_with("CERT")
        self.assertFalse(list(live.warnings("www.example.org"))[0]["listed"])
        with self.assertRaises(ValueError):list(live.warnings("http://example.org"))
        snap.return_value=(((ip_network("192.0.2.0/24"),),"2026","Source"),{"downloaded":"today"})
        self.assertTrue(list(live.drop("192.0.2.1"))[0]["listed"])
        snap.assert_called_with("IPv4")
        with self.assertRaises(ValueError):list(live.drop("192.0.2.1:123"))
        self.assertFalse(list(live.drop("198.51.100.5"))[0]["listed"])

    @patch.dict(live._cache,{},clear=True)
    @patch("fieldbook.providers.live_results.download")
    def test_cache_refresh_fails_closed(self,download):
        download.return_value=b'{"cidr":"192.0.2.0/24"}\n{"type":"metadata","records":1,"timestamp":1700000000}'
        one=list(live.drop("192.0.2.1"))[0]
        two=list(live.drop("192.0.2.2"))[0]
        self.assertFalse(one["catalog"]["reused"])
        self.assertTrue(two["catalog"]["reused"])
        self.assertEqual(download.call_count,1)
        live._cache["IPv4"]=(0,None,None)
        download.return_value=b"bad"
        with self.assertRaises(ValueError):list(live.drop("192.0.2.1"))
        with self.assertRaises(ValueError):live.parse_domains(b"404")
        with self.assertRaises(ValueError):live.parse_registry(b"<html>Error</html>")

    def test_aws(self):
        entry=b'<div class="dataset"><h3><a href="/example/">Earth &amp; climate</a></h3><p>This is a public dataset for studying climate variation</p></div>'
        data=live.parse_registry(entry*110)
        with patch("fieldbook.providers.live_results.snapshot",return_value=(data,{"downloaded":"today"})):
            result=list(live.aws_data("earth climate"))
            self.assertEqual(len(result),12)
            self.assertEqual(result[0]["title"],"Earth & climate")
            self.assertEqual(list(live.aws_data("unrelated")),[])

    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_review_283(self):
        rows=[f for f in collection.index()["forms"] if f["review"]=="Unavailable"]
        self.assertEqual(len(rows),283)
        self.assertEqual({f["live"] for f in rows if f["mode"] and not f["original_action"]},set(live.DIRECT.values()))
        self.assertTrue(all(not x["mode"] for x in rows if x["alternative"]))
        self.assertEqual(sum(bool(x["alternative"]) for x in rows),len(live.ALTERNATIVES))

