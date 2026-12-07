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


class ProcessPlanTests(unittest.TestCase):
    def test_directory_detail_and_pagination(self):
        from universal_scraper_builder.core.process_plan import PageDraft, build_stages
        from universal_scraper_builder.core.workflow import run_workflow
        from universal_scraper_builder.core.fetch import FetchedPage
        from threading import Event
        root = PageDraft("Directory", URL, fields=[validate_field("book_url", "h3 a", "href", True)], container="article", next_selector="a.next", max_pages=2)
        child = PageDraft("Details", "https://example.com/book", fields=[validate_field("title", "h1")], source_field="book_url")
        def fetcher(url, mode, **kwargs):
            pages = {URL: HTML + '<a class="next" href="/page2">Next</a>', "https://example.com/page2": '<article><h3><a href="/book2">Book 2</a></h3></article>', "https://example.com/book": "<h1>Book 1</h1>", "https://example.com/book2": "<h1>Book 2</h1>"}
            return FetchedPage(url, pages[url], 200, mode)
        stages = build_stages([root, child])
        for stage in stages:
            stage.request_delay = 0
        report = run_workflow(stages, Event(), fetcher=fetcher)
        self.assertEqual(report["status"], "completed")
        self.assertEqual([len(s["records"]) for s in report["stages"]], [2, 2])
        self.assertEqual(report["stages"][1]["records"][0]["parent_id"], report["stages"][0]["records"][0]["id"])

    def test_missing_next_link(self):
        from universal_scraper_builder.core.process_plan import PageDraft, build_stages
        with self.assertRaises(ValueError):
            build_stages([PageDraft("Directory", URL, fields=[validate_field("title", "h3")], max_pages=2)])

    def test_invalid_source_field(self):
        from universal_scraper_builder.core.process_plan import PageDraft, build_stages
        root = PageDraft("Directory", URL, fields=[validate_field("title", "h3")])
        child = PageDraft("Details", URL, fields=[validate_field("title", "h1")], source_field="title")
        with self.assertRaises(ValueError):
            build_stages([root, child])

    def test_process_export_compiles(self):
        from universal_scraper_builder.core.process_plan import PageDraft, build_stages
        from universal_scraper_builder.core.workflow_export import generate_workflow_script
        root = PageDraft("Directory", URL, fields=[validate_field("title", "h3")], container="article")
        compile(generate_workflow_script(build_stages([root])), "export.py", "exec")


    def test_full_and_sample_limits(self):
        from universal_scraper_builder.core.process_plan import PageDraft, build_stages
        root = PageDraft("Directory", URL, fields=[validate_field("book_url", "h3 a", "href", True)])
        child = PageDraft("Details", URL, fields=[validate_field("title", "h1")], source_field="book_url")
        self.assertEqual(build_stages([root, child])[1].max_inputs, 1000)
        self.assertEqual(build_stages([root, child], "sample", 5)[1].max_inputs, 5)
        self.assertEqual(len(build_stages([root, child], "directory")), 1)

    def test_coverage_reports_skipped(self):
        from universal_scraper_builder.core.process_plan import PageDraft, build_stages, coverage_summary
        root = PageDraft("Directory", URL, fields=[validate_field("book_url", "h3 a", "href", True)])
        child = PageDraft("Details", URL, fields=[validate_field("title", "h1")], source_field="book_url")
        stages = build_stages([root, child], "sample", 5)
        records = [{"id": str(i), "data": {"book_url": [URL+str(i)]}} for i in range(60)]
        report = {"stages": [{"id": stages[0].id, "records": records}, {"id": stages[1].id, "inputs": 5, "processed": 5, "records": [{}]*5}]}
        self.assertEqual(coverage_summary(report, stages)[0]["not_scheduled"], 55)

    def test_table_specific_row_selector(self):
        from universal_scraper_builder.core.analyzer import page_result
        html = "<table class='table'><tr><th>UPC</th><td>abc</td></tr><tr><th>Stock</th><td>22</td></tr></table>"
        rules = {"UPC": {"selector": "table.table tr:nth-child(1) > td:nth-child(2)", "attribute": "text"}, "stock": {"selector": "table.table tr:nth-child(2) > td:nth-child(2)", "attribute": "text"}}
        self.assertEqual(page_result(html, URL, rules)["data"], {"UPC": ["abc"], "stock": ["22"]})

    def test_application_source_compiles(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / "universal_scraper_builder"
        for path in sorted(root.rglob("*.py")):
            with self.subTest(path=str(path.relative_to(root))):
                compile(path.read_bytes(), str(path), "exec")


    def test_progress_stage_and_inputs(self):
        from universal_scraper_builder.core.process_plan import PageDraft, build_stages, progress_view
        stages = build_stages([PageDraft("Directory", URL, fields=[validate_field("link", "h3 a", "href", True)]), PageDraft("Details", URL, fields=[validate_field("title", "h1")], source_field="link")])
        index, label, done, total = progress_view({"kind":"stage","stage_id":stages[1].id,"total":60}, stages)
        self.assertEqual((index, done, total), (1, 0, 60))
        self.assertIn("Stage 2/2", label)
        self.assertEqual(progress_view({"kind":"progress","done":17,"total":60}, stages, index)[2:], (17,60))

    def test_progress_directory_unknown_pages(self):
        from universal_scraper_builder.core.process_plan import PageDraft, build_stages, progress_view
        stages = build_stages([PageDraft("Directory", URL, fields=[validate_field("title", "h3")], next_selector="a.next", max_pages=3)])
        self.assertEqual(progress_view({"kind":"stage","stage_id":stages[0].id,"total":1}, stages)[2:], (0,0))
        self.assertIn("page 2", progress_view({"kind":"worker","status":"Fetching","input":1,"page":2}, stages)[1])
