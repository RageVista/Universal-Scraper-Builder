import importlib.util
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
import json

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("package_release",ROOT/"scripts/package_release.py")
pkg=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)

class ReleasePackageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.bundle=self.root/"bundle"
        self.bundle.mkdir()
        for name in pkg.REQUIRED:
            (self.bundle/name).write_bytes(name.encode())
        self.output=self.root/"output"

    def test_archive_and_checksum(self):
        archive, checksum=pkg.create_package(self.bundle,self.output,"test-revision")
        self.assertEqual(checksum.read_text().split()[0],pkg.sha256(archive))
        with ZipFile(archive) as z:
            self.assertIsNone(z.testzip())
            self.assertIn("UniversalScraperBuilder/USER-GUIDE.md",z.namelist())
            manifest=json.loads(z.read("UniversalScraperBuilder/BUILD-MANIFEST.json"))
            self.assertEqual(manifest["source_revision"],"test-revision")
            self.assertFalse(manifest["signed"])
            self.assertEqual(len(manifest["files"]),len(pkg.REQUIRED))

    def test_missing_component(self):
        (self.bundle/"qwindows.dll").unlink()
        with self.assertRaises(ValueError):
            pkg.create_package(self.bundle,self.output,"test")

    def test_reject_user_data(self):
        (self.bundle/"sites.sqlite3").touch()
        with self.assertRaises(ValueError):
            pkg.create_package(self.bundle,self.output,"test")

    def test_no_overwrite(self):
        archive,_=pkg.create_package(self.bundle,self.output,"test")
        original=pkg.sha256(archive)
        with self.assertRaises(FileExistsError):
            pkg.create_package(self.bundle,self.output,"test")
        self.assertEqual(original,pkg.sha256(archive))

    def test_output_inside_bundle_rejected(self):
        with self.assertRaises(ValueError):
            pkg.create_package(self.bundle,self.bundle/"output","test")

    def test_manifest_matches_content(self):
        archive,_=pkg.create_package(self.bundle,self.output,"test")
        import hashlib
        with ZipFile(archive) as z:
            manifest=json.loads(z.read("UniversalScraperBuilder/BUILD-MANIFEST.json"))
            for row in manifest["files"]:
                data=z.read("UniversalScraperBuilder/"+row["path"])
                self.assertEqual(row["sha256"],hashlib.sha256(data).hexdigest())
                self.assertEqual(row["bytes"],len(data))
