import unittest
from universal_scraper_builder.core.transformations import apply_transformations
from universal_scraper_builder.core.analyzer import page_result
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.generator import generate_script
from universal_scraper_builder.core.workflow import snapshot
from universal_scraper_builder.core.workflow_export import generate_workflow_script

class TransformationTests(unittest.TestCase):
    def test_chain(self):
        steps = [{"op":"remove","a":"star-rating "},{"op":"upper"}]
        self.assertEqual(apply_transformations("star-rating Three",steps),"THREE")

    def test_split_and_error(self):
        self.assertEqual(apply_transformations("a/b/c",[{"op":"split","a":"/","b":"-1"}]),"c")
        with self.assertRaises(ValueError):
            apply_transformations("a",[{"op":"split","a":"/","b":"2"}])

    def test_grouped_and_single(self):
        rules={"rating":{"selector":"p","attribute":"class","value_type":"text","transformations":[{"op":"remove","a":"star-rating "}]}}
        html='<article><p class="star-rating Three"></p></article>'
        result=page_result(html,"https://example.org",rules,"article")
        self.assertEqual(result["data"]["rating"],["Three"])
        self.assertEqual(result["records"][0]["rating"],["Three"])

    def test_exports(self):
        rules={"name":{"selector":"h1","transformations":[{"op":"upper"}]}}
        site=SiteConfig("Test","https://example.org",selectors=rules)
        for script in (generate_script(site),generate_workflow_script([snapshot(site,"Test")])):
            ns={"__name__":"export_test"}
            exec(script,ns)
            data, errors=ns["extract"]("<h1>Test</h1>",site.start_url,rules)
            self.assertEqual(data["name"],["TEST"])
            self.assertEqual(errors,{})
