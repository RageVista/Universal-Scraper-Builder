import ast
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class WindowsPackagingTests(unittest.TestCase):
    def test_spec_syntax(self):
        ast.parse((ROOT/"packaging/UniversalScraperBuilder.spec").read_text(encoding="utf-8"))
    def test_onedir_diagnostic(self):
        s=(ROOT/"packaging/UniversalScraperBuilder.spec").read_text(encoding="utf-8")
        for marker in ("COLLECT(","exclude_binaries=True","console=True","upx=False"):
            self.assertIn(marker,s)
    def test_webengine_and_selenium(self):
        s=(ROOT/"packaging/UniversalScraperBuilder.spec").read_text(encoding="utf-8")
        for marker in ("PySide6.QtWebEngineWidgets",'collect_data_files("selenium")','collect_dynamic_libs("selenium")'):
            self.assertIn(marker,s)
    def test_build_checks(self):
        s=(ROOT/"scripts/build_windows.ps1").read_text(encoding="utf-8")
        for marker in ("$LASTEXITCODE","QtWebEngineProcess.exe","selenium-manager.exe","--version","finally"):
            self.assertIn(marker,s)
    def test_build_requirements(self):
        s=(ROOT/"requirements-build.txt").read_text(encoding="utf-8")
        self.assertIn("-r requirements.txt",s)
        self.assertIn("pyinstaller",s.lower())
