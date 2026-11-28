# P7 — Advanced debugging and diagnostics

Development branch: feature/advanced-debugging. Status: P7.1–P7.6 implemented; validation records below.

## Roadmap

| Increment | Feature | Status |
|---|---|---|
| P7.1 | Central Diagnostics tab | Implemented, test pending |
| P7.2 | HTTP request/response inspection | Implemented, test pending |
| P7.3 | HTML snapshot comparison | Functional tests passed |
| P7.4 | Failed selector diagnostics | Functional tests passed |
| P7.5 | Alternative selectors | Implemented, test pending |
| P7.6 | Missing field investigation | Implemented, test pending |
| P7.7 | Retry and recovery | Planned |
| P7.8 | Workflow timeline | Planned |
| P7.9 | Performance statistics | Planned |
| P7.10 | Diagnostic report export | Planned |

## P7.1–P7.2 implementation

The Diagnostics tab reads a bounded, thread-safe in-memory history of the most recent 500 calls to the shared fetch() function. It captures successful, failed and cancelled calls, HTTP status when available, requested/final URLs, duration, decoded HTML length, response body bytes, selected request/response headers and redirect statuses. HTTP failures retain metadata before raise_for_status. Existing Requests workflows, live previews and analysis share this fetch path. Selenium fetch captures rendered HTML and elapsed time, not HTTP headers or HTTP status; browser navigation actions using their own driver are not instrumented yet.

![Diagnostics flow](../images/diagnostics.svg)

Filter by outcome or URL/method/status, select a row to inspect JSON, copy selected details, or clear history. No response bodies are retained in diagnostics. Query strings, userinfo and non-allowlisted headers are omitted; URL paths and allowed header values may still be sensitive. Review before sharing. History is not persisted, and existing application logs are separate.

## Test plan (pending)

Run from repository root:

```powershell
python -m unittest discover -s tests -v
python main.py
```

Expected regression count: 98 (92 previous + 6 new tests). Start the local server in another terminal for local tests.

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory tests/fixtures
```

| ID | Procedure | Expected |
|---|---|---|
| P7-A | Requests, Analyse URL https://books.toscrape.com/; open Diagnostics | Success, HTTP 200, duration, HTML size, headers |
| P7-B | Analyse http://127.0.0.1:8765/not-found.html | HTTP 404, Error, HTTPError; details retained |
| P7-C | Analyse http://127.0.0.1:8765/navigation_search.html?token=demo | Query redacted in Diagnostics; original fetch unaffected |
| P7-D | Select Error filter; search 404; select row and copy details; clear | Correct filtered row, details copy, zero stored after clear |
| P7-E | Load saved Requests suggested workflow and run | Fetch history shows directory/detail requests; existing result counts unchanged |
| P7-F | Analyse Books with Selenium | Success, mode selenium, HTTP unavailable, HTML size shown |

Actual results: A, C, E and F confirmed by tester screenshots. B and D and the 98-test regression count remain unconfirmed. E used three directory pages and five detail inputs: 65 records, zero errors, eight successful HTTP 200 fetch events. F used the local search fixture with Selenium: 5262 ms, 794 HTML characters, status unavailable, query redacted. No new runtime validation performed at commit time.

## P7.3–P7.4 — Snapshot comparison and selector diagnostics

Open Diagnostics → HTML Snapshots / Selector Diagnostics. Choose the loaded-page source (HTML Inspector or Automatic Website Analysis). Capture A, close the dialog, analyse another page, reopen and capture B. Compare A / B. Snapshots persist in memory across dialog closures, not application restarts. Compare line-level changes and tag counts; this is not a semantic DOM diff. Bounds: 2 million characters per snapshot, 4000 lines per side, 2000 displayed changed lines, 500 characters per displayed line. Raw HTML may contain sensitive content; no automatic export.

Inspect Current Rules uses current Selector Builder rules and the selected loaded page, with the current record container. It reports primary and fallback candidates independently, missing explicit attributes, empty values, zero matches, invalid selectors, and populated record coverage. It does not execute transformations, validations or custom Python, and does not simulate fallback precedence. Sample limits: 100 records, 100 fields, 20 candidates per field.

| ID | Procedure | Expected |
|---|---|---|
| P7-G | Analyse local diagnostics_a.html using Requests; capture A; analyse diagnostics_b.html; capture B; compare | Not identical, added/removed lines, article counts 2 → 3 |
| P7-H | Capture same page into A and B; compare | Identical true |
| P7-I | Capture Books catalogue Requests then Selenium | Differences if rendered HTML differs; tag counts shown |
| P7-J | Load diagnostics_a.html; set container article.card; name h2/text, price .price/text, link a/href; inspect | Name 2/2, price 1/2 with one empty, link 1/2 with one missing attribute |
| P7-K | Add .absent/text, div[/text, a/title rules | Zero matches, invalid selector, missing attribute |
| P7-L | Clear snapshots, close/reopen | Slots empty |

Regression expectation: 104 tests (six new). Tester reported all functional tests completed. G/H reported passed; I–L confirmed by screenshots. Requests 51,274 chars vs Selenium 50,989; removed 27, added 17, unchanged 1,208, modified blocks 8, not truncated; article count 20 on both. J/K: name 2/2, price 1/2 (one empty), link 1/2 (one missing attribute), missing zero matches, malformed div[, missing title two missing attributes. L shows empty slots. Close defect retested successfully. Regression count still unconfirmed.

### Inspection dialog close defect

Tester reported that the inspection window could not be closed. The worker completion method was named `done`, overriding Qt's `QDialog.done(int)` closing method. Rename the worker slot to `finish_inspection` and defer closing until the active worker finishes if Close, Escape or the title-bar X is used during inspection. Snapshots remain in memory. Added two offscreen Qt regression tests; expected suite total 106 (runtime retest pending).

## P7.5–P7.6 — Missing fields and candidate repairs

Open Diagnostics → HTML Snapshots / Selector Diagnostics → Investigate Missing Fields / Recommend Repairs. The engine checks raw primary and fallback values per sampled record, identifies missing record numbers and reasons, and ranks evidence-supported alternatives that recover missing values without losing previously populated records. Existing-value changes and ambiguous multi-matches are reported; review them explicitly. It does not execute transformations, validations or custom code. Candidate coverage is not semantic proof. Only configured fields are considered; next_page is not repaired automatically. At most 100 records, 100 fields, five seed roots, 350 nodes per seed, 80 evaluated candidates per field and five recommendations per field. Apply Selected Replacement changes the current editor selector and attribute after confirmation; other rule settings remain intact. It does not save a config or workflow automatically. Re-test with the actual extraction pipeline.

![Repair flow](../images/selector-repair.svg)

| ID | Procedure | Expected |
|---|---|---|
| P7-M | Load diagnostics_repair.html; container article.card; price .old-price/text/text; investigate | 0/3 → 3/3 price_color candidate |
| P7-N | Add image_url img/src/url; investigate | img/data-src candidate, 0/3 → 3/3 |
| P7-O | Select price candidate, apply, confirm; Test Loaded Page | Price populated on all three records |
| P7-P | Repeat for image_url; test | Three resolved image URLs (references only) |
| P7-Q | Load diagnostics_a.html, container article.card, name h2/text, price .price/text, link a/href/url | Missing record 2 for price and link, correct reasons |
| P7-R | Add unknown field #absent/text | No unsupported arbitrary repair |

Expected regression total: 114 (106 + eight). Results pending. No new runtime tests run at commit time.

### P7.5 selector ranking defect

Tester reported 114 tests run in 5.664 seconds, one failure: test_price_repair returned bare selector p instead of a price_color selector. Coverage and semantic scores tied, so the shorter selector won. Prefer constrained selectors over bare tags when evidence and measured results tie, both during candidate selection and final ranking. Added regression cases for a tied score and unrelated paragraphs. Expected suite count: 116; retest pending.
