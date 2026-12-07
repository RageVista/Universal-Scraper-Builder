import tempfile
import unittest
from pathlib import Path
from universal_scraper_builder.core.process_storage import save_process, load_process, decode_process, MAX_BYTES
from universal_scraper_builder.core.process_plan import PageDraft
from universal_scraper_builder.core.following_process import validate_field

class ProcessStorageTests(unittest.TestCase):
    def test_roundtrip(self):
        drafts = [PageDraft("Directory", "https://example.com/", fields=[validate_field("url","a","href",True)], container="article", next_selector="a.next", max_pages=3), PageDraft("Details","https://example.com/book",fields=[validate_field("title","h1")],source_field="url",max_inputs=60)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"process.json"
            save_process(path,drafts,"sample",5)
            self.assertEqual(load_process(path),(drafts,"sample",5))
    def test_incomplete_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"draft.json"
            save_process(path,[PageDraft("Directory")],"full",5)
            self.assertEqual(load_process(path)[0],[PageDraft("Directory")])
    def test_invalid_version(self):
        with self.assertRaises(ValueError):
            decode_process({"version":2})
    def test_invalid_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"bad.json"
            path.write_text("not json")
            with self.assertRaises(ValueError):
                load_process(path)
    def test_size_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"large.json"
            path.write_bytes(b"x"*(MAX_BYTES+1))
            with self.assertRaises(ValueError):
                load_process(path)
    def test_invalid_save_preserves_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"process.json"
            save_process(path,[PageDraft("Directory")],"full",5)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                save_process(path,[PageDraft("Directory", "https://user:pass@example.com")],"full",5)
            self.assertEqual(path.read_bytes(),before)


    def test_three_stage_roundtrip_and_links(self):
        from universal_scraper_builder.core.process_plan import build_stages
        from universal_scraper_builder.core.workflow import run_workflow
        from universal_scraper_builder.core.fetch import FetchedPage
        from threading import Event
        root = PageDraft("Directory", "https://example.com/", fields=[validate_field("book","a","href",True)], container="article")
        child = PageDraft("Details", "https://example.com/book", fields=[validate_field("category","a","href",True)],source_field="book")
        leaf = PageDraft("Category", "https://example.com/category", fields=[validate_field("title","h1")],source_field="category")
        drafts = [root,child,leaf]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"process.json"
            save_process(path,drafts,"full",5)
            self.assertEqual(load_process(path),(drafts,"full",5))
        stages = build_stages(drafts)
        self.assertEqual(stages[2].source_stage,stages[1].id)
        for stage in stages:
            stage.request_delay = 0
        pages = {root.url:'<article><a href="/book">Book</a></article>',child.url:'<a href="/category">Category</a>',leaf.url:'<h1>Category</h1>'}
        def fetcher(url, mode, **kwargs):
            return FetchedPage(url,pages[url],200,mode)
        report = run_workflow(stages,Event(),fetcher=fetcher)
        self.assertEqual([len(s["records"]) for s in report["stages"]],[1,1,1])
        self.assertEqual(report["stages"][2]["records"][0]["parent_id"],report["stages"][1]["records"][0]["id"])

    def test_stage_limit(self):
        from universal_scraper_builder.core.process_plan import build_stages
        with self.assertRaises(ValueError):
            build_stages([PageDraft("Directory")]*6)

    def test_third_stage_invalid_source(self):
        from universal_scraper_builder.core.process_plan import build_stages
        root = PageDraft("Directory","https://example.com/",fields=[validate_field("book","a","href",True)])
        child = PageDraft("Details","https://example.com/book",fields=[validate_field("title","h1")],source_field="book")
        leaf = PageDraft("Category","https://example.com/category",fields=[validate_field("title","h1")],source_field="book")
        with self.assertRaises(ValueError):
            build_stages([root,child,leaf])

    def test_three_stage_export(self):
        from universal_scraper_builder.core.process_plan import build_stages
        from universal_scraper_builder.core.workflow_export import generate_workflow_script
        root = PageDraft("Directory","https://example.com/",fields=[validate_field("book","a","href",True)])
        child = PageDraft("Details","https://example.com/book",fields=[validate_field("category","a","href",True)],source_field="book")
        leaf = PageDraft("Category","https://example.com/category",fields=[validate_field("title","h1")],source_field="category")
        compile(generate_workflow_script(build_stages([root,child,leaf])), "export.py", "exec")


    def test_cleanup_roundtrip_and_workflow(self):
        from universal_scraper_builder.core.process_plan import build_stages
        from universal_scraper_builder.core.analyzer import page_result
        f = validate_field("title","h1","text",False,[{"op":"remove","a":"...more"},{"op":"strip"}])
        drafts = [PageDraft("Directory","https://example.com/",fields=[f])]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"cleanup.json"
            save_process(path,drafts,"full",5)
            self.assertEqual(load_process(path),(drafts,"full",5))
        stage = build_stages(drafts)[0]
        self.assertEqual(page_result("<h1>Example ...more</h1>",drafts[0].url,stage.config.selectors)["data"],{"title":["Example"]})

    def test_cleanup_rejects_custom_code(self):
        with self.assertRaises(ValueError):
            validate_field("title","h1","text",False,[{"op":"custom_python","code":"def transform(value): return value"}])

    def test_cleanup_bad_split(self):
        with self.assertRaises(ValueError):
            validate_field("title","h1","text",False,[{"op":"split","a":" ","b":"invalid"}])

    def test_cleanup_export_configuration(self):
        from universal_scraper_builder.core.process_plan import build_stages
        from universal_scraper_builder.core.workflow_export import generate_workflow_script
        steps = [{"op":"replace","a":"old","b":"new"}]
        draft = PageDraft("Directory","https://example.com/",fields=[validate_field("title","h1","text",False,steps)])
        source = generate_workflow_script(build_stages([draft]))
        namespace = {"__name__":"test"}
        exec(compile(source,"export.py","exec"),namespace)
        stage = namespace["stages_from_data"](namespace["CONFIG"])[0]
        self.assertEqual(stage.config.selectors["title"]["transformations"],steps)
        self.assertEqual(namespace["page_result"]("<h1>old</h1>",draft.url,stage.config.selectors)["data"],{"title":["new"]})


    def test_output_format_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"process.json"
            drafts = [PageDraft("Directory")]
            save_process(path,drafts,"full",5,"nested")
            self.assertEqual(load_process(path,include_output=True),(drafts,"full",5,"nested"))
            self.assertEqual(load_process(path),(drafts,"full",5))

    def test_output_formats_and_export_parity(self):
        from universal_scraper_builder.core.process_plan import build_stages
        from universal_scraper_builder.core.process_output import format_process_report
        from universal_scraper_builder.core.workflow_export import generate_workflow_script
        root = PageDraft("Directory","https://example.com/",fields=[validate_field("book","a","href",True)])
        child = PageDraft("Details","https://example.com/book",fields=[validate_field("title","h1")],source_field="book")
        stages = build_stages([root,child])
        report = {"status":"completed","stages":[
            {"id":stages[0].id,"name":"Directory","records":[{"id":"r1","parent_id":None,"url":root.url,"data":{"book":[child.url]}},{"id":"r2","parent_id":None,"url":root.url,"data":{"book":[]}}]},
            {"id":stages[1].id,"name":"Details","inputs":1,"processed":1,"errors":[],"records":[{"id":"d1","parent_id":"r1","url":child.url,"data":{"title":["One"]}},{"id":"d2","parent_id":"r1","url":child.url,"data":{"title":["Two"]}}]}]}
        for mode in ("staged","combined","nested"):
            expected = format_process_report(report,stages,mode)
            namespace = {"__name__":"test"}
            exec(compile(generate_workflow_script(stages,mode),"export.py","exec"),namespace)
            self.assertEqual(namespace["format_process_report"](report,stages,mode),expected)
            self.assertEqual(expected["coverage"][0]["discovered"],1)
            if mode != "staged":
                self.assertEqual(len(expected["records"]),2)
        combined = format_process_report(report,stages,"combined")
        self.assertEqual(combined["records"][0]["linked_fields"]["2:Details:title"],[["One"],["Two"]])
        nested = format_process_report(report,stages,"nested")
        self.assertEqual(len(nested["records"][0]["children"]),2)
        self.assertEqual(nested["records"][1]["children"],[])

    def test_invalid_output_format(self):
        from universal_scraper_builder.core.process_output import format_process_report
        with self.assertRaises(ValueError):
            format_process_report({},[],"invalid")
