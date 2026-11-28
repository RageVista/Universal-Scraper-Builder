import unittest
from threading import Event
from unittest.mock import Mock
from universal_scraper_builder.core.fetch import FetchedPage
from universal_scraper_builder.core.related_pages import related_pages,sample_workflow,url_pattern
from universal_scraper_builder.core.workflow import validate_stages

class RelatedPagesTests(unittest.TestCase):
    def page(self):
        html="".join(f'<article class="card"><h3><a title="Book {i}" href="/catalogue/book-{i}/index.html">Book {i}</a></h3></article>' for i in range(4))
        return FetchedPage("https://example.org/",html,200,"requests")
    def test_related_group(self):
        report=related_pages(self.page(),"article.card")
        self.assertEqual(len(report["groups"]),1)
        self.assertEqual(len(report["groups"][0]["urls"]),4)
    def test_proposal(self):
        page=self.page()
        d=related_pages(page,"article.card")
        fetcher=Mock(return_value=FetchedPage(d["groups"][0]["urls"][0],"<h1>Book</h1><p class='price'>£12.00</p>",200,"requests"))
        p=sample_workflow(page,"article.card",d,0,fetcher=fetcher)
        fetcher.assert_called_once()
        a,b=p["stages"]
        self.assertEqual(b.source_stage,a.id)
        self.assertEqual(b.source_field,"product_url")
        self.assertEqual(validate_stages(p["stages"]),[])
        self.assertEqual(b.max_inputs,5)
    def test_external_excluded(self):
        p=FetchedPage("https://example.org/",'<article><h3><a href="https://elsewhere.org/a">A</a></h3></article><article><h3><a href="https://elsewhere.org/b">B</a></h3></article>',200,"requests")
        self.assertEqual(related_pages(p,"article")["groups"],[])
    def test_cancel(self):
        cancel=Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            related_pages(self.page(),"article.card",cancel)

    def test_url_pattern_normalization(self):
        self.assertEqual(url_pattern("https://example.org/catalogue/book-0/index.html"),"/catalogue/{item}/index.html")
        self.assertEqual(url_pattern("https://example.org/catalogue/book-1/index.html"),"/catalogue/{item}/index.html")
        self.assertEqual(url_pattern("https://example.org/products/123"),"/products/{id}")
        self.assertEqual(url_pattern("https://example.org/catalogue/book-0/indexXhtml"),"/catalogue/book-0/indexXhtml")

    def test_direct_files_excluded(self):
        p=FetchedPage("https://example.org/",'<article><h3><a href="/image.jpg">A</a></h3></article><article><h3><a href="/document.pdf">B</a></h3></article>',200,"requests")
        self.assertEqual(related_pages(p,"article")["groups"],[])
