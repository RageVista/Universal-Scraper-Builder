# P5 — Advanced browser navigation

**Tested stable code:** [36870b3](https://github.com/RageVista/Universal-Scraper-Builder/commit/36870b3f63c5cd835e2f0573fd6a29228f1baab9).

## Features

URL and click-based pagination, Load More and scrolling, ordered browser actions, persistent browser profiles and authorized manual sign-in, per-stage navigation, cancellation and standalone workflow export.

![Navigation modes](../images/navigation.svg)

## Local test procedures

Start the fixture server as described in [testing methodology](../testing-methodology.md).

| ID | Fixture / action | Expected |
|---|---|---|
| P5-A | navigation_growth.html?mode=load, marker .item | Initial 5 records, growth to 20 |
| P5-B | navigation_growth.html?mode=scroll, marker .item | Growth to 20 |
| P5-C | navigation_search.html, Browser Action Builder → Load Search Example | Search term entered, three result items captured |
| P5-D | navigation_session.html, authorized manual sign-in, persistent test profile | Session can persist; clear profile to reset |
| P5-E | Books workflow, three directory pages, 20 detail inputs | 60 + 20 records |
| P5-F | Export workflow and run with reviewed custom Python if configured | 80 records, no reported errors |

Example export command (requires explicit review of embedded custom Python):

```powershell
python books_scraper_p5.py --allow-custom-python --workers 5 --max-inputs 20 --output books_p5_results.json
```

## Observed milestone results

User-run regression: **67 tests, 9.876 seconds, OK**. Exported workflow: **80 records, zero reported errors**. Historical individual fixture logs are not reproduced here; the table is a reproducible plan, not proof each row was separately observed.

```powershell
python -m unittest tests.test_navigation tests.test_browser_actions tests.test_browser_sessions tests.test_navigation_workflow -v
```

## Boundaries

Growth detection expects an increasing record count; virtualized lists and inner scrolling are not generally supported. Manual sign-in is for authorized sessions; no CAPTCHA automation. Persistent profiles remain local and should not be committed.
