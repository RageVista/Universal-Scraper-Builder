import unittest
from universal_scraper_builder.core.transformations import (
    validate_extracted_values, apply_transformations, approve_custom_code)
from universal_scraper_builder.core.analyzer import extract

class ValidationCustomTests(unittest.TestCase):
    def test_validation(self):
        values, errors = validate_extracted_values(["2","2","bad","9"],
            [{"op":"numeric_range","a":"1","b":"5"},{"op":"unique"},{"op":"required"}])
        self.assertEqual(values,["2"])
        self.assertEqual(len(errors),2)

    def test_required_and_fallback(self):
        rule={"selector":"h1","fallbacks":["h2"],"validations":[{"op":"numeric"},{"op":"required"}]}
        values, errors=extract("<h1>bad</h1><h2>3</h2>","https://example.org",{"number":rule})
        self.assertEqual(values["number"],["3"])
        self.assertIn("number",errors)
        values, errors=extract("","https://example.org",{"number":rule})
        self.assertIn("required",errors["number"])

    def test_custom_requires_approval(self):
        code="def transform(value):\n    return value.title().replace(' ', '_')"
        steps=[{"op":"custom_python","code":code}]
        with self.assertRaises(ValueError):
            apply_transformations("thomas green",steps)
        approve_custom_code(code)
        self.assertEqual(apply_transformations("thomas green",steps),"Thomas_Green")
        with self.assertRaises(ValueError):
            apply_transformations("x",[{"op":"custom_python","code":code+"\n# changed"}])
