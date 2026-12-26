"""Offline checks for the ZIP launcher, status counts and public source contracts."""
from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from fieldbook import access
from fieldbook.library import collection
from unittest import skipUnless
from fieldbook.providers import original_sources as original


class ZipTests(TestCase):
    @patch("fieldbook.access.webbrowser.open")
    @patch("fieldbook.access.code_for", return_value="PAIRING_TEST")
    def test_launchers(self, code, browser):
        for view, suffix in ((None, "/"), ("tools", "/?library=Search"), ("library", "/?library=Search"), ("monitor", "/monitor")):
            access.launch(show=False, **({"view":view} if view else {}))
            browser.assert_called_with("http://127.0.0.1:8765" + suffix + "#pair=PAIRING_TEST")

    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_counts(self):
        forms = collection.index()["forms"]
        self.assertEqual(len(forms), 746)
        pending = Counter(f["outcome"] for f in forms if not f["mode"])
        self.assertEqual(pending, {"Excluded":255, "Provider access":5, "Connection failed":2,
                                   "Key required":2, "Unsupported service":1})
        radio=next(f for f in forms if f["page"]=="Radio" and f["number"]==6)
        self.assertEqual((radio["mode"],radio["option"],radio["inside"]),("media","KiwiSDR",True))
        for f in forms:
            self.assertEqual(not f["mode"], f["status"]=="Unavailable")
        for k, v in {**original.COLLECTIONS, **original.VERIFIED}.items():
            item = next(f for f in forms if (f["page"], f["number"])==k)
            self.assertEqual((item["status"],item["mode"],item["option"],item["live"],item["inside"]),
                             ("Provider","search",v,v,True))

    @patch("fieldbook.providers.sources.fetch")
    def test_author(self, fetch):
        fetch.return_value = {"id":"demo","karma":10,"created":1234567890,"about":"private-test","submitted":[333]}
        rows = list(original.hn_author("demo"))
        self.assertEqual(rows[0]["metadata"], {"Joined (UTC)":"2009-02-13","Karma":10})
        self.assertNotIn("private-test", str(rows))
        self.assertNotIn("submitted", str(rows))
        with self.assertRaises(ValueError):
            list(original.hn_author("different"))
        fetch.return_value = None
        self.assertFalse(list(original.hn_author("demo")))

    @patch("fieldbook.providers.sources.fetch")
    def test_directory(self, fetch):
        account = {"acct":"test@public.example","discoverable":True,"display_name":"Test","note":"ignored"}
        fetch.return_value = {"accounts":[account,dict(account,discoverable=False),
                                          dict(account,suspended=True),dict(account,acct="bad/../")]}
        rows = list(original.mastodon_directory("@Test"))
        self.assertFalse("ignored" in str(rows))
        self.assertEqual([x["url"] for x in rows],["https://mastodon.social/@test@public.example"])
        self.assertEqual(fetch.call_args.args[1]["resolve"], "false")
        self.assertFalse(list(original.mastodon_directory("different")))

    @patch("fieldbook.providers.sources.fetch")
    def test_tag(self, fetch):
        post = {"visibility":"public","id":"123","content":"<p>clean</p>","tags":[{"name":"demo"}]}
        fetch.return_value = [post,dict(post,sensitive=True),dict(post,spoiler_text="warning"),
                              dict(post,visibility="private"),dict(post,tags=[]),dict(post,id="bad")]
        rows = list(original.mastodon_tag("#Demo"))
        self.assertEqual([r["title"] for r in rows],["clean"])
        self.assertTrue(fetch.call_args.args[0].endswith("/tag/Demo"))
        with self.assertRaises(ValueError):
            list(original.mastodon_tag("x/y"))

    @patch("fieldbook.providers.sources.fetch")
    def test_collections(self, fetch):
        for key, name in (("MoviesCollection","movies"),("CommunityMovies","opensource_movies")):
            search = original.PROVIDERS[key]
            doc = {"identifier":"film","mediatype":"movies","collection":[name],"title":"Film"}
            fetch.return_value = {"response":{"docs":[doc,dict(doc,collection=["elsewhere"]),
                                         dict(doc,mediatype="audio"),dict(doc,identifier="../admin")]}}
            self.assertEqual([r["url"] for r in search("news reel")],["https://archive.org/details/film"])
            self.assertIn("collection:"+name+" AND", fetch.call_args.args[1]["q"])
            with self.assertRaisesRegex(ValueError, "topic"):
                list(search('news") OR ("other'))
            with self.assertRaises(ValueError):
                list(search("https://site.example"))

