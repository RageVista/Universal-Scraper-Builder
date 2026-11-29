import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from universal_scraper_builder.core.diagnostic_report import build_diagnostic_report,diagnostic_report_html,write_diagnostic_report

class ReportTests(unittest.TestCase):
    def test_privacy(self):
        f=[{"outcome":"error","duration_ms":2,"requested_url":"https://private/path?token=secret","request_headers":{"Cookie":"secret"},"error_message":"secret"}]
        t=[{"kind":"stage","name":"secret","run_id":"a","stage_id":"x","elapsed_ms":0},{"kind":"stage_end","name":"secret","run_id":"a","stage_id":"x","elapsed_ms":1,"status":"completed"}]
        report=build_diagnostic_report(f,t)
        self.assertNotIn("secret",json.dumps(report))
        self.assertNotIn("private",json.dumps(report))
        self.assertEqual(report["performance"]["total"],1)

    def test_sections(self):
        r=build_diagnostic_report([],[],["performance"])
        self.assertIn("performance",r)
        self.assertNotIn("fetch_history",r)
        self.assertNotIn("environment",r)

    def test_empty(self):
        r=build_diagnostic_report([],[])
        self.assertEqual(r["fetch_count"],0)
        self.assertIsNone(r["performance"]["success_rate"])

    def test_html_escapes(self):
        html=diagnostic_report_html({"text":"<script>alert(1)</script>"})
        self.assertNotIn("<script>",html)
        self.assertIn("&lt;script&gt;",html)

    def test_files(self):
        r=build_diagnostic_report([],[])
        with TemporaryDirectory() as temp:
            p=Path(temp)/"report.json"
            write_diagnostic_report(p,r,"json")
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")),r)
            p=p.with_suffix(".html")
            write_diagnostic_report(p,r,"html")
            self.assertIn("Diagnostic report",p.read_text(encoding="utf-8"))
