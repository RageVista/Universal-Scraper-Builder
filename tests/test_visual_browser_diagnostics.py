import os
import unittest
from unittest.mock import patch
from universal_scraper_builder.__main__ import configure_browser_mode

class BrowserDiagnosticsTests(unittest.TestCase):
    def test_normal_mode_unchanged(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(configure_browser_mode(["main.py"]), ["main.py"])
            self.assertNotIn("QTWEBENGINE_CHROMIUM_FLAGS", os.environ)

    def test_software_mode(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(configure_browser_mode(["main.py", "--browser-software"]), ["main.py"])
            self.assertEqual(os.environ["QTWEBENGINE_CHROMIUM_FLAGS"], "--disable-gpu")

    def test_preserve_flags(self):
        with patch.dict(os.environ, {"QTWEBENGINE_CHROMIUM_FLAGS": "--enable-logging"}):
            configure_browser_mode(["main.py", "--browser-software"])
            self.assertEqual(os.environ["QTWEBENGINE_CHROMIUM_FLAGS"], "--enable-logging --disable-gpu")

    def test_no_duplicate(self):
        with patch.dict(os.environ, {"QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu"}):
            configure_browser_mode(["main.py", "--browser-software"])
            self.assertEqual(os.environ["QTWEBENGINE_CHROMIUM_FLAGS"], "--disable-gpu")
