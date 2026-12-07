import unittest
from threading import Event
from pathlib import Path
import tempfile
from universal_scraper_builder.core.process_plan import PageDraft, build_stages
from universal_scraper_builder.core.following_process import validate_field
from universal_scraper_builder.core.process_storage import save_process, load_process
from universal_scraper_builder.core.workflow import run_workflow
from universal_scraper_builder.core.fetch import FetchedPage
from universal_scraper_builder.core.workflow_export import generate_workflow_script

HTML = '<section class="group"><h2>Black</h2><article><a href="/a">A</a></article><article></article></section><section class="group"><h2>Color</h2><article><a href="/b">B</a></article></section>'

class ParentGroupTests(unittest.TestCase):
    def draft(self):
        return PageDraft("Directory","https://example.com/",fields=[validate_field("style","h2"),validate_field("url","a","href",True)],container="article",parent_group="section.group",inherited_fields=["style"],required_fields=["url"])

    def test_inherited_values_and_export(self):
        stages=build_stages([self.draft()])
        stages[0].request_delay=0
        def fetcher(url,mode,**kwargs): return FetchedPage(url,HTML,200,mode)
        report=run_workflow(stages,Event(),fetcher=fetcher)
        self.assertEqual([r["data"]["style"] for r in report["stages"][0]["records"]],[["Black"],["Color"]])
        self.assertEqual(report["stages"][0]["quality"]["filtered"],1)
        ns={"__name__":"test"}
        exec(generate_workflow_script(stages,"nested"),ns)
        self.assertEqual(ns["run_workflow"](ns["stages_from_data"](ns["CONFIG"]),Event(),fetcher=fetcher),report)

    def test_persistence(self):
        draft=self.draft()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"process.json"
            save_process(p,[draft],"full",5)
            self.assertEqual(load_process(p)[0],[draft])

    def test_missing_parent_config(self):
        draft=self.draft()
        draft.parent_group=""
        with self.assertRaises(ValueError): build_stages([draft])

    def test_no_cross_group_fallback(self):
        from universal_scraper_builder.core.analyzer import page_result
        s=build_stages([self.draft()])[0]
        result=page_result(HTML+'<article><a href="/c">C</a></article>',s.config.start_url,s.config.selectors,s.config.record_container,parent_group=s.parent_group,inherited_fields=s.inherited_fields)
        self.assertEqual(result["records"][-1]["style"],[])
        self.assertIn("parent_group",result["errors"])
