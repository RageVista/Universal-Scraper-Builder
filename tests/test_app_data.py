import unittest
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from universal_scraper_builder.core.app_data import default_data_directory,explicit_directory,has_data,legacy_candidates,snapshot_data,backup_data

class AppDataTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.source=self.root/"main"
        self.source.mkdir()
        with closing(sqlite3.connect(self.source/"sites.sqlite3")) as db:
            with db:
                db.execute("CREATE TABLE sample (name TEXT)")
                db.execute("INSERT INTO sample VALUES ('Books')")
        (self.source/"preferences.json").write_text('{"example":true}',encoding="utf-8")
        (self.source/"workflow_templates").mkdir()
        (self.source/"workflow_templates"/"test.json").write_text('{}',encoding="utf-8")
        (self.source/"scraper_builder.log").write_text("not included",encoding="utf-8")
    def test_stable_name(self):
        self.assertEqual(default_data_directory(self.root).name,"Universal Scraper Builder")
    def test_relative_rejected(self):
        with self.assertRaises(ValueError):
            explicit_directory("relative")
    def test_legacy_discovery(self):
        self.assertIn(self.source.resolve(),legacy_candidates(default_data_directory(self.root),self.source))
    def test_no_self_candidate(self):
        self.assertNotIn(self.source.resolve(),legacy_candidates(self.source,self.source))
    def test_snapshot(self):
        dest=snapshot_data(self.source,self.root/"copy")
        with closing(sqlite3.connect(dest/"sites.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT name FROM sample").fetchone()[0],"Books")
        self.assertTrue((dest/"preferences.json").exists())
        self.assertTrue((dest/"workflow_templates"/"test.json").exists())
        self.assertFalse((dest/"scraper_builder.log").exists())
        self.assertTrue(has_data(self.source))
    def test_no_overwrite(self):
        dest=self.root/"existing"
        dest.mkdir()
        (dest/"keep").write_text("keep")
        with self.assertRaises(FileExistsError):
            snapshot_data(self.source,dest)
        self.assertEqual((dest/"keep").read_text(),"keep")
    def test_no_nested_backup(self):
        with self.assertRaises(ValueError):
            snapshot_data(self.source,self.source/"copy")
    def test_empty_source(self):
        with self.assertRaises(ValueError):
            snapshot_data(self.root/"empty",self.root/"copy")
    def test_distinct_backups(self):
        a=backup_data(self.source,self.root)
        b=backup_data(self.source,self.root)
        self.assertNotEqual(a,b)
    def test_corrupt_database_no_destination(self):
        (self.source/"history.sqlite3").write_bytes(b"not sqlite")
        dest=self.root/"bad"
        with self.assertRaises(sqlite3.DatabaseError):
            snapshot_data(self.source,dest)
        self.assertFalse(dest.exists())
