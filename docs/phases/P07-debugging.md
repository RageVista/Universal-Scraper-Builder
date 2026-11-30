# P7 — Advanced debugging and diagnostics

Development branch: feature/advanced-debugging. Status: P7.1–P7.10 implemented and tested; final validation is recorded below and in [the release record](../releases/P07-validation.md).

## Roadmap

| Increment | Feature | Status |
|---|---|---|
| P7.1 | Central Diagnostics tab | Functional tests passed |
| P7.2 | HTTP request/response inspection | Functional tests passed |
| P7.3 | HTML snapshot comparison | Functional tests passed |
| P7.4 | Failed selector diagnostics | Functional tests passed |
| P7.5 | Alternative selectors | Functional tests passed |
| P7.6 | Missing field investigation | Functional tests passed |
| P7.7 | Retry and recovery | Functional tests passed |
| P7.8 | Workflow timeline | Functional tests passed |
| P7.9 | Performance statistics | Functional tests passed |
| P7.10 | Diagnostic report export | Functional tests passed |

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


## P7.7–P7.8 — Retry and workflow timeline

Tester confirmed 116 regression tests passed at baseline commit 35514b15bb5236c011ee345f33e981b7a0c04897. Tests B, D and M–R remain individually unconfirmed.

Retry applies only to workflow URL fetches in Requests mode. A transient timeout, connection error (excluding SSL errors), or HTTP 500/502/503/504 without Retry-After permits one extra attempt after a one-second cancellation-aware wait and the existing stage throttle. No retry for 404, 429, Selenium, extraction errors or browser actions. A successful retry does not duplicate records; exhausted failures use existing error handling. This is automatic, not a persisted or exported workflow setting. Standalone analysis is unchanged. Exported workflows use the same recovery and timeline runtime, without the GUI.

```mermaid
flowchart TD
 A[Workflow URL fetch] --> B{Success?}
 B -->|Yes| C[Extract once]
 B -->|No| D{Transient Requests error?}
 D -->|No| E[Existing error handling]
 D -->|Yes| F[Wait and throttle]
 F --> G{Cancelled?}
 G -->|Yes| H[Stop]
 G -->|No| I[One retry]
 I -->|Success| C
 I -->|Failure| E
```

Diagnostics → Workflow Timeline shows the latest 2000 events across runs, including run start/end, stage starts, worker status, retries and progress. Filter, copy selected JSON, clear or close. Elapsed milliseconds are relative to each run; slot numbers are zero-based. Events are process-local, not a persistent audit log. URL credentials and queries are redacted; paths and user-defined stage names may still be sensitive. Browser action internals are not traced. The modal dialog is for reviewing history (or observing an already-running workflow), not starting another workflow.

```mermaid
flowchart LR
 A[Workflow runner] --> B[Stage / worker / retry events]
 B --> C[Locked bounded history]
 C --> D[GUI polling]
 D --> E[Filter / copy / clear]
```

| ID | Procedure | Expected |
|---|---|---|
| P7-S | Run a normal Books workflow; open Timeline | Started, stage and worker events, completed; existing result counts unchanged |
| P7-T | Run workflow against local 404 fixture URL | One failed fetch, no retry; completed with errors |
| P7-U | Run against a controlled server returning 503 once then 200 (no Retry-After) | Retry waiting, Retry fetching, Recovered; one extracted page |
| P7-V | Server always returns 503 without Retry-After | Two attempts, Retry failed, completed with errors |
| P7-W | Stop during retry wait | No second fetch if cancellation occurs before retry begins; stopped |
| P7-X | Filter timeline by Recovered, copy selected JSON, clear and close | Correct event, redacted URL, empty history after clear |
| P7-Y | Run Selenium workflow | Stage/worker events, no automatic retry |

Regression command: `python -m unittest discover -s tests -v`. Expected 125 tests (116 + nine). New tests and GUI validation have not been executed at commit time.


### P7.7–P7.8 export regression

Tester reported 125 tests in 2.676 seconds, seven errors (118 passed), including all nine new recovery/timeline tests passing. All seven errors originated from the standalone export dependency allowlist: Unsupported relative import: timeline. Include recovery and timeline before workflow in the shared export module list for both standalone and modular exports. Added an exported recovery execution and modular dependency regression test. Expected total: 126; execution pending.


## Functional validation — tester results

At commit f1302b57ea331e12ae09a5a491adbe80d0e94085, tester reported 126/126 regression tests passed. Manual results:
| Test | Result | Evidence |
|---|---|---|
| B | Passed | 404, 75 ms, 460 bytes; workflow log confirms HTTPError |
| S | Passed (core) | 60 directory + 5 detail records, 0 errors, 24 events, 9592 ms |
| T | Passed | One 404, no retry, 0 records, 1 error, 14 ms |
| U | Passed (recovery) | 503 then 200, retry waiting at 14 ms, retry fetching at 1014 ms, recovered at 1035 ms, completed at 1036 ms; exact extracted field not shown for final run |
| V | Passed (retry limit) | Two 503 responses, retry failed, worker Error, 1032 ms |
| W | Passed | One 503, retry waiting at 14 ms, stopped at 379 ms, no second request |
| X | Passed | Tester confirmed filtering, copy, clear, Close, Escape and title-bar X |
| Y | Passed | Tester confirmed 40 records, zero errors, Chrome cleanup; screenshots show two Selenium fetches (5747 and 5577 ms), 11470 ms workflow, no retry |
D and M–R remain pending.

### Timeline presentation refinement
Stage context and stage completion events are recorded without adding stage completion events to the existing workflow monitor callback. Display uses abbreviated run ID, seconds, one-based worker numbers, progress counts, status colours and full-value tooltips. Clipboard JSON retains full run ID, raw milliseconds and zero-based slot. Stage completion adds one timeline row per stage; previous expected row counts therefore increase. Retest X and S after updating. Expected suite: 127 tests; not executed at commit time.

Recovery fixture procedure: start the local recovery server on 127.0.0.1:8766; use a single Requests stage with title/h1/text and one input/page/worker. Reset counters before /recover.html (503 then 200); /always-fail.html always returns 503. For cancellation set request start delay to 10 seconds and stop before the retry starts. Use Run Full Workflow, not verification.


## P7.9 — Performance statistics

Diagnostics → Performance Statistics reads the retained fetch and timeline histories. No network calls, new dependencies, or changes to exported workflow runtime. Fetch totals count attempts, including failed first attempts that later recover. Success rate uses all retained attempts, including cancellations. Durations include all outcomes. Requests/Selenium mode filter affects fetch metrics only. Stage and recovery statistics use the independent timeline history across all modes. Recovery rate is recovered / (recovered + failed retries); cancelled or unresolved retries are excluded. Stage duration pairs start/end events by run and stage ID; incomplete pairs are omitted. Approximate observed fetches/s uses earliest recorded start to latest estimated end (second-resolution timestamps, includes idle time and overlap); not instantaneous throughput. Recent duration bars scale to the longest of the last ten selected fetches. Histories can be cleared separately, are bounded, and are not necessarily aligned. Worker utilisation is deferred because worker status timestamps do not accurately separate active network time from throttling and extraction.

```mermaid
flowchart LR
 A[Fetch history: 500 attempts] --> C[Fetch counts and timings]
 B[Timeline: 2000 events] --> D[Retries and paired stages]
 C --> E[Performance dialog]
 D --> E
```

| ID | Procedure | Expected |
|---|---|---|
| P7-Z1 | Clear both histories; open dashboard | Zero counts, unavailable averages/rates, no stage rows |
| P7-Z2 | Run Books Requests workflow, 3 directory pages + 5 details | 8 successful fetches, 100%, two completed stage rows, slowest sorted descending |
| P7-Z3 | Reset recovery server; run recover.html with one Requests stage | 2 attempts, 1 error, 1 success, 50% fetch success; one recovered retry, 100% resolved recovery |
| P7-Z4 | Run always-fail.html | Two more failed attempts; one failed retry; combined resolved recovery rate 50% if histories retained |
| P7-Z5 | Run two-page Selenium workflow; select selenium then requests | Mode-filtered fetch counts/timings; all-mode recovery and stages unchanged |
| P7-Z6 | Inspect recent duration bars and URL tooltips; close/reopen | Last ten selected fetches, durations labelled, history retained |

Expected regression total: 132 (127 expected after timeline refinement + five new tests). Neither 127 nor 132 has yet been confirmed by tester for these commits. Manual tests D and M–R remain pending.


## P7.9 validation and refinement

Tester confirmed 132/132 tests passed at afe909cc85df975b3954819b2fe829028ffb7fdc. Z1 all ten checks passed. Z2 eight successful fetches, 100%, average 1070.50 ms, min 744, max 1276, estimated 0.89/s; Directory 3.926 s, Details 4.992 s. Z3 two attempts, 50% fetch success, 100% recovery. Z4 four attempts, 25% fetch success, 50% recovery. Z5 all eight checks passed. Z6 graph counts, scaling, labels, tooltips, sorted durations and Close passed; Refresh, Escape, title-bar X, reopen retention and no freezes/errors unconfirmed. Timeline URL tooltip passed; seven other visual refinement checks unconfirmed. D and M–R still pending.

Refinement: grouped statistic panels, balanced table columns and static duration bars with URL-derived labels. Historical throughput remains approximate; per-run throughput and dedicated stage chart deferred. New Workflow and Clear All Stages reset the editor and results with a confirmation, explicitly preserving saved workflows; saved snapshots detect unsaved stage changes. Validate Workflow highlights matching stage-prefixed errors. Single-root validation remains unchanged. No automatic save.

## P7.10 — Diagnostic report export

Diagnostics → Export Diagnostic Report. Select fetch history, timeline, performance, errors or environment and export JSON or static HTML to a local file. Report uses retained independent histories; no uploads. Privacy-first allowlists omit URLs (including paths), headers, stage names, raw HTML, arbitrary exception messages, extracted records and configuration. Environment includes Python version and OS family only. Inspect before sharing. HTML escapes data and has no scripts or external resources. Performance is calculated from the sanitised snapshots. Report does not include raw snapshots or selector investigations.

```mermaid
flowchart LR
 A[Retained fetch and timeline histories] --> B[Allowlisted fields]
 B --> C[Selected sections and statistics]
 C --> D[JSON or escaped static HTML]
```

| Test | Procedure | Expected |
|---|---|---|
| AA1 | New Workflow from saved Books workflow, decline confirmation then accept | Cancel preserves stages; accept clears editor and results; saved Books workflow reloads |
| AA2 | Add/edit stage, Clear All Stages | Unsaved changes warning; cancel preserves; accept clears only editor |
| AA3 | Validate an unlinked second stage | Stage highlighted and validation error visible |
| AA4 | Export both formats after normal and recovery runs | Counts match histories, readable HTML, no URLs/headers/stage names |
| AA5 | Export selected sections only and empty histories | Selected sections only, zero counts, unavailable rates |
| AA6 | Cancel save dialog; reopen dashboard and timeline | No file written; history unchanged; GUI controls and visual checks retested |

Expected regression count 137 (132 + five report tests). Runtime tests pending.

## Final validation — 30 November 2026

All planned functional groups completed. Final regression at `e15954a31091e36a1dd0630bcc45168422706a7a`: 137 tests in 10.781 seconds, OK (tester terminal screenshot). AA1–AA6 and D/M–R completed; see [P7 validation record](../releases/P07-validation.md) for evidence distinctions and remaining limitations. Earlier pending notes above are historical checkpoints, superseded by this final record. No application code changed after the final test run.
