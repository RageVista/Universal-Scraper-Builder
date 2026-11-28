# P6 release validation — 28 November 2026

Tested code: [07fd334](https://github.com/RageVista/Universal-Scraper-Builder/commit/07fd334d74520d05c6413d72b1873c9ff6bc2bf3).
Environment: tester's Windows PowerShell/PySide6 development setup; precise installed dependency versions not recorded. Evidence: user-reported terminal logs and application screenshots reviewed during development. This document transcribes the results; it does not contain raw screenshots or private machine paths.

## Regression history

| Milestone | Observed |
|---|---|
| P5 stable | 67 tests, 9.876s, OK |
| P6.7–8 initial | 86 tests, 5.895s, 1 failure |
| Related-page fix | 88 tests, user confirmed all passed |
| P6.9–10 | 92 tests, user confirmed Test A passed |

## P6 functional results

| Area | Actual evidence | Status |
|---|---|---|
| Catalogue structure | article.product_pod, 20 matches, score 100 | Passed |
| Field discovery | 6 record fields + pagination | Passed |
| Single page extraction | 20 records, all 6 fields populated, 0 errors | Passed |
| Multi-page extraction | 60 records, all 6 fields populated, 0 errors | Passed |
| Individual book | 6 fields; no pagination | Passed after selector fix |
| Load More | load_more / #load-more / 85 | Passed |
| Search action generation | 7/7 actions completed, one capture | Passed (result text not independently checked) |
| Media fixture / catalogue | Tester confirmed both work | Passed (detailed counts not retained) |
| Related URL discovery | One group, 20 unique URLs | Passed |
| Workflow proposal | 7 directory + 6 detail rules, dependency product_url | Passed |
| Default workflow | 20 + 5 records, 0 errors, 7.5s | Passed |
| Expanded workflow | 60 + 20 records, 0 errors, 25.2s | Passed |
| Bounded verification | 40 + 3 records, 100% field coverage, Match, exit 0, 14.5s | Passed |
| Original configuration | 20 max inputs visible after verification; full export retained 3 pages and 20 inputs | Passed |
| Full standalone export | 60 + 20 records, 0 errors, JSON saved, completed | Passed |

![Verified results](../images/p6-results.svg)

## Representative terminal evidence

Excerpt transcribed from the tester's full standalone run (timestamps retained; private prompt path omitted):

```text
2026-11-28 21:09:51,991 Directory: 1 input URL(s)
2026-11-28 21:09:55,903 Directory: 60 records, 0 errors
2026-11-28 21:09:55,904 Details: 20 input URL(s)
2026-11-28 21:10:15,983 Details: 20 records, 0 errors
2026-11-28 21:10:15,986 Saved books_p6_results.json (completed)
```

## Defect and fix history

| Problem | Correction | Evidence |
|---|---|---|
| Detail rating selector .Three | Exclude changing state/rating classes; use .star-rating | Later proposal screenshot confirms both stages |
| Related URL test expected 1 group, got 4 | Correct overescaped regular expressions; add two regression tests | [772902b](https://github.com/RageVista/Universal-Scraper-Builder/commit/772902b5e07ce598b5c1d564b556a8be41dd1999), 88 tests passed |
| URL pattern column clipped | Set width and full-value tooltip | Implemented in 07fd334; visual retest not separately recorded |
| Local fixture initially 404 | Serve tests/fixtures from repository root | Corrected fixture test passed |

## Evidence boundaries

The actual exported JSON was not independently inspected. The bounded verification checked parity and completeness, not semantic correctness. The screenshots and earlier chat UI illustrations are not embedded; the SVGs in this repository are newly created explanatory diagrams. No new runtime tests were executed during the documentation-only promotion. Earlier P1–P4 historical per-phase counts are unavailable. See [P6 guide](../phases/P06-automatic-analysis.md) for reproduction and limitations.
