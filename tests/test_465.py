"""Offline provider checks. No sample or account data leaves the process."""
from contextlib import ExitStack
import json
import os
from unittest import TestCase
from unittest.mock import patch
from xml.etree.ElementTree import fromstring
import io
from urllib.parse import parse_qs, urlsplit
from fastapi import FastAPI, HTTPException

from fieldbook.library import collection
from unittest import skipUnless
from fieldbook.providers import sources
from fieldbook.monitoring import social
from fieldbook.providers import zip_access as guarded
from fieldbook.providers import zip_providers as public


def library_fixture():
    # Synthetic source rows for access control tests. No private data required.
    return {"forms":[dict(page=p,number=n,status="External",description="Topic",inside=False)
                     for p,n in guarded.FORMS],"pages":[]}


class ProviderChecks(TestCase):
    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_resolved(self):
        forms={(r["page"],r["number"]):r for r in collection.index()["forms"]}
        for pair,key in {**public.RESTORED,**public.FORM_SOURCES,("Currencies",13):"WalletExplorer"}.items():
            with self.subTest(pair=pair):
                f=forms[pair]
                self.assertEqual((f["mode"],f["status"],f["option"],f["inside"]),("search","Provider",key,True))
                self.assertIn(key,sources.SOURCES)
        self.assertEqual(len(guarded.FORMS),64)
        self.assertTrue(all(forms[k]["status"]=="External" for k in guarded.FORMS))
        self.assertEqual(len(set(guarded.FORMS)&set(public.FORM_SOURCES)),0)

    @patch("fieldbook.providers.sources.fetch")
    def test_inputs(self,fetch):
        for key in public.RESTORED.values():
            for bad in ("a/b","a b","bad@domain.org","https://local",".."):
                with self.assertRaises(ValueError):
                    list(public.PROVIDERS[key](bad))
        for bad in ("-91,70","0,181","0,1,2","NaN,+1","http://site.example"):
            with self.assertRaises(ValueError):
                list(public.wayback_tile(bad))
        for bad in ("https://test.org","x@example.org","site:example.org","x AND y"):
            with self.assertRaises(ValueError):
                public.words(bad)
        fetch.assert_not_called()

    def test_safe_links(self):
        for bad in ["https://test@example.org","https://user:pass@invalid.org/","http://example.org/","https://[","https://127.0.0.1/","javascript:alert(2)"]:
            self.assertFalse(public.public_link(bad))

    @patch("fieldbook.providers.sources.fetch")
    def test_privacy(self,fetch):
        fetch.return_value={"profile_url":"https://gravatar.com/test","display_name":"Example","verified_accounts":["ignore"]}
        self.assertNotIn("ignore",str(list(public.gravatar("test"))))
        with self.assertRaises(ValueError):
            list(public.gravatar("mismatch"))
        fetch.return_value={"data":[{"id":44,"attributes":{"primary_ext":"Person","name":"ignore"},"links":{"self":"https://littlesis.org/entities/44-test"}}]}
        self.assertFalse(list(public.littlesis("test")))
        fetch.return_value={"result":{"data":[{"autoImgProcessingResult":"UNBLURRED"},{"autoImgProcessingResult":"BLURRED","sequenceId":"12","sequenceIndex":"2","lat":2,"lng":2}]}}
        self.assertFalse(list(public.karta("50,60")))

    def test_maps(self):
        for n in public.MAPS:
            sample,=public.map_view("48.8584,2.2945",n)
            self.assertIn(urlsplit(sample["widget"]).hostname,["www.google.com","www.bing.com","yandex.com"])
            if n in range(6,10):
                self.assertIn("heading="+str(90*(n-6)),sample["url"])

    @patch("fieldbook.providers.sources.fetch")
    def test_feed_guards(self,fetch):
        fetch.return_value=fromstring("<rss><channel><link>https://www.pinterest.com/bad/</link></channel></rss>")
        with self.assertRaises(ValueError):
            list(public.pinterest("test"))
        fetch.return_value=fromstring("<rss><channel><item><title>test</title><link>https://www.bing.com/news/apiclick.aspx?url=https%3A%2F%2Fexample.org%2Fitem</link></item></channel></rss>")
        result,=public.bing("news",True)
        self.assertEqual(result["url"],"https://example.org/item")
        fetch.return_value={"results":{"cluster":[{"result":[{"id":"patent/../admin","patent":{"title":"ignore"}}]}]}}
        self.assertFalse(list(public.patents("solar")))

    @patch("fieldbook.providers.sources.fetch")
    def test_no_keys(self,fetch):
        app=FastAPI()
        sources.install(app)
        endpoint=next(r.endpoint for r in app.routes if r.path=="/api/discover")
        with patch("fieldbook.accounts.provider_keys.location",side_effect=FileNotFoundError),patch.dict(os.environ,{},clear=True),patch("fieldbook.monitoring.social.credentials",return_value={"key":""}):
            view=guarded.catalog(library_fixture())["forms"]
            pending=[x for x in view if (x["page"],x["number"]) in guarded.FORMS]
            self.assertEqual(len(pending),64)
            self.assertTrue(all(x["status"]=="External" and x["needed_key"] for x in pending))
            for key in guarded.PROVIDERS:
                with self.assertRaisesRegex(ValueError,"zip_access"):
                    list(guarded.run(key,"climate"))
                with self.assertRaises(HTTPException) as error:
                    endpoint(sources.Query(text="climate",providers=[key]))
                self.assertEqual(error.exception.status_code,403)
                with self.assertRaises(HTTPException):
                    endpoint(sources.Query(text="climate",providers=[key,"News"],confirmed=True))
        fetch.assert_not_called()

    def test_all_authorized_forms_with_fixtures(self):
        secret="simulated-credential-long-test"
        env={field:secret for v in guarded.NEEDS.values() for field in v.split(", ")}
        btc="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"
        item={"url":"https://example.org/paper","title":"Climate","published":"2024","origin":"test"}
        def mock(url,params=None,**kw):
            if "serpapi.com" in url:
                field={"google_images":"images_results","yandex_images":"images_results","google_videos":"video_results"}.get(params["engine"],"organic_results")
                site=next((v[5:] for v in params.get("q","").split() if v.startswith("site:")),"example.org")
                return {field:[{"title":"Climate","link":"https://"+site+"/paper"}]}
            if "customsearch" in url:
                self.assertTrue(params["fileType"])
                return {"items":[{"title":"News","link":"https://example.org/news."+params["fileType"]}]}
            if "youtube" in url:
                return {"items":[{"id":{"videoId":"abcdefgh123"},"snippet":{"title":"Film"}}]}
            if "brave.com" in url:
                return {"web":{"results":[item]}}
            if "opencorporates" in url:
                return {"results":{"companies":[{"company":{"name":"Org","opencorporates_url":"https://opencorporates.com/companies/uk/1"}}]}}
            if "courtlistener" in url:
                return {"results":[{"caseName":"Example","docket_id":2}]}
            if "api.core" in url:
                return {"results":[dict(item,id=4)]}
            if "muckrock" in url:
                return {"results":[dict(item,id=5)]}
            if "ebay" in url:
                return {"itemSummaries":[{"itemWebUrl":"https://www.ebay.com/itm/5","price":{"currency":"USD","value":1},"title":"Item"}]}
            if "blockchair" in url:
                return {"data":{url.split("/")[-1]:{"address":{"balance":"0","transaction_count":1}}}}
            raise AssertionError(urlsplit(url).hostname)
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,env))
            stack.enter_context(patch("fieldbook.providers.sources.fetch",side_effect=mock))
            stack.enter_context(patch("fieldbook.monitoring.social.credentials",return_value={"token":secret}))
            stack.enter_context(patch("fieldbook.monitoring.social._validate",return_value=True))
            stack.enter_context(patch("fieldbook.monitoring.social._direct",return_value=[item]))
            stack.enter_context(patch("fieldbook.monitoring.social._reddit",return_value=[item]))
            routed=guarded.catalog(library_fixture())["forms"]
            checked=0
            for r in routed:
                key=guarded.FORMS.get((r["page"],r["number"]))
                if not key:
                    continue
                with self.subTest(key=key):
                    self.assertEqual((r["status"],r["option"],r["inside"]),("Provider",key,True))
                    q=guarded.CARDS[key][2] or ("0x"+"1"*40 if key=="Blockchair16" else btc)
                    data=list(guarded.run(key,q))
                    self.assertTrue(data)
                    self.assertNotIn(secret,str(data))
                    checked+=1
            self.assertEqual(checked,64)

    def test_reddit_scopes(self):
        cfg={"REDDIT_USERNAME":"example","REDDIT_CLIENT_ID":"test","REDDIT_CLIENT_SECRET":"sample"}
        with patch("fieldbook.monitoring.social.build_opener") as client,patch.dict(social._REDDIT,{},clear=True):
            def read(req,timeout):
                if req.data:
                    return io.BytesIO(b'{"access_token":"fixture","expires_in":1000}')
                self.assertEqual(urlsplit(req.full_url).hostname,"oauth.reddit.com")
                return io.BytesIO(b'{"data":{"children":[]}}')
            client.return_value.open.side_effect=read
            for field,expected in (("video","site:v.redd.it"),("title","title:"),("site","site:"),("url","url:")):
                list(social._reddit(cfg,"test",field=field))
                url=client.return_value.open.call_args.args[0].full_url
                self.assertTrue(parse_qs(urlsplit(url).query)["q"][0].startswith(expected))

