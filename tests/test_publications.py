import json
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree

from fieldbook.library import collection
from unittest import skipUnless
from fieldbook.providers import live_results
from fieldbook.providers import mail_policy
from fieldbook.providers import original_sources
from fieldbook.providers import publication_reader as reader
from fieldbook.providers import sources


class PublicationTests(TestCase):
    @skipUnless(collection.PRIVATE.is_dir() and (collection.ROOT/"inventory.js").is_file(),"Licensed collection required")
    def test_archive_baseline(self):
        old = [f for f in collection.index()["forms"] if f["last_review"] == "Unavailable"]
        self.assertEqual(len(old), 281)
        self.assertEqual(sum(f["original"] == "Browser links" for f in old), 276)
        self.assertEqual({(f["page"], f["number"]): f["related"] for f in old if f["related"]},
                         {k: v for k, v in live_results.RELATED.items() if k not in original_sources.VERIFIED})
        self.assertTrue(all(not f["mode"] for f in old if f["related"]))
        self.assertEqual(set(live_results.RELATED.values()), set(reader.PROVIDERS) | {"MailPolicy"})
        self.assertEqual(set(live_results.CARDS), set(live_results.PROVIDERS))

    @patch("fieldbook.providers.sources.build_opener")
    @patch("fieldbook.providers.sources.fetch")
    def test_no_untrusted_requests(self, fetch, opener):
        for key, handler in reader.PROVIDERS.items():
            example = reader.CARDS[key][2]
            for q in ("name", "https://localhost/", example + "#id", example + "?secret=1",
                      example.replace("https://", "http://"), example.replace("://", "://user@")):
                with self.subTest(key=key, query=q), self.assertRaisesRegex(ValueError, "content_url"):
                    list(handler(q))
        for host in ("www.tumblr.com", "staff.tumblr.com.example", "staff.tumblr.com:8000", "api.tumblr.com"):
            with self.assertRaises(ValueError):
                list(reader.tumblr("https://" + host))
        fetch.assert_not_called()
        opener.assert_not_called()

    @patch("fieldbook.providers.sources.fetch")
    def test_feed(self, fetch):
        def item(link):
            return ("<item><link>" + link + "</link><pubDate>Tue, 01 Jan 2019 12:00:00 +0400</pubDate>"
                    "<description><![CDATA[<script>alert(1)</script><p>Title &amp; detail</p>]]></description></item>")
        link = "https://staff.tumblr.com/post/123"
        other = ("https://bad.example/post/123", "https://staff.tumblr.com@evil.example/", "javascript:alert(0)")
        data = "".join(item(x) for x in (*other, link, link))
        fetch.return_value = ElementTree.fromstring("<rss><channel>" + data + "</channel></rss>")
        records = list(reader.tumblr(reader.CARDS["TumblrFeed"][2]))
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["url"], link)
        self.assertEqual(records[0]["published"], "2019-01-01T08:00:00+00:00")
        self.assertEqual(records[0]["title"], "Title & detail")
        self.assertEqual(fetch.call_count, 1)

    @patch("fieldbook.providers.sources.fetch")
    def test_empty_feed(self, fetch):
        fetch.return_value = ElementTree.fromstring("<html/>")
        with self.assertRaisesRegex(ValueError, "content_missing"):
            list(reader.medium(reader.CARDS["MediumFeed"][2]))

    @patch("fieldbook.providers.sources.fetch")
    def test_projection(self, fetch):
        url = reader.CARDS["XPost"][2]
        fetch.return_value = {"url": url, "html": "<p>Hello <b>world</b></p>by USER<script>active()</script>"}
        self.assertEqual(list(reader.x_post(url))[0]["title"], "Hello world")
        fetch.return_value = {"url": url, "html": "<blockquote></blockquote>"}
        with self.assertRaisesRegex(ValueError, "content_missing"):
            list(reader.x_post(url))
        url = reader.CARDS["MastodonPost"][2]
        fetch.return_value = {"url": url, "visibility": "private", "id": url.split("/")[-1],
                              "created_at": "2025-01-02", "content": "news", "account": {"id": "private details"}}
        with self.assertRaisesRegex(ValueError, "content_missing"):
            list(reader.mastodon(url))
        fetch.return_value["visibility"] = "public"
        self.assertNotIn("private details", json.dumps(list(reader.mastodon(url))))
        fetch.return_value["url"] += "1"
        with self.assertRaisesRegex(ValueError, "content_mismatch"):
            list(reader.mastodon(url))

    @patch("fieldbook.providers.sources.fetch")
    def test_flickr_and_story(self, fetch):
        fetch.return_value = {"type": "photo", "title": "Test photo", "url": "https://live.staticflickr.com/1/22_a.jpg",
                              "width": "800", "height": "300", "html": "script", "author_name": "private"}
        with self.assertRaisesRegex(ValueError, "content_mismatch"):
            list(reader.flickr(reader.CARDS["FlickrPhoto"][2]))
        item = list(reader.flickr("https://www.flickr.com/photos/news/22/"))[0]
        self.assertNotIn("private", json.dumps(item))
        self.assertNotIn("script", json.dumps(item))
        fetch.return_value = {"id": 8863, "type": "comment", "by": "private"}
        url = reader.CARDS["HNStory"][2]
        with self.assertRaisesRegex(ValueError, "content_missing"):
            list(reader.hacker_news(url))
        fetch.return_value.update(type="story", title="A story", time=1700000000, score=19)
        item = list(reader.hacker_news(url))[0]
        self.assertEqual(item["metadata"]["Points"], 19)
        self.assertNotIn("private", json.dumps(item))

    @patch("fieldbook.providers.public_catalogs.channel")
    @patch("fieldbook.providers.sources.build_opener")
    def test_youtube(self, opener, channel):
        cid = "UC" + "A"*22
        page = opener.return_value.open.return_value.__enter__.return_value
        page.read.return_value = ('href="https://www.youtube.com/feeds/videos.xml?channel_id='+cid+'"').encode()
        channel.return_value = [{"title": "Launch", "url": "https://www.youtube.com/watch?v=AAAAAAAAAAA", "summary": "2025"}]
        self.assertEqual(list(reader.youtube(reader.CARDS["TubeFeed"][2]))[0]["title"], "Launch")
        channel.assert_called_once_with(cid)
        page.read.assert_called_once_with(2_000_000)
        page.read.return_value = b'href="https://untrusted.example/"'
        with self.assertRaisesRegex(ValueError, "content_missing"):
            list(reader.youtube(reader.CARDS["TubeFeed"][2]))

    @patch("fieldbook.providers.sources.fetch")
    def test_mail(self, fetch):
        for q in ["alice@example.org", "https://example.org", "192.0.2.1", "private.local", "example.org:80"]:
            with self.assertRaises(ValueError):
                list(mail_policy.check(q))
        fetch.assert_not_called()

        def txt(name, *data):
            return {"Question": [{"type": 16, "name": name}], "Status": 0,
                    "Answer": [{"type": 16, "name": name, "data": text} for text in data]}
        spf = txt("example.org", "v=spf1 -all", "unrelated")
        dmarc = txt("_dmarc.example.org", "v=DMARC1; p=reject; rua=mailto:private@example.org")
        fetch.side_effect = [spf, dmarc]
        item = list(mail_policy.check("example.org"))[0]
        self.assertEqual(item["metadata"], {"SPF": "Contains -all", "DMARC": "p=reject"})
        self.assertNotIn("private", json.dumps(item))
        fetch.side_effect = [TimeoutError(), dmarc]
        self.assertEqual(list(mail_policy.check("example.org"))[0]["metadata"]["SPF"], "Unavailable")
        fetch.side_effect = [TimeoutError(), {"Status": 2}]
        with self.assertRaisesRegex(ValueError, "mail_response"):
            list(mail_policy.check("example.org"))

