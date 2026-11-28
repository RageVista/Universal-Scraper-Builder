import unittest
from threading import Event
from universal_scraper_builder.core.website_analysis import analyze_website

class WebsiteAnalysisTests(unittest.TestCase):
    def test_listing(self):
        cards="".join(f'<article class="product_pod"><h3><a href="/book/{i}">Book {i}</a></h3><img src="/img/{i}.jpg"><p>Price</p></article>' for i in range(20))
        html='<title>Catalogue</title><nav><ul>'+''.join('<li class="menu"><a href="/menu">Menu</a></li>' for _ in range(30))+'</ul></nav>'+cards
        report=analyze_website(html,"https://example.org/")
        self.assertEqual(report["title"],"Catalogue")
        self.assertEqual(report["candidates"][0]["selector"],"article.product_pod")
        self.assertEqual(report["candidates"][0]["count"],20)
        self.assertFalse(any("menu" in c["selector"] for c in report["candidates"]))
    def test_single(self):
        report=analyze_website("<h1>Title</h1><p>Text</p>","https://example.org/")
        self.assertEqual(report["candidates"],[])
        self.assertTrue(report["warnings"])
    def test_links(self):
        report=analyze_website('<a href="/a">A</a><a href="/a#x">A</a><a href="https://other.org/">B</a><a href="mailto:a@b.org">Mail</a>',"https://example.org/")
        self.assertEqual((report["internal_links"],report["external_links"]),(1,1))
    def test_cancel(self):
        cancel=Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            analyze_website("<p>text</p>","https://example.org/",cancel)
    def test_variable_classes(self):
        html='<main>'+''.join(f'<div class="card state-{i}"><a href="/{i}">Item {i}</a></div>' for i in range(4))+'</main>'
        report=analyze_website(html,"https://example.org/")
        self.assertEqual(report["candidates"][0]["selector"],"div.card")
        self.assertEqual(report["candidates"][0]["count"],4)
