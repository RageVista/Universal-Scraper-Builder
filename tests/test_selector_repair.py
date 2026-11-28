import unittest
from universal_scraper_builder.core.selector_repair import investigate_fields
from threading import Event

HTML='<article><h2>A</h2><p class="price_color">12</p><img data-src="/a.png"></article><article><h2>B</h2><p class="price_color">20</p><img data-src="/b.png"></article>'
URL="https://example.org/"
class SelectorRepairTests(unittest.TestCase):
    def test_price_repair(self):
        r=investigate_fields(HTML,URL,{"price":{"selector":".old-price","attribute":"text","value_type":"text"}},"article")
        self.assertEqual(r["fields"][0]["populated"],0)
        c=r["candidates"][0]
        self.assertIn("price_color",c["selector"])
        self.assertEqual((c["before"],c["after"],c["recovered"]),(0,2,2))
    def test_image_attribute(self):
        r=investigate_fields(HTML,URL,{"image_url":{"selector":"img","attribute":"src","value_type":"url"}},"article")
        self.assertTrue(any(c["selector"]=="img" and c["attribute"]=="data-src" and c["after"]==2 for c in r["candidates"]))
    def test_missing_context(self):
        r=investigate_fields("<article><h2>A</h2></article><article></article>",URL,{"name":"h2"},"article")
        self.assertEqual(r["fields"][0]["missing"][0]["record"],2)
        self.assertEqual(r["fields"][0]["missing"][0]["reason"],"Zero matches")
    def test_fallback_coverage(self):
        r=investigate_fields(HTML,URL,{"name":{"selector":".missing","fallbacks":["h2"]}},"article")
        self.assertEqual(r["fields"][0]["populated"],2)
        self.assertEqual(r["candidates"],[])
    def test_unknown_field_no_random_candidate(self):
        r=investigate_fields(HTML,URL,{"unknown":"#absent"},"article")
        self.assertEqual(r["candidates"],[])
    def test_invalid_container(self):
        self.assertIn("Invalid container",investigate_fields(HTML,URL,{"name":"h2"},"div[")["status"])
    def test_cancelled(self):
        event=Event()
        event.set()
        with self.assertRaises(InterruptedError):
            investigate_fields(HTML,URL,{"name":"h2"},"article",event)
    def test_no_custom_python(self):
        r=investigate_fields(HTML,URL,{"name":{"selector":"h2","transformations":[{"op":"custom_python","code":"raise RuntimeError()"}]}},"article")
        self.assertEqual(r["fields"][0]["populated"],2)

    def test_specific_price_selector_outranks_bare_tag(self):
        r=investigate_fields(HTML,URL,{"price":{"selector":".old-price","attribute":"text","value_type":"text"}},"article")
        selectors=[c["selector"] for c in r["candidates"]]
        self.assertIn(".price_color",selectors)
        self.assertIn("p",selectors)
        self.assertLess(selectors.index(".price_color"),selectors.index("p"))
    def test_price_selector_with_unrelated_paragraphs(self):
        html=HTML.replace('<h2>A</h2>','<h2>A</h2><p>Unrelated description</p>')
        r=investigate_fields(html,URL,{"price":{"selector":".old-price","attribute":"text","value_type":"text"}},"article")
        c=r["candidates"][0]
        self.assertIn("price_color",c["selector"])
        self.assertEqual(c["ambiguous"],0)
        self.assertEqual(c["after"],2)
