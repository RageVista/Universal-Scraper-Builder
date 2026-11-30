import unittest
from copy import deepcopy
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import Stage
from universal_scraper_builder.core.integration_manifest import manifest_from_workflow, validate_manifest, dumps_manifest, loads_manifest
from universal_scraper_builder.core.integration_mapping import project_records

class IntegrationMappingTests(unittest.TestCase):
    def setUp(self):
        root = Stage("Directory", SiteConfig("Fixture", "https://example.org/",
            selectors={"name":"h2","link":{"selector":"a","value_type":"url"}}), id="root", workers=1)
        child = Stage("Details", SiteConfig("Fixture", "https://example.org/detail",
            selectors={"body":"p"}), id="child", source_stage="root", source_field="link", workers=1)
        self.manifest = manifest_from_workflow("Fixture", "example.org", [root, child])
        self.manifest["mapping"] = {"root":{"title":"name","reference_urls":"link"},
            "child":{"description":"body","reference_urls":"$page_url"}}
        self.report = {"status":"completed","stages":[
            {"id":"root","errors":[],"records":[
                {"id":"root:1","parent_id":None,"url":"https://example.org/","data":{"name":["One"],"link":["https://example.org/one"]}},
                {"id":"root:2","parent_id":None,"url":"https://example.org/","data":{"name":["Two"],"link":["https://example.org/two"]}}]},
            {"id":"child","errors":[],"records":[
                {"id":"child:1","parent_id":"root:2","url":"https://example.org/two","data":{"body":["Detail Two"]}}]}]}

    def test_roundtrip(self):
        self.assertEqual(loads_manifest(dumps_manifest(self.manifest)), self.manifest)

    def test_relationships(self):
        rows = project_records(self.manifest,self.report)
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[2]["parent_id"],"root:2")
        self.assertEqual(rows[2]["values"]["description"],"Detail Two")
        self.assertEqual(rows[2]["values"]["reference_urls"],["https://example.org/two"])

    def test_read_only(self):
        before = deepcopy((self.manifest,self.report))
        project_records(self.manifest,self.report)
        self.assertEqual((self.manifest,self.report),before)

    def test_scalar_ambiguity(self):
        self.report["stages"][0]["records"][0]["data"]["name"]=["One","Other"]
        row=project_records(self.manifest,self.report)[0]
        self.assertEqual(row["values"]["title"],"")
        self.assertTrue(row["warnings"])

    def test_invalid_url_and_duplicates(self):
        self.report["stages"][0]["records"][0]["data"]["link"]=["javascript:alert(1)","https://example.org/one","https://example.org/one"]
        row=project_records(self.manifest,self.report)[0]
        self.assertEqual(row["values"]["reference_urls"],["https://example.org/one"])
        self.assertTrue(row["warnings"])

    def test_missing_value(self):
        self.report["stages"][0]["records"][0]["data"].pop("name")
        self.assertTrue(project_records(self.manifest,self.report)[0]["warnings"])

    def test_unknown_source(self):
        self.manifest["mapping"]["root"]["title"]="absent"
        with self.assertRaises(ValueError):
            validate_manifest(self.manifest)

    def test_type_mismatch(self):
        self.manifest["mapping"]["root"]["reference_urls"]="name"
        with self.assertRaises(ValueError):
            validate_manifest(self.manifest)

    def test_bad_parent(self):
        self.report["stages"][1]["records"][0]["parent_id"]="missing"
        with self.assertRaises(ValueError):
            project_records(self.manifest,self.report)

    def test_wrong_report(self):
        self.report["stages"][1]["id"]="other"
        with self.assertRaises(ValueError):
            project_records(self.manifest,self.report)

    def test_stopped_report(self):
        self.report["status"]="stopped"
        with self.assertRaises(ValueError):
            project_records(self.manifest,self.report)

    def test_empty_mapping(self):
        self.manifest["mapping"]={}
        with self.assertRaises(ValueError):
            project_records(self.manifest,self.report)
