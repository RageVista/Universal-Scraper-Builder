# P7 — Advanced debugging and diagnostics

Development branch: feature/advanced-debugging. Status: P7.1–P7.2 implemented, awaiting tester validation.

## Roadmap

| Increment | Feature | Status |
|---|---|---|
| P7.1 | Central Diagnostics tab | Implemented, test pending |
| P7.2 | HTTP request/response inspection | Implemented, test pending |
| P7.3 | HTML snapshot comparison | Planned |
| P7.4 | Failed selector diagnostics | Planned |
| P7.5 | Alternative selectors | Planned |
| P7.6 | Missing field investigation | Planned |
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

Actual results: pending. Do not mark as passed until observed. No new runtime validation performed at commit time.
