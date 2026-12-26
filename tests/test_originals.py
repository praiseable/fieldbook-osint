from fastapi import FastAPI, HTTPException
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
from fieldbook.library import collection
from unittest import skipUnless
from fieldbook.library import original_audit
from fieldbook.providers import original_sources as original
from fieldbook.accounts import sender_keys
from fieldbook.providers import sources


class OriginalChecks(TestCase):
    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_inventory(self):
        before = {(f["page"], f["number"]): f for f in collection.index()["forms"] if f["last_review"] == "Unavailable"}
        self.assertEqual(len(before), 281)
        excluded={k:v for k,v in before.items() if v["excluded_before"]}
        self.assertEqual(len(excluded),266)
        self.assertEqual({k for k,v in excluded.items() if v["mode"]},{("Username",19),("Username",20),("Email",19),("Communities",19),("Communities",71),("Username",16),("Username",24),("Images",22),("Communities",48),("Communities",67)})
        self.assertEqual(sum(r["outcome"]=="Excluded" for r in excluded.values()),255)
        self.assertEqual(set(before), set(original_audit.TASK))
        self.assertTrue(all(row["original_note"] and row["outcome"] for row in before.values()))
        self.assertEqual({pair: f["live"] for pair, f in before.items() if f["mode"]}, original.LIVE_FORMS)
        self.assertEqual(sum(f["status"] == "Unavailable" for f in before.values()), 265)
        self.assertEqual({k for k,v in before.items() if v["needed_key"]}, set(original.KEYED))
        self.assertEqual(set(original.CARDS), set(original.PROVIDERS))

    @patch("fieldbook.providers.original_sources.read_page")
    @patch("fieldbook.providers.sources.fetch")
    def test_input(self, fetch, read):
        for name in set(original.PROVIDERS) - set(original.KEYS) - set(original.COLLECTIONS.values()):
            for sample in ("test@example.org", "https://site.example", "blog,another", "..", "a/b", "a b", "one#x"):
                with self.subTest(name=name, sample=sample), self.assertRaisesRegex(ValueError, "pgp_contact" if name=="ProtonKey" else "publisher"):
                    list(original.PROVIDERS[name](sample))
        fetch.assert_not_called()
        read.assert_not_called()

    @patch("fieldbook.providers.sources.fetch")
    def test_feed_identity(self, fetch):
        fetch.return_value = ElementTree.fromstring("<rss><channel><link>https://medium.com/@Medium?source=rss</link>"
                                                    "<title>Medium blog</title></channel></rss>")
        page = list(original.blog("Medium", "Medium"))[0]
        self.assertEqual(page["url"], "https://medium.com/@Medium")
        self.assertEqual(fetch.call_args.args[0], "https://medium.com/feed/@Medium")
        for name, platform in (("different", "Medium"), ("staff", "Tumblr")):
            with self.assertRaisesRegex(ValueError, "publication"):
                list(original.blog(name, platform))

    @patch("fieldbook.providers.public_catalogs.channel")
    @patch("fieldbook.providers.original_sources.read_page")
    def test_channel_metadata_after_head(self, read, channel):
        cid = "UC" + "A"*22
        html = ('<head></head><meta property="og:title" content="News">'
                '<link href="https://www.youtube.com/feeds/videos.xml?channel_id=' + cid + '">'
                '<meta property="og:url" content="https://www.youtube.com/channel/' + cid + '">')
        read.return_value = html
        channel.return_value = [{"title": "News update", "summary": "2026-01-01", "url": "https://www.youtube.com/watch?v=abc"}]
        item = list(original.youtube("YouTube"))[0]
        self.assertEqual(item["entries"][0]["published"], "2026-01-01")
        read.assert_called_once_with("https://www.youtube.com/YouTube")
        read.return_value = html.replace("/channel/UC", "/channel/UD")
        with self.assertRaisesRegex(ValueError, "publication"):
            list(original.youtube("YouTube"))
        channel.assert_called_once()

    @patch("fieldbook.providers.original_sources.read_page")
    def test_public_broadcast_only(self, read):
        title = '<div class="tgme_page_title">News</div><div class="tgme_page_extra">200 subscribers</div>'
        read.return_value = title.replace("subscribers", "members")
        with self.assertRaisesRegex(ValueError, "broadcast"):
            list(original.telegram("telegram", False))
        read.return_value = title
        self.assertEqual(list(original.telegram("telegram", False))[0]["title"], "News")
        with self.assertRaisesRegex(ValueError, "broadcast"):
            list(original.telegram("telegram", True))
        post = ('<div class="tgme_widget_message" data-post="telegram/1">'
                '<div class="tgme_widget_message_text">Bulletin</div></div>')
        read.return_value = title + post + post.replace("telegram/1", "other/4")
        item = list(original.telegram("telegram", True))[0]
        self.assertEqual([x["url"] for x in item["entries"]], ["https://t.me/telegram/1"])

    @patch("fieldbook.providers.original_sources.read_page")
    def test_telegram_transport(self, read):
        from urllib.error import HTTPError, URLError
        html = ('<div class="tgme_page_title">News</div><div class="tgme_page_extra">500 subscribers</div>'
                '<div class="tgme_widget_message" data-post="telegram/7">'
                '<div class="tgme_widget_message_text">Test</div><time datetime="2026-10-18T09:00:00Z"></time></div>')
        read.side_effect = [URLError(TimeoutError()), html]
        result = list(original.telegram("telegram", True))[0]
        self.assertEqual(read.call_count, 2)
        self.assertEqual(result["entries"][0]["published"], "2026-10-18T09:00:00+00:00")
        self.assertEqual(read.call_args.args[0], "https://t.me/s/telegram")
        for code in (302, 403, 429):
            read.reset_mock()
            read.side_effect = HTTPError("https://telegram.me/s/telegram", code, "", {"Location":"https://other.example/"}, None)
            with self.assertRaises(HTTPError):
                list(original.telegram("telegram", True))
            self.assertEqual(read.call_count, 1)

    @patch("fieldbook.providers.sources.fetch")
    def test_sender_confirmation_and_isolation(self, fetch):
        app = FastAPI()
        sources.install(app)
        endpoint = next(route.endpoint for route in app.routes if route.path == "/api/discover")
        for name in original.KEYS:
            with self.assertRaises(HTTPException) as ex:
                endpoint(sources.Query(text="sender@example.org", providers=[name]))
            self.assertEqual(ex.exception.status_code, 403)
        for providers in (["CleanTalk", "News"], ["MediumStories", "TumblrBlog"], ["EmailRep", "EmailRep"]):
            with self.assertRaises(HTTPException) as ex:
                endpoint(sources.Query(text="staff", providers=providers, confirmed=True))
            self.assertEqual(ex.exception.status_code, 422)
        fetch.assert_not_called()

    @patch("fieldbook.providers.sources.fetch")
    @patch("fieldbook.accounts.sender_keys.read", return_value="")
    def test_no_key(self, key, fetch):
        for name in original.KEYS:
            with self.assertRaisesRegex(ValueError, name):
                list(original.sender("sender@example.org", name))
        fetch.assert_not_called()

    @patch("fieldbook.providers.sources.fetch")
    @patch("fieldbook.accounts.sender_keys.read", return_value="dummy")
    def test_spam_contracts(self, key, fetch):
        test = "sender@example.org"
        hashed = "email_" + hashlib.sha256(test.encode()).hexdigest()
        fetch.return_value = {"data": {hashed: {"appears": 1, "spam_rate": "0.5", "frequency": 3, "exists": 1}}}
        clean = list(original.sender(test, "CleanTalk"))[0]
        self.assertEqual(fetch.call_args.args[1]["email"], hashed)
        self.assertNotIn(test, str(fetch.call_args))
        self.assertEqual(clean["metadata"]["Spam rate"], "50.0%")
        self.assertNotIn("exists", str(clean))
        fetch.return_value = {"email": test, "reputation": "low", "suspicious": False, "details": {"links": ["other"]}}
        rep = list(original.sender(test, "EmailRep"))[0]
        self.assertEqual(rep["metadata"], {"Reputation": "low", "Suspicious": "No"})
        self.assertNotIn("dummy", json.dumps([rep, clean]))
        self.assertNotIn("details", str(rep))
        fetch.return_value = {"data": "In progress"}
        for name in original.KEYS:
            with self.assertRaisesRegex(ValueError, "sender_response"):
                list(original.sender(test, name))
        with self.assertRaisesRegex(ValueError, "sender"):
            list(original.sender("one@example.org,two@example.org", "CleanTalk"))

    @patch("fieldbook.providers.sources.fetch")
    def test_public_creator_embed(self, fetch):
        url = "https://www.tiktok.com/@tiktoknewsroom"
        fetch.return_value = {"title": "Newsroom", "provider_name": "TikTok", "type": "rich",
                              "embed_type": "profile", "author_url": url, "author_name": "TikTok Newsroom",
                              "html": "<script>not_safe()</script>", "extra": "Unrelated field"}
        for pair in [("Communities", 28), ("Username", 21)]:
            handler = original.PROVIDERS[original.VERIFIED[pair]]
            result, = handler("@TikTokNewsroom")
            self.assertEqual(result["url"], url)
            self.assertEqual(result["metadata"]["Creator"], "TikTok Newsroom")
            self.assertNotIn("<script>", json.dumps(result))
            self.assertNotIn("Unrelated field", json.dumps(result))
            fetch.assert_called_with("https://www.tiktok.com/oembed", {"url": url}, timeout=14)
        for field, bad in [("author_url", url + "other"), ("provider_name", "invalid"),
                           ("embed_type", "video"), ("author_name", ""), ("title", None)]:
            with self.subTest(field=field), patch.dict(fetch.return_value, {field: bad}):
                with self.assertRaisesRegex(ValueError, "publication"):
                    list(original.tiktok_creator("tiktoknewsroom"))

    @patch("fieldbook.providers.sources.fetch")
    def test_creator_rejects_untrusted_input(self, fetch):
        for value in ["@name/other", "name..test", "a"*25, "one,two", "n@me", "one#x", "name.", "name?x"]:
            with self.assertRaisesRegex(ValueError, "publisher"):
                list(original.tiktok_creator(value))
        fetch.assert_not_called()

    def test_widgets_are_not_server_lookups(self):
        app = FastAPI()
        sources.install(app)
        query = next(route.endpoint for route in app.routes if route.path == "/api/discover")
        for name in original.EMBEDS.values():
            self.assertNotIn(name, sources.SOURCES)
            with self.assertRaises(HTTPException) as error:
                query(sources.Query(text="nasa", providers=[name]))
            self.assertEqual(error.exception.status_code, 422)

    @patch("fieldbook.accounts.contact_keys.read_key")
    def test_missing_key_pin_stays_local(self, read):
        from fieldbook.accounts import contact_keys
        with TemporaryDirectory() as temp, patch.object(contact_keys, "CONTACTS", Path(temp)/"contacts.json"):
            for q in ("test@example.org", "test@example.org&other=x", "a@b.org,c@d.org"):
                with self.assertRaisesRegex(ValueError, "pgp_contact"):
                    list(contact_keys.public_key(q))
            read.assert_not_called()
            contact_keys.CONTACTS.write_text(json.dumps({"test@example.org":"A"*40}))
            self.assertEqual(contact_keys.expected("test@example.org"), "a"*40)

    @patch("fieldbook.accounts.contact_keys.read_key")
    def test_invalid_public_key_is_rejected(self, read):
        from fieldbook.accounts import contact_keys
        read.return_value = "-----BEGIN PGP PUBLIC KEY BLOCK-----\nBad packet\n-----END PGP PUBLIC KEY BLOCK-----"
        with self.assertRaisesRegex(ValueError,"pgp_unverified"):
            list(contact_keys.public_key(contact_keys.EXAMPLE))

    @patch("fieldbook.providers.sources.build_opener")
    def test_private_and_mixed_armor_rejected(self, opener):
        from fieldbook.accounts import contact_keys
        response=opener.return_value.open.return_value.__enter__.return_value
        response.status=200
        response.headers.get_content_type.return_value="application/pgp-keys"
        for raw in (b"-----BEGIN PGP PRIVATE KEY BLOCK-----",
                    b"-----BEGIN PGP PUBLIC KEY BLOCK-----\n-----BEGIN PGP PRIVATE KEY BLOCK-----\n-----END PGP PUBLIC KEY BLOCK-----",
                    b"x"*65537):
            response.read.return_value=raw
            with self.assertRaises(ValueError):
                contact_keys.read_key(contact_keys.ENDPOINT+"security@proton.me")

    def test_key_storage(self):
        with TemporaryDirectory() as folder, patch.object(sender_keys, "FILE", Path(folder)), patch.dict(os.environ, {"EMAILREP_API_KEY": ""}):
            name = sender_keys.NAMES[0]
            self.assertEqual(sender_keys.read(name), "")
            sender_keys.store(name, "TEST_ONLY_do_not_use")
            self.assertEqual(sender_keys.read(name), "TEST_ONLY_do_not_use")
            self.assertNotIn(b"TEST_ONLY", sender_keys.location(name).read_bytes())
            with self.assertRaises(ValueError):
                sender_keys.store(name, "line\nbreak")
            with self.assertRaises(ValueError):
                sender_keys.read("../unrelated")



class ProviderVerificationTests(TestCase):
    def setUp(self):
        import sqlite3
        from contextlib import contextmanager
        from fieldbook.library import verification
        self.store = verification
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "checks.db"

        @contextmanager
        def connect():
            db = sqlite3.connect(path)
            try:
                with db:
                    yield db
            finally:
                db.close()

        self.connect = connect
        with connect() as db:
            verification.initialize(db)
        api = FastAPI()
        sources.install(api, on_result=lambda result: verification.record(connect, result))
        self.discover = next(r.endpoint for r in api.routes if r.path == "/api/discover")
        self.rates = patch.dict(sources.last, {}, clear=True)
        self.rates.start()
        self.addCleanup(self.rates.stop)

    def check(self, name, query, confirmed=False):
        sources.last.clear()
        return self.discover(sources.Query(text=query, providers=[name], confirmed=confirmed))[0]

    @patch("fieldbook.providers.original_sources.read_page")
    def test_channel_and_preview_are_independent(self, read):
        html = ('<div class="tgme_page_title">Daily news</div>'
                '<div class="tgme_page_extra">200 subscribers</div>')
        read.return_value = html
        self.assertTrue(self.check("TelegramChannel", "newsroom")["check_updated"])
        self.assertIn("error", self.check("TelegramPreview", "newsroom"))
        self.assertEqual(set(self.store.recent(self.connect)), {"TelegramChannel"})
        read.return_value = html + ('<div class="tgme_widget_message" data-post="newsroom/18">'
                                    '<div class="tgme_widget_message_text">Example</div></div>')
        self.check("TelegramPreview", "newsroom")
        saved = self.store.recent(self.connect)
        self.assertEqual(set(saved), {"TelegramChannel", "TelegramPreview"})
        template = {"forms":[dict(page="Communities", number=n, status="Unavailable") for n in (73, 74)]}
        current = self.store.apply(template, saved)
        self.assertEqual([r["option"] for r in current["forms"]], ["TelegramChannel","TelegramPreview"])
        self.assertTrue(all(f["status"]=="Unavailable" for f in template["forms"]))
        # Local input validation is not a provider failure.
        self.check("TelegramChannel", "bad url")
        self.assertEqual(self.store.recent(self.connect), saved)
        read.side_effect = TimeoutError()
        self.check("TelegramChannel", "newsroom")
        self.assertEqual(set(self.store.recent(self.connect)), {"TelegramPreview"})

    @patch("fieldbook.accounts.sender_keys.read", return_value="fixture")
    @patch("fieldbook.providers.sources.fetch")
    def test_sender_check_keeps_only_provider_and_time(self, fetch, key):
        name, address = "EmailRep", "example@example.org"
        fetch.return_value = {"email":address,"reputation":"medium","suspicious":False}
        with self.assertRaises(HTTPException):
            self.check(name, address)
        fetch.assert_not_called()
        self.assertFalse(self.store.recent(self.connect))
        with patch("fieldbook.library.verification.time.time", return_value=100000):
            self.check(name, address, True)
            with self.connect() as db:
                self.assertEqual(db.execute("SELECT * FROM provider_checks").fetchall(), [(name, 100000)])
            self.assertIn(name, self.store.recent(self.connect))
            key.return_value = ""
            self.assertFalse(self.store.recent(self.connect))
            key.return_value = "fixture"
            self.assertFalse(self.store.recent(self.connect))
            self.check(name, address, True)
        with patch("fieldbook.library.verification.time.time", return_value=186400):
            self.assertFalse(self.store.recent(self.connect))

    def test_unrelated_sources_and_partial_errors_do_not_promote(self):
        for name in ("News","CleanTalk"):
            result = dict(provider=name, rows=[dict(kind=name, title="example", retrieved="x")])
            if name=="CleanTalk":
                result["error"]="invalid data"
            self.store.record(self.connect, result)
        self.assertFalse(self.store.recent(self.connect))

    def test_portable_only_adds_verified_forms(self):
        from fieldbook.library import portable_catalog
        checks={"TelegramChannel":"2026-12-25T12:00:00+00:00"}
        data=self.store.apply(portable_catalog.build(set(), checks), checks)
        found=[x["option"] for x in data["forms"] if x["option"] in self.store.CONDITIONAL.values()]
        self.assertEqual(found, ["TelegramChannel"])
