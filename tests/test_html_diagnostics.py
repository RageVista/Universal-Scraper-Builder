import unittest
from universal_scraper_builder.core.fetch import FetchedPage
from universal_scraper_builder.core.html_diagnostics import make_snapshot,compare_snapshots,inspect_selectors

class HtmlDiagnosticsTests(unittest.TestCase):
    def snapshot(self,html):
        return make_snapshot(FetchedPage("https://example.org/",html,200,"requests"))
    def test_identical(self):
        a=self.snapshot("<h1>A</h1>")
        self.assertTrue(compare_snapshots(a,a)["identical"])
    def test_changes(self):
        a=self.snapshot("<h1>A</h1><p>Old</p>")
        b=self.snapshot("<h1>B</h1><p>New</p><img>")
        result=compare_snapshots(a,b)
        self.assertFalse(result["identical"])
        self.assertIn(("img",0,1),result["tag_counts"])
        self.assertGreater(result["counts"]["added"],0)
    def test_missing_attribute(self):
        r=inspect_selectors("<a>Text</a>","https://example.org/",{"url":{"selector":"a","attribute":"href"}})
        self.assertEqual(r["rows"][0]["status"],"Missing attribute")
    def test_invalid_and_empty(self):
        r=inspect_selectors("<p></p>","https://example.org/",{"bad":"div[","empty":"p","missing":".absent"})
        self.assertEqual([x["status"] for x in r["rows"]],["Invalid selector / inspection error","Empty raw value","Zero matches"])
    def test_grouped_and_fallback(self):
        html='<article><h2>A</h2></article><article></article>'
        r=inspect_selectors(html,"https://example.org/",{"name":{"selector":"h2","fallbacks":["article"],"transformations":[{"op":"custom_python","code":"raise RuntimeError()"}]}},"article")
        self.assertEqual(r["rows"][0]["populated"],1)
        self.assertEqual(r["rows"][0]["status"],"Partial coverage")
        self.assertEqual(len(r["rows"]),2)
    def test_invalid_container(self):
        self.assertEqual(inspect_selectors("<p>A</p>","https://example.org/",{"name":"p"},"div[")["container_status"],"Invalid container selector")
