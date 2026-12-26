"""Offline acceptance tests for the shareable catalog."""
import json
import unittest
from unittest.mock import patch

from fieldbook.library import portable_catalog
from fieldbook.providers import sources
from fieldbook.providers import zip_access


class StandaloneTests(unittest.TestCase):
    def test_unauthenticated(self):
        with patch("fieldbook.providers.zip_access.ready",return_value=set()):
            data=zip_access.catalog(dict(forms=[],pages=[],media=[]))
        self.assertTrue(data["portable"])
        self.assertEqual(data["media"],[])
        rows=data["forms"]
        self.assertEqual(len(rows),50)
        self.assertFalse(set(zip_access.PROVIDERS).intersection(f["option"] for f in rows))
        self.assertTrue(any(f["page"]=="Search" for f in rows))
        radio=[f for f in rows if f["mode"]=="media"]
        self.assertEqual([(f["page"],f["number"],f["option"]) for f in radio],[("Radio",6,"KiwiSDR")])
        self.assertTrue(all(f["option"] in sources.SOURCES for f in rows if f["mode"]!="media"))

    def test_individual_gates(self):
        for key in zip_access.PROVIDERS:
            data=portable_catalog.build({key})
            gated={(f["page"],f["number"]) for f in data["forms"] if f["option"] in zip_access.PROVIDERS}
            self.assertEqual(gated,{p for p,v in zip_access.FORMS.items() if v==key})
            self.assertEqual(len(data["forms"]),50+len(gated))
            json.dumps(data)

    def test_unique_when_configured(self):
        forms=portable_catalog.build(set(zip_access.PROVIDERS))["forms"]
        self.assertEqual(len(forms),114)
        self.assertEqual(len({(f["page"],f["number"]) for f in forms}),114)
        self.assertTrue(all(f["mode"]=="search" and f["option"] in sources.SOURCES for f in forms if f["option"]!="KiwiSDR"))

