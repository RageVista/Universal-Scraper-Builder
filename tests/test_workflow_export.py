import unittest
import tempfile
import subprocess
import sys
import zipfile
from pathlib import Path
from threading import Event
from universal_scraper_builder.core.models import SiteConfig
from universal_scraper_builder.core.workflow import snapshot
from universal_scraper_builder.core.workflow_export import generate_workflow_script, export_workflow

class WorkflowExportTests(unittest.TestCase):
    def stages(self):
        a = snapshot(SiteConfig("Directory", "https://example.org/", selectors={"link":{"selector":"a","attribute":"href","value_type":"url"}}, record_container="article"), "Directory")
        b = snapshot(SiteConfig("Detail", "https://example.org/a", selectors={"title":"h1"}), "Detail")
        b.source_stage, b.source_field = a.id, "link"
        a.request_delay = b.request_delay = 0
        return [a,b]

    def test_standalone_execution(self):
        ns = {"__name__":"export_test"}
        exec(generate_workflow_script(self.stages()), ns)
        stages = ns["stages_from_data"](ns["CONFIG"])
        def fake(url, mode, cancel):
            html = '<article><a href="/a">A</a></article>' if url.endswith("/") else "<h1>Title</h1>"
            return ns["FetchedPage"](url, html, 200, mode)
        report = ns["run_workflow"](stages, Event(), fetcher=fake)
        self.assertEqual(report["status"], "completed")
        parent, child = [s["records"][0] for s in report["stages"]]
        self.assertEqual(child["parent_id"], parent["id"])
        self.assertEqual(child["data"]["title"], ["Title"])

    def test_modular_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            export_workflow(self.stages(), p/"scraper.zip", modular=True)
            with zipfile.ZipFile(p/"scraper.zip") as archive:
                archive.extractall(p/"project")
            result = subprocess.run([sys.executable, "main.py", "--help"], cwd=p/"project", capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("--workers", result.stdout)

    def test_standalone_cli(self):
        import ast
        script = generate_workflow_script(self.stages())
        self.assertFalse(any(isinstance(node, ast.ImportFrom) and node.level
                             for node in ast.walk(ast.parse(script))))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "scraper.py").write_text(script, encoding="utf-8")
            result = subprocess.run([sys.executable, "-I", "scraper.py", "--help"],
                                    cwd=p, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("--workers", result.stdout)

    def test_export_recovery_dependencies(self):
        import requests
        from unittest.mock import patch
        ns = {"__name__": "export_test"}
        exec(generate_workflow_script(self.stages()), ns)
        stages = ns["stages_from_data"](ns["CONFIG"])
        calls = []
        def fake(url, mode, cancel):
            calls.append(url)
            if len(calls) == 1:
                raise requests.Timeout()
            html = '<article><a href="/a">A</a></article>' if url.endswith("/") else "<h1>Title</h1>"
            return ns["FetchedPage"](url, html, 200, mode)
        with patch.object(Event, "wait", return_value=False):
            report = ns["run_workflow"](stages, Event(), fetcher=fake)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(len(calls), 3)
        self.assertTrue(any(row.get("status") == "Recovered" for row in ns["timeline_events"]()))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scraper.zip"
            export_workflow(self.stages(), path, modular=True)
            with zipfile.ZipFile(path) as archive:
                self.assertIn("core/recovery.py", archive.namelist())
                self.assertIn("core/timeline.py", archive.namelist())
