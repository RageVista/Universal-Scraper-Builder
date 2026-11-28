import unittest
from universal_scraper_builder.core.field_discovery import suggest_fields,detect_pagination
from universal_scraper_builder.core.website_analysis import analyze_website

class FieldDiscoveryTests(unittest.TestCase):
    def test_books(self):
        html="".join(f'<article class="product_pod"><h3><a href="/book/{i}" title="Full Book {i}">Short</a></h3><img class="thumbnail" src="/img/{i}.jpg"><p class="star-rating Three"></p><p class="price_color">£12.34</p><p class="availability">In stock</p></article>' for i in range(4))
        fields={f["field"]:f for f in suggest_fields(html,"https://example.org/","article.product_pod")}
        self.assertEqual(set(fields),{"product_name","product_url","image_url","price","rating","stock"})
        self.assertEqual(fields["product_name"]["attribute"],"title")
        self.assertEqual(fields["product_url"]["example"],"https://example.org/book/0")
        self.assertEqual(fields["price"]["coverage"],100)
    def test_next_url(self):
        p=detect_pagination('<ul class="pager"><li class="next"><a href="page-2.html">next</a></li></ul>',"https://example.org/")
        self.assertEqual(p[0]["mode"],"url")
        self.assertEqual(p[0]["example"],"https://example.org/page-2.html")
    def test_more_and_disabled(self):
        p=detect_pagination('<button id="more">Load More</button><button disabled id="next">Next</button>',"https://example.org/")
        self.assertEqual(len(p),1)
        self.assertEqual(p[0]["mode"],"load_more")
    def test_breadcrumb_excluded(self):
        report=analyze_website('<ul class="breadcrumb"><li>A</li><li>B</li></ul>',"https://example.org/")
        self.assertEqual(report["candidates"],[])
    def test_description(self):
        fields={f["field"]:f for f in suggest_fields('<h1>Book</h1><div id="product_description"></div>\n<p>A useful description of this book.</p>',"https://example.org/")}
        self.assertEqual(fields["description"]["example"],"A useful description of this book.")
