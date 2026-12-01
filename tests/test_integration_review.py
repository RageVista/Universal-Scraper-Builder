import unittest
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import Stage
from universal_scraper_builder.core.integration_manifest import manifest_from_workflow
from universal_scraper_builder.core.integration_package import build_package
from universal_scraper_builder.core.integration_review import review_draft

class IntegrationReviewTests(unittest.TestCase):
    def setUp(self):
        stage=Stage("Catalogue",SiteConfig("Fixture","https://example.org/",
            selectors={"name":"h2","link":{"selector":"a","value_type":"url"}}),id="root",workers=1)
        data=manifest_from_workflow("Fixture","example.org",[stage])
        data["mapping"]={"root":{"title":"name","reference_urls":"link"}}
        report={"status":"completed","stages":[{"id":"root","errors":[],"records":[
            {"id":"root:1","parent_id":None,"url":"https://example.org/",
             "data":{"name":["Example"],"link":["https://example.org/item"]}}]}]}
        self.raw=build_package(data,report,provenance_matches=True)

    def test_unknown_inventory(self):
        r=review_draft(self.raw)
        self.assertEqual(r["conflict_status"],"not_checked")
        self.assertEqual(r["consumer_compatibility"],"not_checked")

    def test_disabled_always(self):
        r=review_draft(self.raw,[])
        self.assertEqual(r["registration_preview"],{"state":"review_only","enabled":False,
            "registered":False,"execution_allowed":False})

    def test_exact_domain(self):
        r=review_draft(self.raw,[{"name":"Other","domain":"EXAMPLE.ORG."}])
        self.assertEqual(r["conflicts"][0]["reasons"],["same domain"])

    def test_subdomain(self):
        r=review_draft(self.raw,[{"name":"Other","domain":"catalogue.example.org"}])
        self.assertEqual(r["conflict_status"],"conflict")

    def test_unrelated(self):
        r=review_draft(self.raw,[{"name":"Other","domain":"notexample.org"}])
        self.assertEqual(r["conflict_status"],"no_conflicts_in_supplied_inventory")

    def test_name(self):
        r=review_draft(self.raw,[{"name":" fixture ","domain":"example.net"}])
        self.assertEqual(r["conflicts"][0]["reasons"],["same name"])

    def test_invalid_inventory(self):
        with self.assertRaises(ValueError):
            review_draft(self.raw,[{"name":"Other","domain":"https://example.org"}])

    def test_invalid_package(self):
        with self.assertRaises(ValueError):
            review_draft(b"invalid")

    def test_no_authentication_claim(self):
        self.assertEqual(review_draft(self.raw)["authenticity"],"not_verified")

    def test_deterministic(self):
        self.assertEqual(review_draft(self.raw),review_draft(self.raw))
