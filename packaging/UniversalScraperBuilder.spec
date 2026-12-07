# Windows onedir diagnostic build. Execute via scripts/build_windows.ps1.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

root = Path(SPECPATH).resolve().parent
a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    binaries=collect_dynamic_libs("selenium"),
    datas=collect_data_files("selenium") + [(str(root / "universal_scraper_builder/assets/app_icon.svg"), "universal_scraper_builder/assets")] + [(str(p), "universal_scraper_builder/core") for p in sorted((root / "universal_scraper_builder/core").glob("*.py"))],
    hiddenimports=["PySide6.QtSvg", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineCore",
                   "selenium.webdriver.chrome.webdriver", "selenium.webdriver.common.selenium_manager"],
    excludes=["PyQt5", "PyQt6", "PySide2"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True,
          name="UniversalScraperBuilder", debug=False, bootloader_ignore_signals=False,
          strip=False, upx=False, console=True, icon=str(root / "build/app_icon.ico"))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False,
               name="UniversalScraperBuilder")
