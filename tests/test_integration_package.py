import io
import json
import unittest
import zipfile
import hashlib
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import Stage
from universal_scraper_builder.core.integration_manifest import manifest_from_workflow
from universal_scraper_builder.core.integration_package import build_package, inspect_package, MAX_ARCHIVE_BYTES

class IntegrationPackageTests(unittest.TestCase):
    def setUp(self):
        root = Stage("Catalogue", SiteConfig("Fixture","https://example.org/",
            selectors={"name":"h2","link":{"selector":"a","value_type":"url"}}), id="root",workers=1)
        self.data = manifest_from_workflow("Fixture","example.org",[root])
        self.data["mapping"] = {"root":{"title":"name","reference_urls":"link"}}
        self.report = {"status":"completed","stages":[{"id":"root","errors":[],"records":[
            {"id":"root:1","parent_id":None,"url":"https://example.org/",
             "data":{"name":["PRIVATE SAMPLE VALUE"],"link":["https://example.org/one"]}}]}]}

    def build(self):
        return build_package(self.data,self.report,provenance_matches=True)

    def members(self):
        with zipfile.ZipFile(io.BytesIO(self.build())) as archive:
            return {name:archive.read(name) for name in archive.namelist()}

    def archive(self, members):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as archive:
            for name,raw in members.items():
                archive.writestr(name,raw)
        return stream.getvalue()

    def rehash(self, members):
        members["checksums.json"]=json.dumps({k:hashlib.sha256(v).hexdigest()
            for k,v in members.items() if k!="checksums.json"}).encode()

    def test_roundtrip(self):
        result=inspect_package(self.build())
        self.assertEqual(result["manifest"],self.data)
        self.assertEqual(result["integrity"],"verified")
        self.assertEqual(result["authenticity"],"not_verified")

    def test_deterministic(self):
        self.assertEqual(self.build(),self.build())

    def test_no_raw_records(self):
        self.assertNotIn(b"PRIVATE SAMPLE VALUE",self.build())

    def test_missing_provenance(self):
        with self.assertRaises(ValueError):
            build_package(self.data,self.report)

    def test_missing_mapping(self):
        self.data["mapping"]={}
        with self.assertRaises(ValueError):
            self.build()

    def test_tampering(self):
        members=self.members()
        members["manifest.json"]+=b" "
        with self.assertRaises(ValueError):
            inspect_package(self.archive(members))

    def test_unexpected_file(self):
        members=self.members()
        members["../outside.py"]=b"pass"
        with self.assertRaises(ValueError):
            inspect_package(self.archive(members))

    def test_missing_file(self):
        members=self.members()
        del members["README.md"]
        with self.assertRaises(ValueError):
            inspect_package(self.archive(members))

    def test_version(self):
        members=self.members()
        info=json.loads(members["package_info.json"])
        info["package_version"]=2
        members["package_info.json"]=json.dumps(info).encode()
        self.rehash(members)
        with self.assertRaises(ValueError):
            inspect_package(self.archive(members))

    def test_forged_static_claim(self):
        members=self.members()
        data=json.loads(members["manifest.json"])
        data["mapping"]={}
        members["manifest.json"]=json.dumps(data).encode()
        self.rehash(members)
        with self.assertRaises(ValueError):
            inspect_package(self.archive(members))

    def test_bad_archive(self):
        with self.assertRaises(ValueError):
            inspect_package(b"not a zip")

    def test_size_limit(self):
        with self.assertRaises(ValueError):
            inspect_package(b"x"*(MAX_ARCHIVE_BYTES+1))
