import unittest
from dataclasses import replace
from tempfile import TemporaryDirectory
from pathlib import Path
from universal_scraper_builder.core.table_layouts import validate_layouts, matching_layout
from universal_scraper_builder.core.preferences import Preferences,save_preferences,load_preferences

class TableLayoutTests(unittest.TestCase):
    def setUp(self):
        self.e={"headers":["A","B"],"widths":[100,200],"order":[1,0],"hidden":[1],"density":"Compact","alternating":True}

    def test_valid(self):
        self.assertEqual(validate_layouts({"rules":self.e}),{"rules":self.e})

    def test_empty(self):
        self.assertEqual(validate_layouts({}),{})

    def test_unknown_table(self):
        with self.assertRaises(ValueError):
            validate_layouts({"unknown":self.e})

    def test_order(self):
        with self.assertRaises(ValueError):
            validate_layouts({"rules":dict(self.e,order=[0,0])})

    def test_width(self):
        with self.assertRaises(ValueError):
            validate_layouts({"rules":dict(self.e,widths=[0,100])})

    def test_all_hidden(self):
        with self.assertRaises(ValueError):
            validate_layouts({"rules":dict(self.e,hidden=[0,1])})

    def test_hidden_outside(self):
        with self.assertRaises(ValueError):
            validate_layouts({"rules":dict(self.e,hidden=[2])})

    def test_density(self):
        with self.assertRaises(ValueError):
            validate_layouts({"rules":dict(self.e,density="Huge")})

    def test_schema_match(self):
        self.assertEqual(matching_layout({"rules":self.e},"rules",["A","B"]),self.e)
        self.assertIsNone(matching_layout({"rules":self.e},"rules",["B","A"]))

    def test_copy(self):
        result=validate_layouts({"rules":self.e})
        result["rules"]["widths"][0]=999
        self.assertEqual(self.e["widths"][0],100)

    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"prefs.json"
            p=replace(Preferences(),table_layouts={"rules":self.e})
            save_preferences(path,p)
            self.assertEqual(load_preferences(path),(p,""))

    def test_independent_defaults(self):
        a,b=Preferences(),Preferences()
        a.table_layouts["rules"]=self.e
        self.assertEqual(b.table_layouts,{})
