import unittest
from universal_scraper_builder.core.analyzer import page_result, extract
from universal_scraper_builder.core.transformations import apply_conditions
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import snapshot
from universal_scraper_builder.core.workflow_export import generate_workflow_script
from universal_scraper_builder.core.generator import generate_script

class FieldRulesTests(unittest.TestCase):
    def test_fallback_per_container(self):
        html = '<article><h2>A</h2></article><article><h3>B</h3></article>'
        rule = {"selector":"h2","fallbacks":["h3"]}
        result = page_result(html,"https://example.org",{"name":rule},"article")
        self.assertEqual([r["name"] for r in result["records"]],[["A"],["B"]])

    def test_condition_replace_else(self):
        condition = {"operator":"contains","match":"In stock","action":"replace","replacement":"Available","otherwise":"replace","else_replacement":"Unavailable"}
        self.assertEqual(apply_conditions("In stock (2)",[condition]),"Available")
        self.assertEqual(apply_conditions("Sold out",[condition]),"Unavailable")

    def test_rejected_value_triggers_fallback(self):
        rule = {"selector":"h2","fallbacks":["h3"],"transformations":[{"op":"upper"}],
                "conditions":[{"operator":"equals","match":"BAD","action":"reject"}]}
        data, errors = extract("<h2>bad</h2><h3>good</h3>","https://example.org",{"name":rule})
        self.assertEqual(data["name"],["GOOD"])
        self.assertEqual(errors,{})

    def test_invalid_selector_reports_error_and_recovers(self):
        data, errors = extract("<h1>Good</h1>","https://example.org",{"name":{"selector":"[","fallbacks":["h1"]}})
        self.assertEqual(data["name"],["Good"])
        self.assertIn("name",errors)

    def test_exports(self):
        rules = {"name":{"selector":"h2","fallbacks":["h1"],"conditions":[{"operator":"contains","match":"Book","action":"replace","replacement":"Available"}]}}
        site=SiteConfig("Test","https://example.org",selectors=rules)
        for script in (generate_script(site),generate_workflow_script([snapshot(site,"Test")])):
            ns={"__name__":"export_test"}
            exec(script,ns)
            data, errors=ns["extract"]("<h1>Book</h1>",site.start_url,rules)
            self.assertEqual(data["name"],["Available"])
            self.assertEqual(errors,{})
