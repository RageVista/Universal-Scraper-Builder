import unittest
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import snapshot, validate_stages

class WorkflowTests(unittest.TestCase):
    def test_independent_snapshots(self):
        c = SiteConfig("Test", "https://example.org", selectors={"url": {"selector": "a", "value_type": "url"}})
        a = snapshot(c, "Directory")
        b = snapshot(c, "Detail")
        b.config.selectors["url"]["selector"] = "b"
        self.assertEqual(a.config.selectors["url"]["selector"], "a")
        self.assertNotEqual(a.id, b.id)

    def test_stage_dependency(self):
        a = snapshot(SiteConfig("Test", "https://example.org", selectors={"url": {"selector": "a", "value_type": "url"}}), "Directory")
        b = snapshot(SiteConfig("Test", "https://example.org/detail"), "Detail")
        b.source_stage, b.source_field = a.id, "url"
        self.assertEqual(validate_stages([a,b]), [])
        self.assertTrue(validate_stages([b,a]))
        a.enabled = False
        self.assertTrue(validate_stages([a,b]))

    def test_url_fields(self):
        from universal_scraper_builder.core.workflow import url_fields
        rules = {"name":{"selector":"h1","value_type":"text"},
                 "detail":{"selector":"a","value_type":"url"},
                 "profile_urls":"a.profile",
                 "next_page":{"selector":"a.next","value_type":"url"},
                 "blank":{"selector":"","value_type":"url"},
                 "ambiguous":{"selector":"a","attribute":"href"}}
        self.assertEqual(url_fields(rules), ["detail", "profile_urls"])
