import unittest
from threading import Event
from universal_scraper_builder.core.workflow import record_quality, run_workflow
from universal_scraper_builder.core.process_plan import PageDraft, build_stages
from universal_scraper_builder.core.following_process import validate_field
from universal_scraper_builder.core.fetch import FetchedPage
from universal_scraper_builder.core.workflow_export import generate_workflow_script
from universal_scraper_builder.core.process_storage import save_process, load_process
from pathlib import Path
import tempfile

class RecordQualityTests(unittest.TestCase):
    def test_empty_and_required(self):
        rows = [{"data":{"name": [], "url": []}}, {"data":{"name":["A"],"url":[]}}, {"data":{"name":[],"url":["https://example.com/b"]}}]
        kept,q = record_quality(rows, ["name","url"], True, ["url"])
        self.assertEqual(kept, rows[2:])
        self.assertEqual(q, {"candidates":3,"retained":1,"empty":1,"missing_required":2,"filtered":2,"field_matches":{"name":1,"url":1}})

    def test_default_keeps_empty(self):
        rows = [{"data":{"name":["   "]}}]
        self.assertEqual(record_quality(rows, ["name"])[0], rows)

    def test_filter_before_link_scheduling_and_export(self):
        root = PageDraft("Directory","https://example.com/",fields=[validate_field("name","h2"),validate_field("url","a","href",True)],container="article",skip_empty_records=True,required_fields=["name"])
        child = PageDraft("Details","https://example.com/b",fields=[validate_field("name","h1")],source_field="url")
        stages = build_stages([root,child])
        for s in stages: s.request_delay=0
        pages={root.url:'<article></article><article><a href="/a">A</a></article><article><h2>B</h2><a href="/b">B</a></article>',child.url:'<h1>B</h1>'}
        def fetcher(url, mode, **kwargs): return FetchedPage(url,pages[url],200,mode)
        report=run_workflow(stages,Event(),fetcher=fetcher)
        self.assertEqual(report["stages"][0]["quality"]["filtered"],2)
        self.assertEqual(report["stages"][1]["inputs"],1)
        self.assertEqual(report["stages"][1]["records"][0]["parent_id"],report["stages"][0]["records"][0]["id"])
        ns={"__name__":"test"}
        exec(generate_workflow_script(stages,"nested"),ns)
        self.assertEqual(ns["run_workflow"](ns["stages_from_data"](ns["CONFIG"]),Event(),fetcher=fetcher),report)

    def test_persistence(self):
        draft=PageDraft("Directory","https://example.com/",fields=[validate_field("name","h1")],skip_empty_records=True,required_fields=["name"])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"process.json"
            save_process(p,[draft],"full",5)
            self.assertEqual(load_process(p)[0],[draft])
