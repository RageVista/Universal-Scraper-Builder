# Universal Scraper Builder — 1.1.0

A standalone Python 3.12+ / PySide6 desktop application for discovering website structure, building configurable extraction workflows, testing selectors and exporting standalone Python scrapers.

**Current milestone:** P11.9 — Website Following Process. Release candidate passed 365 regression tests and 16 final Windows packaging checks (user-run). Final 1.1.0 passed all 14 release checks (user-run); approved for stable promotion. P11 development complete.

## Documentation

- [Development roadmap and phase index](docs/README.md)
- [Testing methodology](docs/testing-methodology.md)
- [P1 — Foundation](docs/phases/P01-foundation.md)
- [P2 — Visual selector builder](docs/phases/P02-visual-selector.md)
- [P3 — Multi-stage workflows](docs/phases/P03-workflows.md)
- [P4 — Advanced extraction](docs/phases/P04-extraction.md)
- [P5 — Browser navigation](docs/phases/P05-navigation.md)
- [P6 — Automatic analysis and verification](docs/phases/P06-automatic-analysis.md)
- [Release validation record](docs/releases/P06-validation.md)
- [P7 — Advanced debugging and diagnostics](docs/phases/P07-debugging.md)

- [P7 release validation record](docs/releases/P07-validation.md)

- [P8 — Portable integration drafts and offline review](docs/phases/P08-integration.md)
- [P8 release validation record](docs/releases/P08-validation.md)
- [Integration draft user guide](docs/integration-drafts.md)
- [P9 — GUI improvements and settings](docs/phases/P09-gui-settings.md)

- [P9 release validation](docs/releases/P09-validation.md)
- [Fresh-install Books demonstration](docs/books-demo.md)

- [P10 packaging roadmap](docs/phases/P10-release-packaging.md)

- [P11 Website Following Process](docs/phases/P11-website-following-process.md)
- [P11 release validation](docs/releases/P11-validation.md)

## Setup (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

Selenium requires Chrome and a compatible driver (normally Selenium Manager). Requests is the default.

Check the source application version without opening the GUI: `python main.py --version`.

Build a Windows development executable: [Windows build guide](docs/windows-build.md).

[Isolated Windows smoke testing](docs/clean-windows-test.md)

[Windows user guide](docs/windows-user-guide.md) · [P10 validation](docs/releases/P10-validation.md)

Create a local distribution after rebuilding: `python scripts/package_release.py`.

## Run regression tests

```powershell
python -m unittest discover -s tests -v
python -m compileall universal_scraper_builder
```

For browser fixtures, run from the repository root in a separate terminal:

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory tests/fixtures
```

## Quick start

1. Enter an authorized website URL and choose Requests or Selenium.
2. Open Automatic Website Analysis and click Analyse Website.
3. Select a repeated record candidate and detect fields/pagination, or discover related pages and suggest a workflow.
4. Review rules and apply the proposal. Use Workflow Builder to validate, configure and run it.
5. For supported Requests workflows, use Verify Fields / Test Standalone Scraper.
6. Save the configuration or workflow; use Python Code Preview / Export to export a single standalone workflow script.

![Automatic analysis workflow](docs/images/automatic-analysis.svg)

## Website Following Process

Teach a website using the embedded preview and named fields. Configure repeating records, pagination and up to five sequential linked stages. Save/Load Process retains the teaching draft; New / Clear Process resets only the in-memory draft. Right-click fields or stages in the Process tree to remove them with confirmation. Choose staged, combined or nested output and export a standalone Python workflow. No automatic website load when opening saved configurations. Test Website Connection checks the selected fetch method separately. Optional per-stage empty-record filtering, required fields and field-match statistics help assess extraction quality. Configure an enclosing parent group and inherited fields for two-level same-page layouts. Mark a child-specific field as required to exclude placeholders that inherit a heading.

## Scope and safety

The application discovers metadata and URL references; image files are not downloaded. Heuristic suggestions require review. Image URLs are not guaranteed full-resolution or live. Only use authorized sites, respect site rules and access controls, and do not attempt to bypass challenges. Manual browser sign-in is supported for authorized sessions; automatic verification currently excludes browser sessions and custom Python. Custom Python transformations are executable code, not a sandbox. See the phase guides for limitations.

## Architecture

```text
main.py
universal_scraper_builder/
  core/     fetching, extraction, transformations, workflows, analysis, export
  gui/      PySide6 pages, dialogs and cancellable workers
tests/      unit/regression tests and local HTML fixtures
docs/       roadmap, phase guides, diagrams and validation records
```
