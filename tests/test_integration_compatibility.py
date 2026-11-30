import unittest
from copy import deepcopy
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import Stage
from universal_scraper_builder.core.integration_manifest import manifest_from_workflow
from universal_scraper_builder.core.integration_compatibility import assess_compatibility, format_assessment

class IntegrationCompatibilityTests(unittest.TestCase):
    def setUp(self):
        root = Stage("Catalogue", SiteConfig("Fixture", "https://example.org/",
            selectors={"name":"h2","link":{"selector":"a","value_type":"url"},
                       "description":"p"}), id="root", workers=1)
        self.manifest = manifest_from_workflow("Fixture", "example.org", [root])
        self.manifest["mapping"] = {"root":{"title":"name","reference_urls":"link","description":"description"}}
        self.report = {"status":"completed","stages":[{"id":"root","errors":[],"records":[
            {"id":"root:1","parent_id":None,"url":"https://example.org/",
             "data":{"name":["One"],"link":["https://example.org/one"],"description":["Text"]}}]}]}

    def assess(self):
        return assess_compatibility(self.manifest,self.report,provenance_matches=True)

    def test_valid(self):
        result=self.assess()
        self.assertTrue(result["draft_ready"])
        self.assertEqual(result["counts"]["error"],0)

    def test_missing_report(self):
        result=assess_compatibility(self.manifest)
        self.assertFalse(result["draft_ready"])
        self.assertEqual(result["counts"]["not_checked"],1)

    def test_stale_report(self):
        self.assertFalse(assess_compatibility(self.manifest,self.report)["draft_ready"])

    def test_bad_version(self):
        self.manifest["schema_version"]=2
        self.assertFalse(self.assess()["draft_ready"])

    def test_invalid_selector(self):
        self.manifest["workflow"]["stages"][0]["config"]["selectors"]["name"]="["
        self.assertFalse(self.assess()["draft_ready"])

    def test_missing_mapping(self):
        del self.manifest["mapping"]["root"]["title"]
        self.assertFalse(self.assess()["draft_ready"])

    def test_missing_title(self):
        self.report["stages"][0]["records"][0]["data"]["name"]=[]
        self.assertFalse(self.assess()["draft_ready"])

    def test_invalid_reference(self):
        self.report["stages"][0]["records"][0]["data"]["link"].append("javascript:bad")
        self.assertFalse(self.assess()["draft_ready"])

    def test_optional_missing(self):
        self.report["stages"][0]["records"][0]["data"]["description"]=[]
        result=self.assess()
        self.assertTrue(result["draft_ready"])
        self.assertGreater(result["counts"]["warning"],0)

    def test_empty_report(self):
        self.report["stages"][0]["records"]=[]
        self.assertFalse(self.assess()["draft_ready"])

    def test_bad_relationship(self):
        self.report["stages"][0]["records"][0]["parent_id"]="wrong"
        self.assertFalse(self.assess()["draft_ready"])

    def test_read_only_and_format(self):
        before=deepcopy((self.manifest,self.report))
        self.assertIn("Offline evidence only",format_assessment(self.assess()))
        self.assertEqual(before,(self.manifest,self.report))
