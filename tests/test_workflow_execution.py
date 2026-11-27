import unittest
from threading import Event
from tempfile import TemporaryDirectory
from pathlib import Path
from universal_scraper_builder.core.workflow import snapshot, run_workflow
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.fetch import FetchedPage, decode_html
from universal_scraper_builder.core.storage import ConfigStore
from universal_scraper_builder.core.generator import generate_script
from requests import Response

class WorkflowExecutionTests(unittest.TestCase):
    def test_execution_and_persistence(self):
        a = snapshot(SiteConfig("Directory", "https://example.org/", selectors={"link":{"selector":"a","attribute":"href","value_type":"url"}},record_container="article"),"Directory")
        b = snapshot(SiteConfig("Detail", "https://example.org/a", selectors={"title":{"selector":"h1","attribute":"text"}}),"Detail")
        b.source_stage, b.source_field, b.max_inputs = a.id, "link", 1
        calls=[]
        def fake(url, mode, cancel):
            calls.append(url)
            return FetchedPage(url, '<article><a href="/a">A</a></article><article><a href="/b">B</a></article>' if url.endswith("/") else "<h1>A</h1>",200,mode)
        result=run_workflow([a,b],Event(),fetcher=fake)
        self.assertEqual(len(calls),2)
        self.assertEqual(result["stages"][1]["records"][0]["parent_id"],result["stages"][0]["records"][0]["id"])
        with TemporaryDirectory() as tmp:
            store=ConfigStore(Path(tmp)/"db.sqlite")
            store.save_workflow("Test",[a,b])
            self.assertEqual(store.load_workflow("Test"),[a,b])

    def test_utf8(self):
        response=Response()
        response.headers["Content-Type"]="text/html"
        response._content='<meta charset="utf-8"><p>£51.77</p>'.encode()
        self.assertIn("£51.77",decode_html(response))
        ns={"__name__":"test"}
        exec(generate_script(SiteConfig("x","https://example.org")),ns)
        self.assertEqual(ns["decode_html"](response),decode_html(response))
