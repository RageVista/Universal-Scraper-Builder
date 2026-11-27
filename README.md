# Universal Scraper Builder — P1

Standalone Python 3.12+ / PySide6 desktop app. Uses a configurable workflow to discover website structures and export standalone scraper scripts, without importing ImageScraper.

## Setup (PowerShell, Windows)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

Selenium mode also requires Google Chrome and a compatible driver (normally obtained via Selenium Manager). Requests mode is the default; try it first.

## Development / tests

```powershell
python -m unittest discover -s tests -v
python -m compileall universal_scraper_builder
```

Local Git repository:

```powershell
git init
git add .
git commit -m "P1: scaffold Universal Scraper Builder"
```

Create an empty repository in GitHub then add its actual URL (do not use a placeholder):

```powershell
git branch -M main
git remote add origin https://github.com/YOUR_ACCOUNT/YOUR_REPOSITORY.git
git push -u origin main
```

## GUI workflow

1. Give the configuration a name and enter a full HTTPS URL.
2. Select Requests or Selenium; click **Analyse URL**. The network request runs in a Qt worker thread.
3. In **HTML Inspector**, browse the document tree, select a node and copy its CSS selector. These are candidate selectors, not necessarily unique.
4. In **Selector Builder**, double-click a suggestion to use it or enter your own CSS selectors; then **Test on Loaded HTML**.
5. In **Extraction Preview**, inspect the extracted data (local) or test up to 100 linked pages using the `next_page` selector (live).
6. Click **Save Config** to store rules in SQLite, or **Export .py** for a standalone scraper.

## Architecture

```text
main.py
universal_scraper_builder/
  __main__.py            # application entry and logging
  core/
    models.py            # site schema and extraction role definitions
    fetch.py             # Requests and Selenium HTML loading
    analyzer.py          # DOM inspection, selector suggestions, extraction
    storage.py           # SQLite persistence
    generator.py         # self-contained Python script output
  gui/
    main_window.py       # PySide6 GUI
    workers.py           # cancellable Qt thread workers
tests/test_core.py
```

## Intentional P1 boundaries

- **Metadata**: actress names/aliases/profile URLs can be extracted using selectors.
- **Discovery**: gallery URLs, image URL candidates and `next_page` links can be extracted; `next_page` supports basic multi-page tests.
- **Downloads**: not implemented. The app never downloads image files.
- The DOM inspector presents a navigable tree, rather than selecting rendered elements directly in a browser view.
- Image URLs are *candidates*: `src` may be thumbnails, lazy-loaded attributes or placeholders. Full-resolution verification and image-host resolution belong to a later phase.
- Auto-suggestions are heuristic: CSS selectors must be validated per website. Dynamic sites may need Selenium.
- Selenium cancellation is cooperative: the current browser navigation may complete before Stop takes effect.
- Login, CAPTCHA bypass, rate-limiting, robots/terms policy handling, nested gallery crawling, pagination discovery and ImageScraper adapter templates remain future increments. Respect access restrictions and site requirements.
- Do not scan untrusted local/private network endpoints. The URL entry is intended for websites you are authorized to scrape.

## Proposed next increments

P2: visual live-element inspector with browser ↔ DOM highlighting, role assignment and tested selector confidence.

P3: URL discovery graph (directory → profile → gallery → image), pagination and duplicate detection with controlled traversal.

P4: image-host candidate verification and a separately permissioned download stage; export adapter interface for ImageScraper.
