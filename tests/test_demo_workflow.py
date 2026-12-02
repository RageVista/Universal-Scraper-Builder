import unittest
from universal_scraper_builder.core.demo_workflow import demo_stages,configured_url_field_names
from universal_scraper_builder.core.workflow import validate_stages
from universal_scraper_builder.core.analyzer import page_result
from universal_scraper_builder.core.workflow_templates import builtins,instantiate

class DemoWorkflowTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_stages(demo_stages()),[])

    def test_independent(self):
        a,b=demo_stages(),demo_stages()
        self.assertNotEqual(a[0].id,b[0].id)
        self.assertEqual(a[1].source_stage,a[0].id)

    def test_listing(self):
        s=demo_stages()[0].config
        html='<article class="product_pod"><h3><a href="catalogue/book/index.html" title="Atlas">Atlas</a></h3><p class="price_color">12.00</p><p class="availability">In stock</p></article><li class="next"><a href="catalogue/page-2.html">next</a></li>'
        r=page_result(html,s.start_url,s.selectors,s.record_container)
        self.assertEqual(r["records"][0]["product_name"],["Atlas"])
        self.assertEqual(r["records"][0]["product_url"],["https://books.toscrape.com/catalogue/book/index.html"])
        self.assertEqual(r["data"]["next_page"],["https://books.toscrape.com/catalogue/page-2.html"])

    def test_detail(self):
        s=demo_stages()[1].config
        html='<div class="product_main"><h1>Atlas</h1><p class="price_color">12.00</p></div><div id="product_description"></div><p>Sample description</p>'
        r=page_result(html,s.start_url,s.selectors)
        self.assertEqual(r["data"]["title"],["Atlas"])
        self.assertEqual(r["data"]["description"],["Sample description"])

    def test_declared_source_preserved(self):
        a=instantiate(builtins()[2],"https://example.org/")
        self.assertIn(a[1].source_field,configured_url_field_names(a[0].config.selectors))
        self.assertNotIn("next_page",configured_url_field_names(a[0].config.selectors))

    def test_limits(self):
        a,b=demo_stages()
        self.assertEqual(a.config.max_pages,3)
        self.assertEqual(b.config.max_pages,1)
        self.assertEqual(b.max_inputs,5)
