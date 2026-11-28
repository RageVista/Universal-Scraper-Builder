# P1 — Application foundation

## Purpose

Establish a standalone Python/PySide6 app, configurable extraction, HTML loading, SQLite persistence and script generation without depending on ImageScraper.

## Features

Requests/Selenium fetch, HTML DOM inspector, selector rules, local/live extraction preview, next-page URL navigation and saved configurations. See [core models](../../universal_scraper_builder/core/models.py), [fetch](../../universal_scraper_builder/core/fetch.py), [analyzer](../../universal_scraper_builder/core/analyzer.py), [storage](../../universal_scraper_builder/core/storage.py) and [generator](../../universal_scraper_builder/core/generator.py).

## Reproducible tests (retrospective plan)

| ID | Procedure | Expected |
|---|---|---|
| P1-A | Launch main.py in configured venv | Main window opens |
| P1-B | Analyse Books to Scrape with Requests | Loaded HTML and DOM inspector |
| P1-C | Add h1/text rule and test loaded page | Heading returned |
| P1-D | Save config, restart and load it | URL and rules restored |
| P1-E | Export a simple script and execute it | Structured output |

```powershell
python -m unittest tests.test_core -v
```

Historical P1-specific execution evidence not retained here. Later full regression results include the current implementation. Image downloading remains out of scope.
