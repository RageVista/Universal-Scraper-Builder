import unittest
from threading import Event
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from universal_scraper_builder.core.workflow import Stage, run_workflow, validate_stages
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.fetch import FetchedPage
from universal_scraper_builder.core.storage import ConfigStore
from universal_scraper_builder.core.workflow_export import generate_workflow_script

class NavigationWorkflowTests(unittest.TestCase):
    def stage(self):
        return Stage("Directory",SiteConfig("test","https://example.org/",fetch_mode="selenium",
            selectors={"name":{"selector":"h2","attribute":"text","value_type":"text"}},record_container="article"),
            request_delay=0,navigation={"mode":"next","selector":"#next"})
    def test_browser_records_and_export_parity(self):
        stage=self.stage()
        pages=[FetchedPage("https://example.org/","<article><h2>One</h2></article>",None,"selenium"),
               FetchedPage("https://example.org/2","<article><h2>Two</h2></article>",None,"selenium")]
        with patch("universal_scraper_builder.core.workflow_navigation.stage_browser_pages",return_value=(p for p in pages)):
            native=run_workflow([stage],Event())
        ns={"__name__":"export_test"}
        exec(generate_workflow_script([stage]),ns)
        ns["stage_browser_pages"]=lambda *a,**kw:(p for p in pages)
        self.assertEqual(native,ns["run_workflow"](ns["stages_from_data"](ns["CONFIG"]),Event()))
        self.assertEqual(len(native["stages"][0]["records"]),2)
    def test_store_roundtrip(self):
        with TemporaryDirectory() as root:
            store=ConfigStore(Path(root)/"test.db")
            s=self.stage()
            store.save_workflow("test",[s])
            self.assertEqual(store.load_workflow("test")[0].navigation,s.navigation)
    def test_requires_selenium(self):
        s=self.stage()
        s.config.fetch_mode="requests"
        self.assertTrue(validate_stages([s]))
    def test_growth_final_snapshot(self):
        from universal_scraper_builder.core.workflow_navigation import stage_browser_pages
        s=self.stage()
        s.navigation={"mode":"scroll","marker":"article"}
        pages=[FetchedPage("https://example.org/","one",None,"selenium"),FetchedPage("https://example.org/","one two",None,"selenium")]
        with patch("universal_scraper_builder.core.workflow_navigation.navigate_growth",return_value=iter(pages)):
            self.assertEqual(list(stage_browser_pages(s,s.config.start_url,Event(),lambda m:None)),pages[-1:])
