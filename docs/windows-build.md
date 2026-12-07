# Windows development executable build

Use 64-bit Windows Python 3.12+ in the existing virtual environment. Close previous builds first. From repository root:

```powershell
python -m pip install -r requirements-build.txt
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
```

ExecutionPolicy Bypass applies only to this PowerShell process; inspect the tracked script before running. Alternatively run the script directly if local policy permits. The build replaces the existing generated dist/UniversalScraperBuilder directory; do not store personal data in dist.

The spec uses PyInstaller Qt hooks, explicit WebEngine imports, Selenium package data and binaries, no UPX, and a visible console for diagnostics. Output dist/UniversalScraperBuilder/UniversalScraperBuilder.exe plus _internal dependencies. Keep the whole folder. This is not a single-file or signed release. Chrome is external for Selenium; Selenium Manager may need network access to obtain a compatible driver. Build script checks required Qt/Selenium files and compares source and frozen --version output. No automatic website scan.

## Smoke test

Close source application first. Launch the EXE from PowerShell; Settings About should report Packaged and version 1.1.0 (P11.9). Record actual data directory; P10.3 uses a shared stable path. See [application data](application-data.md) for first-run legacy copy. Use bundled Books demo for fresh data; validate/run 65 records and zero errors. Test Visual Inspector on public sandbox; test Selenium on authorized sandbox if Chrome installed. Verify export, close/reopen and capture console errors. Data path migration is implemented; see the [isolated Windows test](clean-windows-test.md).

PyInstaller documentation: https://pyinstaller.org/en/stable/usage.html and https://pyinstaller.org/en/stable/hooks.html.

For WebEngine troubleshooting, launch the executable with --browser-software to disable browser GPU acceleration. Normal mode remains default; sandbox and HTTPS checks unchanged. The flag may be combined with --data-dir. Progress and renderer diagnostics are logged. Intermittent freezes are not guaranteed resolved.

## Application branding and exporter resources

The build generates a seven-size ICO from the tracked SVG before PyInstaller. The SVG is bundled for Qt and the About screen. Core Python sources are explicitly included for standalone script generation in frozen mode. Verify icon in Explorer, title bar, taskbar and About, and generate/export a teaching script from the packaged GUI. These checks passed in user-run RC validation; repeat on the final version.
