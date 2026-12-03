import unittest
from universal_scraper_builder.core.following_process import validate_field, make_config, extract_named, generate_named_script

HTML = '<article><h3><a href="/book">Book</a></h3><p class="price">£12</p></article>'
URL = "https://example.com/catalogue/"

class FollowingProcessTests(unittest.TestCase):
    def test_named_text(self):
        f = validate_field("price", ".price")
        self.assertEqual(extract_named(HTML, URL, make_config(URL, "requests", [f])["fields"]), {"price": ["£12"]})
    def test_named_url(self):
        f = validate_field("book_url", "h3 a", "href", True)
        self.assertEqual(extract_named(HTML, URL, make_config(URL, "selenium", [f])["fields"]), {"book_url": ["https://example.com/book"]})
    def test_invalid_name(self):
        with self.assertRaises(ValueError):
            validate_field("two words", "h3")
    def test_duplicate_names(self):
        f = validate_field("name", "h3")
        with self.assertRaises(ValueError):
            make_config(URL, "requests", [f, f])
    def test_invalid_selector(self):
        with self.assertRaises(Exception):
            validate_field("name", "[")
    def test_invalid_url(self):
        with self.assertRaises(ValueError):
            make_config("not-url", "requests", [validate_field("name", "h3")])
    def test_missing_values(self):
        f = validate_field("missing", ".missing")
        self.assertEqual(extract_named(HTML, URL, make_config(URL, "requests", [f])["fields"]), {"missing": []})
    def test_export_parity(self):
        fields = [validate_field("book", "h3 a", "href", True), validate_field("price", ".price")]
        source = generate_named_script(URL, "selenium", fields)
        namespace = {"__name__": "test"}
        exec(source, namespace)
        self.assertEqual(namespace["CONFIG"]["mode"], "selenium")
        self.assertEqual(namespace["extract_named"](HTML, URL, namespace["CONFIG"]["fields"]), extract_named(HTML, URL, make_config(URL, "selenium", fields)["fields"]))
    def test_no_credentials(self):
        with self.assertRaises(ValueError):
            make_config("https://user:password@example.com", "requests", [validate_field("name", "h3")])
    def test_no_fields(self):
        with self.assertRaises(ValueError):
            make_config(URL, "requests", [])

    def test_distinct_attributes_same_element(self):
        fields = [validate_field("book_name", "h3 a"), validate_field("book_url", "h3 a", "href", True)]
        config = make_config(URL, "requests", fields)
        self.assertEqual(extract_named(HTML, URL, config["fields"]), {"book_name": ["Book"], "book_url": ["https://example.com/book"]})
