import unittest
from threading import Event
from unittest.mock import Mock
import requests
from universal_scraper_builder.core.recovery import fetch_with_recovery
from universal_scraper_builder.core.timeline import Timeline, timeline_events, clear_timeline
from universal_scraper_builder.core.workflow import snapshot, run_workflow
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.fetch import FetchedPage

class RecoveryTests(unittest.TestCase):
    def call(self, fetcher, mode="requests", cancel=None, notify=None):
        return fetch_with_recovery(fetcher,"https://example.org",mode,
            cancel or Event(),lambda: True,notify or Mock(),delay=0)

    def test_timeout_recovers(self):
        f=Mock(side_effect=[requests.Timeout(), "ok"])
        notify=Mock()
        self.assertEqual(self.call(f,notify=notify),"ok")
        self.assertEqual(f.call_count,2)
        notify.assert_called_with("Recovered","")

    def test_retry_exhausted(self):
        f=Mock(side_effect=requests.Timeout())
        with self.assertRaises(requests.Timeout):
            self.call(f)
        self.assertEqual(f.call_count,2)

    def test_404_not_retried(self):
        r=requests.Response()
        r.status_code=404
        f=Mock(side_effect=requests.HTTPError(response=r))
        with self.assertRaises(requests.HTTPError):
            self.call(f)
        self.assertEqual(f.call_count,1)

    def test_retry_after_not_retried(self):
        r=requests.Response()
        r.status_code=503
        r.headers["Retry-After"]="60"
        f=Mock(side_effect=requests.HTTPError(response=r))
        with self.assertRaises(requests.HTTPError):
            self.call(f)
        self.assertEqual(f.call_count,1)

    def test_selenium_not_retried(self):
        f=Mock(side_effect=requests.Timeout())
        with self.assertRaises(requests.Timeout):
            self.call(f,mode="selenium")
        self.assertEqual(f.call_count,1)

    def test_cancel_during_wait(self):
        cancel=Event()
        f=Mock(side_effect=requests.Timeout())
        with self.assertRaises(InterruptedError):
            self.call(f,cancel=cancel,notify=lambda *_:cancel.set())
        self.assertEqual(f.call_count,1)

class TimelineTests(unittest.TestCase):
    def setUp(self):
        clear_timeline()
    def tearDown(self):
        clear_timeline()

    def test_redaction_and_run_identity(self):
        a,b=Timeline(),Timeline()
        a.emit({"kind":"worker","url":"https://user:pass@example.org/?token=secret"})
        b.emit({"kind":"run","status":"Started"})
        rows=timeline_events()
        self.assertNotEqual(rows[0]["run_id"],rows[1]["run_id"])
        self.assertNotIn("secret",str(rows))
        self.assertNotIn("pass",str(rows))
        self.assertLess(rows[0]["sequence"],rows[1]["sequence"])

    def test_bounded_and_copy(self):
        t=Timeline()
        for i in range(2010):
            t.emit({"kind":"progress","done":i})
        rows=timeline_events()
        self.assertEqual(len(rows),2000)
        self.assertEqual(rows[0]["done"],10)
        rows[0]["done"]=-1
        self.assertEqual(timeline_events()[0]["done"],10)

    def test_workflow_integration(self):
        stage=snapshot(SiteConfig("Test","https://example.org",selectors={"title":"h1"}),"Test")
        report=run_workflow([stage],Event(),fetcher=lambda url,mode,cancel:FetchedPage(url,"<h1>OK</h1>",200,mode))
        rows=timeline_events()
        self.assertEqual(rows[0]["status"],"Started")
        self.assertEqual(rows[-1]["status"],report["status"])
        self.assertTrue(any(r["kind"]=="worker" for r in rows))

    def test_stage_context_and_completion(self):
        stage=snapshot(SiteConfig("Test","https://example.org",selectors={"title":"h1"}),"Test")
        stage.request_delay=0
        events=[]
        run_workflow([stage],Event(),fetcher=lambda url,mode,cancel:FetchedPage(url,"<h1>OK</h1>",200,mode),monitor=events.append)
        rows=timeline_events()
        self.assertTrue(all(r["stage_id"]==stage.id and r["name"]=="Test" for r in rows if r["kind"] in ("worker","progress","stage_end")))
        end=next(r for r in rows if r["kind"]=="stage_end")
        self.assertEqual((end["status"],end["done"],end["total"]),("completed",1,1))
        self.assertFalse(any(e["kind"]=="stage_end" for e in events))
