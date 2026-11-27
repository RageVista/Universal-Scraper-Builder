import unittest
from universal_scraper_builder.core.analyzer import page_result
from universal_scraper_builder.core.transformations import approve_custom_code

class DiagnosticTests(unittest.TestCase):
    def test_missing_and_trace(self):
        rules={"rating":{"selector":"p","attribute":"class","value_type":"text","transformations":[{"op":"remove","a":"star-rating "},{"op":"upper"}]},"missing":".absent"}
        result=page_result('<p class="star-rating Three"></p>',"https://example.org",rules,diagnostics=True)
        self.assertEqual(result["diagnostics"]["rating"]["trace"][-1]["value"],"THREE")
        self.assertEqual(result["diagnostics"]["missing"]["warning"],"Zero selector matches")
        self.assertEqual(result["data"]["missing"],[])

    def test_custom_full_pipeline(self):
        code="def transform(value):\n    return {'THREE':'3'}[value.strip()]"
        approve_custom_code(code)
        rules={"rating_numeric":{"selector":"p.star-rating","attribute":"class","value_type":"text","transformations":[{"op":"remove","a":"star-rating "},{"op":"upper"},{"op":"custom_python","code":code}]}}
        result=page_result('<p class="star-rating Three"></p>',"https://example.org",rules,diagnostics=True)
        self.assertEqual(result["data"]["rating_numeric"],["3"])
        self.assertEqual(result["errors"],{})
