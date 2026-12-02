import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from universal_scraper_builder.core.workflow_templates import (builtins,validate_template,
    instantiate,from_stages,read_template,write_template)

class TemplateTests(unittest.TestCase):
    def setUp(self):
        self.data=builtins()[1]

    def test_builtins(self):
        self.assertEqual(len(builtins()),5)
        for data in builtins():
            self.assertEqual(validate_template(data),data)

    def test_fresh_ids(self):
        a=instantiate(self.data,"https://example.org/")
        b=instantiate(self.data,"https://example.org/")
        self.assertNotEqual(a[0].id,b[0].id)
        self.assertEqual(a[1].source_stage,a[0].id)

    def test_blank_selectors(self):
        stages=instantiate(self.data,"https://example.org/")
        self.assertTrue(all(not f["selector"] for s in stages for f in s.config.selectors.values()))

    def test_defaults(self):
        stages=instantiate(self.data,"https://example.org/",2,1.5)
        self.assertEqual(stages[1].workers,2)
        self.assertEqual(stages[1].request_delay,1.5)

    def test_strip_site_rules(self):
        stages=instantiate(self.data,"https://example.org/")
        stages[0].config.selectors["product_url"]["selector"]="a.private"
        stages[0].navigation={"manual":True}
        result=from_stages("Test",stages)
        self.assertNotIn("example.org",str(result))
        self.assertNotIn("a.private",str(result))
        self.assertNotIn("manual",str(result))

    def test_bad_source(self):
        self.data["stages"][1]["source"]=1
        with self.assertRaises(ValueError):
            validate_template(self.data)

    def test_bad_field(self):
        self.data["stages"][1]["source_field"]="product_name"
        with self.assertRaises(ValueError):
            validate_template(self.data)

    def test_extra_fields(self):
        self.data["stages"][0]["code"]="print(1)"
        with self.assertRaises(ValueError):
            validate_template(self.data)

    def test_version(self):
        with self.assertRaises(ValueError):
            validate_template(dict(self.data,version=2))

    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"template.json"
            write_template(path,self.data)
            self.assertEqual(read_template(path),self.data)

    def test_size_limit(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"large.json"
            path.write_bytes(b"x"*65537)
            with self.assertRaises(ValueError):
                read_template(path)

    def test_independent_presets(self):
        a,b=builtins(),builtins()
        a[0]["name"]="Changed"
        self.assertNotEqual(a[0]["name"],b[0]["name"])
