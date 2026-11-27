import sqlite3
import tempfile
import unittest
from pathlib import Path
from universal_scraper_builder.core.analyzer import extract, suggest, element_selector
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.storage import ConfigStore
from universal_scraper_builder.core.generator import generate_script
from universal_scraper_builder.core.fetch import validate_url

HTML = '''<html><body><h1 class="profile-name">Jane Doe</h1>
<span class="alias">JD</span><a class="gallery-link" href="/albums/5">Gallery</a>
<img class="photo" src="/thumb.jpg" data-full="/full.jpg">
<a rel="next" href="?page=2">Next</a></body></html>'''

class CoreTests(unittest.TestCase):
    def test_extraction(self):
        data, errors = extract(HTML, 'https://example.org/profile', {
            'actress_name': 'h1.profile-name', 'aliases': '.alias',
            'gallery_urls': 'a.gallery-link', 'image_urls': 'img.photo',
            'next_page': 'a[rel="next"]'})
        self.assertFalse(errors)
        self.assertEqual(data['actress_name'], ['Jane Doe'])
        self.assertEqual(data['gallery_urls'], ['https://example.org/albums/5'])
        self.assertEqual(data['image_urls'], ['https://example.org/full.jpg'])
        self.assertEqual(data['next_page'], ['https://example.org/profile?page=2'])

    def test_suggestions(self):
        rows = suggest(HTML, 'https://example.org/')
        self.assertTrue(any(s.role == 'actress_name' and s.selector == 'h1.profile-name' for s in rows))
        self.assertTrue(any(s.role == 'next_page' for s in rows))

    def test_selector_error(self):
        data, errors = extract(HTML, 'https://example.org', {'aliases': 'div['})
        self.assertIn('aliases', errors)

    def test_storage_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = ConfigStore(Path(tmp) / 'config.sqlite3')
            id_ = db.save(SiteConfig(name='Demo', start_url='https://example.org', selectors={'aliases': '.alias'}))
            self.assertEqual(db.load(id_).selectors['aliases'], '.alias')
            db.save(SiteConfig(name='Demo', start_url='https://example.org/new'))
            self.assertEqual(len(db.list_sites()), 1)
            self.assertEqual(db.load(id_).start_url, 'https://example.org/new')

    def test_storage_connection_closed_after_success_and_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ConfigStore(Path(tmp) / 'config.sqlite3')
            with store._connect() as connection:
                connection.execute('SELECT 1')
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute('SELECT 1')
            with self.assertRaises(RuntimeError):
                with store._connect() as connection:
                    connection.execute("INSERT INTO sites(name,start_url,fetch_mode,selectors_json) VALUES ('Rollback','https://example.org','requests','{}')")
                    raise RuntimeError('rollback')
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute('SELECT 1')
            self.assertEqual(store.list_sites(), [])

    def test_generated_script_compiles(self):
        source = generate_script(SiteConfig(name='Demo', start_url='https://example.org', selectors={'aliases': '.alias'}))
        compile(source, 'exported.py', 'exec')
        namespace = {'__name__': 'export_test'}
        exec(source, namespace)
        self.assertEqual(namespace['CONFIG']['selectors'], {'aliases': '.alias'})
        self.assertIn('No image downloads', source.replace('no image downloads', 'No image downloads'))

    def test_explicit_attribute_roundtrip_and_export(self):
        html = '<a title="Full title" href="/book">Short...</a><img src="/thumb.jpg" data-full="/full.jpg">'
        rules = {"actress_name": {"selector": "a", "attribute": "title"},
                 "profile_urls": {"selector": "a", "attribute": "href"},
                 "image_urls": {"selector": "img", "attribute": "src"}}
        site = SiteConfig(name="Attributes", start_url="https://example.org", selectors=rules)
        with tempfile.TemporaryDirectory() as tmp:
            store = ConfigStore(Path(tmp) / "config.sqlite3")
            self.assertEqual(store.load(store.save(site)).selectors, rules)
        data, errors = extract(html, site.start_url, rules)
        self.assertFalse(errors)
        self.assertEqual(data["actress_name"], ["Full title"])
        self.assertEqual(data["profile_urls"], ["https://example.org/book"])
        self.assertEqual(data["image_urls"], ["https://example.org/thumb.jpg"])
        ns = {"__name__": "export_test"}
        exec(generate_script(site), ns)
        self.assertEqual(ns["scrape_page"](site.start_url, html, rules),
                         {key: data[key] for key in rules})

    def test_custom_fields(self):
        html = '<a href="/book" title="Full title">Short</a><p class="price">£12</p>'
        rules = {
            "book_name": {"selector": "a", "attribute": "title", "value_type": "text"},
            "book_url": {"selector": "a", "attribute": "href", "value_type": "url"},
            "price": {"selector": ".price", "attribute": "text", "value_type": "text"},
        }
        site = SiteConfig(name="Custom", start_url="https://example.org", selectors=rules)
        expected = {"book_name": ["Full title"], "book_url": ["https://example.org/book"], "price": ["£12"]}
        self.assertEqual(extract(html, site.start_url, rules), (expected, {}))
        with tempfile.TemporaryDirectory() as tmp:
            store = ConfigStore(Path(tmp) / "config.sqlite3")
            self.assertEqual(store.load(store.save(site)).selectors, rules)
        ns = {"__name__": "export_test"}
        exec(generate_script(site), ns)
        self.assertEqual(ns["scrape_page"](site.start_url, html, rules), expected)

    def test_record_grouping(self):
        from universal_scraper_builder.core.analyzer import page_result
        html = '<article class="card"><h3>A</h3><p>In stock</p></article><article class="card"><h3>B</h3><p>In stock</p></article><article class="card"><h3>C</h3></article><a href="/next">Next</a>'
        rules = {"name": "h3", "stock": "p", "next_page": "a"}
        result = page_result(html, "https://example.org", rules, "article.card")
        self.assertEqual([r["stock"] for r in result["records"]], [["In stock"], ["In stock"], []])
        self.assertEqual(result["data"]["next_page"], ["https://example.org/next"])
        self.assertNotIn("next_page", result["records"][0])
        site = SiteConfig(name="Grouped", start_url="https://example.org", selectors=rules, record_container="article.card")
        with tempfile.TemporaryDirectory() as tmp:
            store = ConfigStore(Path(tmp) / "config.sqlite3")
            self.assertEqual(store.load(store.save(site)).record_container, "article.card")
        ns = {"__name__": "export_test"}
        exec(generate_script(site), ns)
        self.assertEqual(ns["extract_records"](html, site.start_url, rules, site.record_container)[0], result["records"])

    def test_configured_suggestions(self):
        html = '<article><h3><a title="Full" href="/book">Short</a></h3><p class="price">£12</p></article><li class="next"><a href="/next">Next</a></li>'
        rules = {"product_name": {"attribute": "title"}, "price": {"attribute": "text"}, "next_page": {"attribute": "href"}}
        rows = suggest(html, "https://example.org", rules=rules)
        self.assertTrue(any(s.role == "product_name" and s.example == "Full" for s in rows))
        self.assertTrue(any(s.role == "price" for s in rows))
        self.assertTrue(any(s.role == "next_page" for s in rows))
        self.assertTrue(all(s.role in rules for s in rows))

    def test_result_exports(self):
        import csv
        import json
        from universal_scraper_builder.core.results import export_results
        results = [{"url": "https://example.org", "data": {}, "errors": {},
                    "records": [{"name": ["A"], "stock": ["In stock"]},
                                {"name": ["=1+1"], "stock": ["In stock"]}]}]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            export_results(results, p / "out.json", "json")
            self.assertEqual(json.loads((p / "out.json").read_text(encoding="utf-8")), results)
            export_results(results, p / "out.csv", "csv")
            with (p / "out.csv").open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], ["Page URL", "name", "stock"])
            self.assertEqual(rows[2][1:], ["'=1+1", "In stock"])

    def test_preset_restore_and_legacy_migration(self):
        from universal_scraper_builder.core.models import resolve_preset
        rules = {"product_name": "h3", "product_url": "a", "price": ".price", "book_rating": ".rating"}
        self.assertEqual(resolve_preset("", rules), "Product Catalogue")
        self.assertEqual(resolve_preset("Custom Website", rules), "Custom Website")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.sqlite3"
            connection = sqlite3.connect(path)
            try:
                connection.execute("CREATE TABLE sites (id INTEGER PRIMARY KEY, name TEXT UNIQUE, start_url TEXT, fetch_mode TEXT, selectors_json TEXT, max_pages INTEGER DEFAULT 1, updated_at TEXT)")
                import json
                connection.execute("INSERT INTO sites VALUES (1, 'Old', 'https://example.org', 'requests', ?, 1, NULL)", (json.dumps(rules),))
                connection.commit()
            finally:
                connection.close()
            store = ConfigStore(path)
            self.assertEqual(store.load(1).preset, "Product Catalogue")
            site = store.load(1)
            site.preset = "Custom Website"
            store.save(site)
            self.assertEqual(store.load(1).preset, "Custom Website")
            self.assertEqual(store.load(1).selectors, rules)

    def test_precise_price_and_pagination_ranking(self):
        html = '<article><h3><a href="/catalogue/book">Book</a></h3><div class="product_price"><p class="price_color">£51.77</p><p>In stock</p><button>Add to basket</button></div></article><li class="next"><a href="/catalogue/page-2.html">Next</a></li>'
        rules = {"price": {"attribute": "text"}, "product_url": {"attribute": "href", "value_type": "url"}, "next_page": {"attribute": "href", "value_type": "url"}}
        rows = suggest(html, "https://example.org", rules=rules)
        prices = [s for s in rows if s.role == "price"]
        self.assertEqual(prices[0].selector, "p.price_color")
        self.assertFalse(any("page-2.html" in s.example for s in rows if s.role == "product_url"))
        self.assertTrue(any("page-2.html" in s.example for s in rows if s.role == "next_page"))

    def test_url_validation(self):
        with self.assertRaises(ValueError):
            validate_url('file:///etc/passwd')

if __name__ == '__main__':
    unittest.main()
