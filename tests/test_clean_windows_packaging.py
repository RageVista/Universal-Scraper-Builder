import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CleanWindowsPackagingTests(unittest.TestCase):
    def setUp(self):
        self.script = (ROOT / "scripts/test_clean_windows.ps1").read_text(encoding="utf-8")

    def test_unique_test_root(self):
        self.assertIn("[guid]::NewGuid()", self.script)
        self.assertIn("[IO.Path]::GetTempPath()", self.script)
    def test_relocated_bundle_and_working_directory(self):
        self.assertIn("Copy-Item -LiteralPath $Source -Destination $Bundle -Recurse", self.script)
        self.assertIn("$Info.WorkingDirectory = $Work", self.script)
    def test_environment_restored(self):
        for token in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "QT_PLUGIN_PATH", "finally", "$Saved[$Name]"):
            self.assertIn(token, self.script)
    def test_isolated_data(self):
        self.assertIn("--data-dir", self.script)
        self.assertIn("Test Data", self.script)
        self.assertNotIn("Remove-Item", self.script)
    def test_version_timeout_and_exit(self):
        self.assertIn("WaitForExit(30000)", self.script)
        self.assertIn("$Process.ExitCode", self.script)
        self.assertIn("[System.Diagnostics.Process]::Start($Info)", self.script)
        self.assertIn("ReadToEndAsync()", self.script)
        self.assertIn('$Text -cne "Universal Scraper Builder 1.0.0-rc.1 (P10.5)"', self.script)
        self.assertNotIn("$Process.Refresh()", self.script)
    def test_browser_option(self):
        self.assertIn("--browser-software", self.script)
        self.assertIn("$BrowserSoftware", self.script)
