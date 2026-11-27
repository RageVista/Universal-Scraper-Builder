import unittest
from universal_scraper_builder.core.transformations import apply_transformations, validate_transformations
from universal_scraper_builder.core.analyzer import extract
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import snapshot
from universal_scraper_builder.core.generator import generate_script
from universal_scraper_builder.core.workflow_export import generate_workflow_script

class AdvancedTransformationTests(unittest.TestCase):
    def test_regex_extract(self):
        self.assertEqual(apply_transformations("In stock (22 available)", [{"op":"regex_extract","a":r"\d+"}]), "22")
        self.assertEqual(apply_transformations("Book 123", [{"op":"regex_extract","a":r"Book (?P<id>\d+)","b":"id"}]), "123")
        self.assertEqual(apply_transformations("Book 123", [{"op":"regex_extract","a":r"Book (\d+)","b":"1"}]), "123")
        self.assertEqual(apply_transformations("missing", [{"op":"regex_extract","a":r"\d+"},{"op":"prefix","a":"ID"}]), "")

    def test_regex_replace(self):
        self.assertEqual(apply_transformations("Thomas   Green", [{"op":"regex_replace","a":r"\s+","b":"_"}]), "Thomas_Green")
        self.assertEqual(apply_transformations("abc-123", [{"op":"regex_replace","a":r"(\w+)-(\d+)","b":r"\2_\1"}]), "123_abc")

    def test_invalid_regex(self):
        for step in [{"op":"regex_extract","a":"["},{"op":"regex_extract","a":"(x)","b":"2"},{"op":"regex_replace","a":"x","b":r"\9"}]:
            with self.assertRaises(ValueError):
                validate_transformations([step])

    def test_url_components(self):
        url = "https://example.org:443/photos/image.jpg?size=large&name=Thomas+Green#top"
        expected = {"url_filename":"image.jpg","url_domain":"example.org","url_path":"/photos/image.jpg","url_extension":"jpg","url_query":"size=large&name=Thomas+Green","url_remove_query":"https://example.org:443/photos/image.jpg#top","url_remove_fragment":"https://example.org:443/photos/image.jpg?size=large&name=Thomas+Green"}
        for op, value in expected.items():
            with self.subTest(op=op):
                self.assertEqual(apply_transformations(url,[{"op":op}]),value)
        self.assertEqual(apply_transformations(url,[{"op":"url_query_param","a":"name"}]),"Thomas Green")
        self.assertEqual(apply_transformations(url,[{"op":"url_replace_component","a":"netloc","b":"cdn.example.org"}]),"https://cdn.example.org/photos/image.jpg?size=large&name=Thomas+Green#top")

    def test_url_encoding(self):
        self.assertEqual(apply_transformations("Thomas Green/a", [{"op":"url_encode"}]),"Thomas%20Green%2Fa")
        self.assertEqual(apply_transformations("Thomas%20Green%2Fa", [{"op":"url_decode"}]),"Thomas Green/a")

    def test_extraction_and_exports(self):
        rule = {"selector":"a","attribute":"href","value_type":"text","transformations":[{"op":"url_filename"},{"op":"regex_replace","a":r"\.jpg$","b":""}]}
        rules = {"filename":rule}
        site=SiteConfig("Test","https://example.org",selectors=rules)
        html='<a href="/photos/book.jpg?size=large">Book</a>'
        self.assertEqual(extract(html,site.start_url,rules)[0]["filename"],["book"])
        for script in (generate_script(site),generate_workflow_script([snapshot(site,"Test")])):
            ns={"__name__":"export_test"}
            exec(script,ns)
            self.assertEqual(ns["extract"](html,site.start_url,rules)[0]["filename"],["book"])
