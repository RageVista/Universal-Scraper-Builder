# P7 — Release validation

Date: 30 November 2026 (Australia/Adelaide). Tested application commit: `e15954a31091e36a1dd0630bcc45168422706a7a`. Target integration branch: dev.

## Regression evidence

Tester ran `python -m unittest discover -s tests -v` on Windows with Python 3.14. Final terminal screenshot: **Ran 137 tests in 10.781s — OK**. No tracked working-tree changes; feature branch matched its remote. Local generated files were untracked and are excluded from integration. Tests were executed by the tester, not independently in this chat.

## Manual validation

| Group | Result / evidence |
|---|---|
| A–F | Passed; D tester-confirmed completion, 404 screenshot shows HTTP 404 and error outcome; individual filtering/copy/clear not independently shown |
| G–L | Passed, earlier screenshots and tester confirmations; inspection close defect fixed |
| M–N | Screenshot: three article.card records, price .price_color and img/data-src both improve 0/3 to 3/3; zero ambiguity or changed values |
| O–P | Screenshots: price 12, 20, 30 and three absolute image URLs; data-src applied, price preserved |
| Q–R | Screenshot: name 2/2, price 1/2 empty or invalid raw value on record 2, link 1/2 missing attribute on record 2, unknown 0/2 zero matches, no recommendations |
| S–Y | Core retry/timeline validation passed; original U exact extracted field not independently shown |
| Z1–Z6 | Passed; remaining window and timeline presentation checks confirmed in AA6 |
| AA1 | 12/12 tester checks including regression, safe new workflow, reload and no crashes |
| AA2 | 11/11 tester checks: unsaved 7-page change discarded, saved 3-page configuration restored |
| AA3 | 11/11 tester checks: highlighting, tooltip, readable colours, blocked invalid execution |
| AA4 | Dashboard screenshot and JSON/HTML contents: 10 fetches, 9 success, 1 HTTP 503, 90% success, 36 timeline events, two completed runs, three completed stages, one recovered retry, 100% recovery |
| AA5 | Selective and empty JSON uploads inspected; performance/environment selected, unselected top-level sections absent; empty counts zero, unavailable rates null |
| AA6 | Tester confirmed 3 export cancellation, 6 dashboard, 9 timeline checks; combined AA5/AA6 checklist 25/25 |

AA4 stage durations: 5123, 3256, 1066 ms; mean fetch 1011.7 ms, min 19, max 1701. Report URLs, headers and stage names omitted in supplied examples. HTML structure inspected, not independently browser-rendered. Selective performance section includes sanitised slowest fetch details even when full fetch history is unselected. Raw reports and screenshots are not committed.

## Remaining limitations

Bounded independent in-memory histories, no browser action instrumentation, historical throughput includes idle time, no per-run throughput or dedicated stage chart. Recommendations are heuristic raw-value evidence, not semantic proof. Workflow has one independent root stage. Diagnostic exports omit URLs, stage names, raw HTML, configuration and extracted records. The locally used recovery server script is untracked and not included; the documented recovery scenario can be reproduced with a controlled local server, and automated recovery tests are included. No further planned P7 functional tests; future defects may require retesting.

## Reproduction

```powershell
python -m unittest discover -s tests -v
python -m http.server 8765 --bind 127.0.0.1 --directory tests/fixtures
```

Use the second command in a separate terminal. See [phase guide](../phases/P07-debugging.md) for detailed test procedures. Generated diagnostic files should stay local.
