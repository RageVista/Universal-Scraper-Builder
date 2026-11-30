import unittest
from copy import deepcopy
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import Stage
from universal_scraper_builder.core.integration_manifest import (
    manifest_from_workflow, validate_manifest, dumps_manifest, loads_manifest)

class IntegrationManifestTests(unittest.TestCase):
    def setUp(self):
        self.root=Stage("Catalogue",SiteConfig("Fixture","https://example.org/catalogue",
            selectors={"name":"h2","detail":{"selector":"a","attribute":"href","value_type":"url"}}),
            id="root",workers=1)
        self.child=Stage("Details",SiteConfig("Fixture","https://example.org/detail",
            selectors={"description":"p"}),id="child",source_stage="root",source_field="detail",workers=1)
        self.data=manifest_from_workflow("Fixture","example.org",[self.root,self.child])

    def test_roundtrip(self):
        self.assertEqual(loads_manifest(dumps_manifest(self.data)),self.data)

    def test_source_unchanged(self):
        copy=deepcopy(self.root)
        self.data["workflow"]["stages"][0]["config"]["selectors"]["name"]="h3"
        self.assertEqual(self.root,copy)

    def test_version(self):
        for version in (2,True,"1"):
            with self.subTest(version=version):
                self.data["schema_version"]=version
                with self.assertRaises(ValueError):
                    validate_manifest(self.data)

    def test_unknown_field(self):
        self.data["unexpected"]=True
        with self.assertRaises(ValueError):
            validate_manifest(self.data)

    def test_domain(self):
        for url in ("https://example.org.evil.com/x","https://user@example.org/x",
                    "https://example.org/x?token=secret","http://127.0.0.1/x"):
            with self.subTest(url=url):
                self.data["workflow"]["stages"][0]["config"]["start_url"]=url
                with self.assertRaises(ValueError):
                    validate_manifest(self.data)

    def test_parent(self):
        self.data["workflow"]["stages"][1]["source_stage"]="missing"
        with self.assertRaises(ValueError):
            validate_manifest(self.data)

    def test_custom_code(self):
        self.root.config.selectors["name"]={"selector":"h2","transformations":[{"op":"custom_python","code":"pass"}]}
        with self.assertRaises(ValueError):
            manifest_from_workflow("Fixture","example.org",[self.root])

    def test_browser(self):
        self.root.config.fetch_mode="selenium"
        with self.assertRaises(ValueError):
            manifest_from_workflow("Fixture","example.org",[self.root])

    def test_budget(self):
        self.data["limits"]["max_requests"]=1
        with self.assertRaises(ValueError):
            validate_manifest(self.data)

    def test_duplicate_json(self):
        with self.assertRaises(ValueError):
            loads_manifest('{"schema_version":1,"schema_version":1}')

    def test_disabled_stage(self):
        self.child.enabled=False
        data=manifest_from_workflow("Fixture","example.org",[self.root,self.child])
        self.assertEqual(len(data["workflow"]["stages"]),1)

    def test_download_capability(self):
        self.data["capabilities"]["downloads"]=True
        with self.assertRaises(ValueError):
            validate_manifest(self.data)
