import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
from universal_scraper_builder.core.preferences import (Preferences, validate_preferences,
    load_preferences, save_preferences, export_path)

class PreferencesTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(validate_preferences({}),Preferences())

    def test_missing(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(load_preferences(Path(tmp)/"missing.json"),(Preferences(),""))

    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"preferences.json"
            p=replace(Preferences(),workers=3,max_pages=7,export_directory=tmp,geometry="abcd")
            save_preferences(path,p)
            self.assertEqual(load_preferences(path),(p,""))

    def test_invalid_workers(self):
        for value in (0,11,True,"5"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                validate_preferences({"workers":value})

    def test_invalid_pages(self):
        with self.assertRaises(ValueError):
            validate_preferences({"max_pages":101})

    def test_invalid_delay(self):
        for value in (float("nan"),-1,61,True):
            with self.subTest(value=value),self.assertRaises(ValueError):
                validate_preferences({"request_delay":value})

    def test_unknown_tab(self):
        with self.assertRaises(ValueError):
            validate_preferences({"startup_tab":"Unknown"})

    def test_unknown_field(self):
        with self.assertRaises(ValueError):
            validate_preferences({"unknown":1})

    def test_corrupt_preserved(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"preferences.json"
            path.write_text("broken")
            p,warning=load_preferences(path)
            self.assertEqual(p,Preferences())
            self.assertTrue(warning)
            self.assertEqual(path.read_text(),"broken")

    def test_invalid_save_preserves_existing(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"preferences.json"
            save_preferences(path,Preferences())
            before=path.read_bytes()
            with self.assertRaises(ValueError):
                save_preferences(path,replace(Preferences(),workers=99))
            self.assertEqual(path.read_bytes(),before)

    def test_export_path(self):
        with TemporaryDirectory() as tmp:
            p=replace(Preferences(),export_directory=tmp)
            self.assertEqual(export_path(p,"example.py"),str(Path(tmp)/"example.py"))
            self.assertEqual(export_path(Preferences(),"example.py"),"example.py")

    def test_geometry(self):
        with self.assertRaises(ValueError):
            validate_preferences({"geometry":"xyz"})
