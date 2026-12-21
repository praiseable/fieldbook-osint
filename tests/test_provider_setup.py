"""No network, real provider keys, or user settings are required."""
from contextlib import ExitStack, redirect_stdout
import csv
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fieldbook.library import collection
from fieldbook.accounts import provider_keys as vault
from fieldbook.accounts import provider_setup as setup
from fieldbook.monitoring import social
from fieldbook.providers import zip_access as library


class SetupTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.temp = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.object(vault, "ROOT", self.temp))
        stack.enter_context(patch.object(social, "ROOT", self.temp))
        env = stack.enter_context(patch.dict(os.environ))
        for field in {k for key in library.FORMS.values() for k in library.requirements(key).split(", ")}:
            env.pop(field, None)
        self.secret = "fake-test-secret-never-send"

    def test_mapping(self):
        self.assertEqual(len(library.FORMS),64)
        self.check_groups()

    def check_groups(self):
        self.assertEqual(len(setup.ROUTES),14)
        self.assertEqual(len(setup.ROUTES["serpapi"]),25)
        for group, pairs in setup.ROUTES.items():
            self.assertTrue(pairs)
            for pair,key in pairs:
                self.assertEqual(library.requirements(key).split(", "),list(setup.credentials(group)))
        self.assertEqual(set(),library.ready())

    @unittest.skipUnless(Path("phase1/private/access-465.csv").is_file(),"Local archive audit required")
    def test_reference_mapping(self):
        rows = []
        with Path("phase1/private/access-465.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if row["outcome"] == "Connector awaiting access":
                    rows.append(row)
        self.assertEqual(64, len(rows))
        self.assertEqual(library.FORMS, {(r["page"],int(r["number"])):r["provider_key"] for r in rows})

    def test_protection_and_runtime(self):
        setup.save("serpapi", {"SERPAPI_KEY":self.secret})
        self.assertNotIn(self.secret.encode(), vault.location("serpapi").read_bytes())
        self.assertEqual(vault.read("SERPAPI_KEY"),self.secret)
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(setup.status(True),25)
        self.assertNotIn(self.secret, out.getvalue())
        forms = library.catalog(collection.index())["forms"]
        self.assertNotIn(self.secret, json.dumps(forms))
        enabled=library.ready()
        self.assertEqual(sum(x["option"] in enabled for x in forms if x["status"]=="Provider"),25)
        with patch.dict(os.environ, {"SERPAPI_KEY":"env-demo"}):
            self.assertEqual(vault.read("SERPAPI_KEY"),"env-demo")
        vault.location("youtube").write_bytes(vault.location("serpapi").read_bytes())
        self.assertFalse(vault.read("YOUTUBE_API_KEY"))
        setup.remove("serpapi")
        self.assertFalse(library.ready())

    def test_atomic_store(self):
        for values in ({"GOOGLE_SEARCH_CX":"example"}, {"UNKNOWN":"123"}):
            with self.assertRaises(ValueError):
                setup.save("google",values)
        with self.assertRaises(ValueError):
            vault.location("../../outside")
        with self.assertRaises(ValueError):
            setup.save("youtube", {"YOUTUBE_API_KEY":"abc\nxyz"})
        self.assertFalse(list(self.temp.iterdir()))
        setup.save("youtube", {"YOUTUBE_API_KEY":self.secret})
        with patch("fieldbook.accounts.provider_keys.dpapi", side_effect=OSError):
            with self.assertRaises(OSError):
                setup.save("youtube", {"YOUTUBE_API_KEY":"another"})
        self.assertEqual(vault.read("YOUTUBE_API_KEY"),self.secret)

    @patch("fieldbook.providers.sources.fetch")
    def test_non_live_states(self, fetch):
        self.assertIn("Deferred", setup.sample("x",lambda _:True))
        self.assertIn("Missing", setup.sample("serpapi",lambda _:True))
        setup.save("serpapi", {"SERPAPI_KEY":self.secret})
        self.assertIn("Skipped", setup.sample("serpapi",lambda _:False))
        fetch.assert_not_called()
        for plan in ({"plan_monthly_price":5,"plan_searches_left":90,"plan_id":"paid"},
                     {"plan_monthly_price":0,"plan_searches_left":0,"plan_id":"free"}, {}):
            fetch.return_value = plan
            self.assertIn("Search skipped",setup.sample("serpapi",lambda _:True))
        self.assertEqual(fetch.call_count,3)
        self.assertTrue(all(c.args[0].endswith("/account.json") for c in fetch.call_args_list))

    @patch("fieldbook.providers.sources.search_one")
    @patch("fieldbook.providers.sources.fetch")
    def test_test_is_one_form(self, fetch, run):
        setup.save("serpapi", {"SERPAPI_KEY":self.secret})
        fetch.return_value = {"plan_monthly_price":0,"plan_searches_left":9,"plan_id":"free","api_key":self.secret}
        run.return_value = {"rows":[dict(title=self.secret,url="https://example.org",retrieved="2026-01-01")]}
        result = setup.sample("serpapi",lambda _:True)
        self.assertIn("Search 2 only",result)
        self.assertNotIn(self.secret,result)
        run.assert_called_once_with("ViaGoogle","climate")
        for bad in ({"rows":[]},{"rows":[],"error":"Provider returned HTTP 401"},{"rows":[{}]}):
            run.return_value=bad
            self.assertNotIn("Live result verified",setup.sample("serpapi",lambda _:True))

    def test_monitor_reuses_settings(self):
        setup.save("reddit",{k:"example" for k in setup.credentials("reddit")})
        enabled=library.ready()
        self.assertEqual(sum(k in enabled for k in library.FORMS.values()),7)
        self.assertTrue(social.catalog()["reddit"]["configured"])
        setup.remove("reddit")
        self.assertFalse(library.ready())

    def test_optional_collection(self):
        with patch.object(collection,"PRIVATE",self.temp/"absent"):
            self.assertEqual(collection.index.__wrapped__(),dict(forms=[],pages=[],media=[]))

    @patch("fieldbook.providers.sources.fetch")
    def test_muckrock_v2(self, fetch):
        fetch.return_value={"results":[{"title":"Climate","absolute_url":"/foi/example/"}]}
        row, = library.muckrock("climate",self.secret)
        self.assertEqual(row["url"],"https://www.muckrock.com/foi/example/")
        fetch.assert_called_once_with("https://www.muckrock.com/api_v2/requests/",
                                      {"search":"climate"},bearer=self.secret,timeout=15)

