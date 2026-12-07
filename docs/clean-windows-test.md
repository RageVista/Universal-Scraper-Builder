# P10.4 — Isolated Windows smoke test

This test relocates the entire onedir bundle into a unique temporary directory with spaces, uses a separate working directory and a fresh explicit data directory. It removes common Python and Qt development environment variables and limits PATH for the child process, restoring the parent environment afterwards. This is a same-machine isolation test, not proof of compatibility on a computer without Python or Qt. No files are deleted automatically. Close running applications first.

Build from the existing virtual environment using scripts/build_windows.ps1, then run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\test_clean_windows.ps1
```

Optional separate software rendering run: append -BrowserSoftware. Each invocation creates a new test root. The script checks the frozen version with a 30-second timeout, launches the GUI with --data-dir, checks isolated databases/log after normal exit and reopens the same directory. Test data and version outputs are retained. The GUI test waits for you to close it normally; if it freezes, record the console and terminate only that test instance using Task Manager.

## First launch

- Settings About: Runtime Packaged, milestone P11.8, version 1.1.0-rc1 and data directory matching the printed Test Data path.
- Fresh saved workflow list; load bundled Books demo, validate/run 60 directory plus five detail records, zero errors. Save as Clean Windows Demo.
- Export results and standalone script to the test root (standalone scripts still require Python and dependencies to execute).
- Visual Inspector: load Books sandbox, inspect a book element, highlight matches and Stop Browser. Selenium: test Chrome if installed; external browser/driver access remains required.
- Change appearance or a preference, save; create custom template and backup outside Test Data. Verify no unexpected errors; close.
- On reopening verify workflow, preference, template and history persistence, then close.
- Check normal source data remains unchanged. Review the test root and logs, retain evidence; manually remove only the unique test root when no longer needed.

## Independent machine

Copy the complete distribution folder to Windows Sandbox (if supported/configured) or a separate compatible 64-bit Windows PC/VM without Python, PyCharm or Qt installed. Do not copy personal data. From PowerShell in the copied folder, run:

```powershell
.\UniversalScraperBuilder.exe --version
.\UniversalScraperBuilder.exe --data-dir "$env:TEMP\USB-Independent-Test"
```

Use a fresh directory name if that path already exists. Repeat first launch and persistence checks. Chrome installation and network access may be needed for Selenium and live sandbox. Record OS, architecture and actual results; if no clean machine is available, explicitly mark independent validation pending rather than treating same-machine isolation as equivalent. No public release, signing or installer yet.
