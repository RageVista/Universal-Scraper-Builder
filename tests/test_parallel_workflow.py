import unittest
from threading import Event, Barrier
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import snapshot, run_workflow
from universal_scraper_builder.core.fetch import FetchedPage

class ParallelTests(unittest.TestCase):
    def stages(self):
        a = snapshot(SiteConfig("Directory","https://example.org/",selectors={"link":{"selector":"a","attribute":"href","value_type":"url"}},record_container="article"),"Directory")
        b = snapshot(SiteConfig("Detail","https://example.org/a",selectors={"title":"h1"}),"Detail")
        b.source_stage, b.source_field = a.id, "link"
        a.request_delay = b.request_delay = 0
        b.workers = 2
        return a,b

    def test_concurrent_order_and_parent(self):
        a,b = self.stages()
        barrier = Barrier(2, timeout=5)
        def fake(url,mode,cancel):
            if url.endswith("/"):
                html = '<article><a href="/a">A</a></article><article><a href="/b">B</a></article>'
            else:
                barrier.wait()
                html = "<h1>" + url[-1] + "</h1>"
            return FetchedPage(url,html,200,mode)
        events = []
        report = run_workflow([a,b],Event(),fetcher=fake,monitor=events.append)
        self.assertEqual(report["status"],"completed")
        parents, children = [s["records"] for s in report["stages"]]
        self.assertEqual([r["data"]["title"] for r in children],[["a"],["b"]])
        self.assertEqual([r["parent_id"] for r in children],[r["id"] for r in parents])
        self.assertTrue(any(e["kind"]=="stage" and e["workers"]==2 for e in events))

    def test_stop_prevents_more_inputs(self):
        a,b = self.stages()
        b.workers = 1
        cancel = Event()
        calls=[]
        def fake(url,mode,cancel):
            calls.append(url)
            if not url.endswith("/"):
                cancel.set()
            return FetchedPage(url,'<article><a href="/a">A</a></article><article><a href="/b">B</a></article>',200,mode)
        result = run_workflow([a,b],cancel,fetcher=fake)
        self.assertEqual(result["status"],"stopped")
        self.assertEqual(len(calls),2)
