import unittest
from unittest.mock import patch,Mock
from threading import Event
from universal_scraper_builder.core.fetch import (fetch,fetch_events,clear_fetch_events,diagnostic_url,diagnostic_headers,record_fetch_event)
import requests

class FetchDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        clear_fetch_events()
    def tearDown(self):
        clear_fetch_events()
    def response(self,status=200):
        r=Mock()
        r.url="https://example.org/final?secret=abc"
        r.status_code=status
        r.content=b"<h1>Test</h1>"
        r.headers={"Content-Type":"text/html; charset=utf-8","Set-Cookie":"secret"}
        r.request.headers={"Authorization":"secret","Cookie":"secret","Content-Type":"text/html"}
        r.history=[]
        if status>=400:
            r.raise_for_status.side_effect=requests.HTTPError("HTTP failure")
        return r
    def test_success(self):
        with patch("universal_scraper_builder.core.fetch.requests.Session") as session:
            session.return_value.__enter__.return_value.get.return_value=self.response()
            page=fetch("https://example.org/start?token=abc")
        event=fetch_events()[0]
        self.assertEqual(page.status_code,200)
        self.assertEqual(event["outcome"],"success")
        self.assertEqual(event["body_bytes"],13)
        self.assertNotIn("abc",str(event))
        self.assertNotIn("secret",str(event))
    def test_http_failure(self):
        with patch("universal_scraper_builder.core.fetch.requests.Session") as session:
            session.return_value.__enter__.return_value.get.return_value=self.response(404)
            with self.assertRaises(requests.HTTPError):
                fetch("https://example.org/missing")
        self.assertEqual(fetch_events()[0]["status_code"],404)
        self.assertEqual(fetch_events()[0]["outcome"],"error")
    def test_cancelled(self):
        cancel=Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            fetch("https://example.org/",cancel=cancel)
        self.assertEqual(fetch_events()[0]["outcome"],"cancelled")
    def test_redaction(self):
        self.assertEqual(diagnostic_url("https://user:pass@example.org:8443/path?q=secret#fragment"),"https://example.org:8443/path?[redacted]")
        self.assertEqual(diagnostic_headers({"Cookie":"private","Authorization":"private","Content-Type":"text/html"}),{"Content-Type":"text/html"})
    def test_bounded_history(self):
        for i in range(510):
            record_fetch_event({"value":i})
        rows=fetch_events()
        self.assertEqual(len(rows),500)
        self.assertEqual(rows[0]["value"],10)
        rows[0]["value"]=-1
        self.assertEqual(fetch_events()[0]["value"],10)
    def test_network_error(self):
        with patch("universal_scraper_builder.core.fetch.requests.Session") as session:
            session.return_value.__enter__.return_value.get.side_effect=requests.Timeout("private details")
            with self.assertRaises(requests.Timeout):
                fetch("https://example.org/")
        self.assertEqual(fetch_events()[0]["error_type"],"Timeout")
        self.assertIsNone(fetch_events()[0]["status_code"])
        self.assertNotIn("private details",str(fetch_events()))
