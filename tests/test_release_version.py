import unittest
import re
import subprocess
import sys
from pathlib import Path
from universal_scraper_builder.version import APP_NAME,VERSION,version_string,window_title,version_line
from universal_scraper_builder.__main__ import main
from contextlib import redirect_stdout
from io import StringIO

class ReleaseVersionTests(unittest.TestCase):
    def test_numeric_version(self):
        self.assertRegex(VERSION,r"^\d+\.\d+\.\d+$")
    def test_display_version(self):
        self.assertTrue(version_string().startswith(VERSION))
    def test_title(self):
        self.assertIn(APP_NAME,window_title())
        self.assertIn(version_string(),window_title())
    def test_cli(self):
        output=StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["main.py","--version"]),0)
        self.assertEqual(output.getvalue().strip(),version_line())
    def test_cli_subprocess(self):
        result=subprocess.run([sys.executable,"-m","universal_scraper_builder","--version"],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout.strip(),version_line())
