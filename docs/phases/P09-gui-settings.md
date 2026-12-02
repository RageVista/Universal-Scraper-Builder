# P9 — GUI improvements and settings

Status: P9.1–P9.7 user-run evidence recorded; P9.5 template-library checklist incomplete; P9.8 release gate pending.
Baseline: dev `24e145ab81333ab82dcc5833cc2a7a0da91052a1`, 207 user-confirmed regression tests. P8 offline scope only; no consumer integration changes.

## Roadmap

| Increment | Scope |
|---|---|
| P9.1 | GUI review, navigation and layout |
| P9.2 | Application settings and persistence |
| P9.3 | Appearance and contrast controls |
| P9.4 | Table layouts and persistent column widths |
| P9.5 | Workflow templates and presets |
| P9.6 | Recent sites and workflow history |
| P9.7 | Responsiveness and performance |
| P9.8 | GUI regression and release documentation |

## P9.1 — Initial navigation improvements

Source review found eleven top-level tabs, fixed positional navigation for inspector and selector pages, and a stale P7 window title. Enable tab scroll buttons, preserve full labels, provide descriptive tab tooltips, and use explicit page references rather than hardcoded indices for existing navigation. Keep tab order and nonmovable tabs to avoid disrupting established workflows. No new storage, network behaviour or extraction changes. This is an initial pass, not a full visual audit; actual Windows screenshots and narrow-window behaviour need review.

Manual validation: launch; confirm P9 title; hover each tab; reduce window width and verify scroll buttons allow access to all tabs; confirm existing HTML Inspector and Selector Builder navigation actions still select their intended pages. Run full regression suite (expected 207 tests, no new automated tests yet). Existing layout constraints elsewhere may limit minimum window width; do not claim narrow-screen support until tested.


## P9.2 — Application preferences

P9.1 user confirmed 207/207 tests in 14.632 seconds and 9/9 manual checks. Preferences are stored separately from sites.sqlite3 in preferences.json under the same application-data directory. Validated JSON, bounded reads, atomic replacement, corrupt-file warning with defaults and no automatic overwrite until explicit save. Settings tab includes startup tab, window geometry, fetch mode, pages, workers, request delay, read-only storage locations and export directory. Save applies new-stage worker/delay defaults and selected export dialogs immediately; startup tab and main editor defaults apply on restart. Blank stages use configured fetch mode/pages; add-current preserves current editor values; duplicate/load retain saved values. Restore Defaults stages values until Save Settings. No migration or change to database or saved workflows. Export directory is wired to main script/results, workflow script/report and integration ZIP exports; other dialogs unchanged. Theme, table layout and advanced logging preferences deferred. Twelve new pure tests; expected 219, pending execution. Manual tests: save changed preferences, restart, verify startup and editor defaults, create blank stage and check values, load saved workflow unchanged, test export dialog location, resize/close/reopen, restore defaults and save, reject invalid directory. 


## P9.3 — Appearance editor

P9.2 user confirmed 219/219 tests in 12.064 seconds and 20/20 manual checks. Settings now contains General and Appearance sub-tabs. System (startup platform palette), Light, Dark, Midnight and Custom; six validated hexadecimal colors, font size 9–18, color picker, sample controls, contrast warnings, explicit save/revert/reset. Palette and app stylesheet apply to Qt widgets; custom checkbox indicator uses palette with visible check and indeterminate marks. No live OS theme-change subscription, native dialog styling guarantee, or website content recoloring. Preview is scoped to sample widgets; System preview may inherit currently applied stylesheet. Contrast warnings advisory and only cover selected pairs, not full accessibility certification. General saves retain appearance; appearance saves retain general settings. Old preferences load with defaults. Twelve new pure tests, expected 231; not independently executed. Manual testing: presets, custom colors, preview, save/restart, general setting preservation, unchecked/checked/disabled widgets, reset and revert, invalid hex. 


## P9.4 — Persistent fixed-column table layouts

P9.3 user confirmed 231/231 regression tests in 12.084 seconds and 25/25 manual checks. Seven explicitly identified fixed-schema tables support column order, manual widths (Apply Layout converts stretch sections to interactive), visibility, row density and alternating colors. Settings / Tables provides per-table apply/reset and reset all. Header changes captured on normal close regardless of window geometry preference. Existing logical column/row indices retained; sorting unchanged to avoid disrupting row-index-based logic. Dynamic extraction/workflow results and trees deliberately excluded; their schemas and automatic sizing need separate handling. No data deletion or workflow changes. Preferences validate schema, ranges and permutations; header mismatch skips restoration. Twelve new pure tests; expected 243, not independently run. Manual test: choose table, apply, resize/reorder, hide/show, change density, restart, reset selected/all, verify other settings preserved and workflow row selection intact.


## P9.5 — Structural workflow templates

P9.4 user confirmed 243/243 tests in 12.222 seconds and 24/24 manual checks. Workflow Builder now opens a template library with five built-in structural presets and local custom JSON templates. Preview, save current structure, duplicate, import/export and confirmed custom deletion. Data-only version 1 format, 64 KiB limit, strict fields, earlier-stage URL dependencies, fresh IDs and a new starting URL. No selectors, site URLs, executable transformations, browser actions, authentication, runtime data or credentials retained; site-specific configuration is deliberately required. Loading clears only the current editor with existing confirmation, creates unsaved stages and leaves the workflow name empty. No automatic execution or saved workflow overwrite. Local library under application data workflow_templates; no database schema change. Twelve new pure tests; expected 255, not independently executed. Manual tests: preview presets, load structure, configure fields, save/duplicate/export/import custom structure, reject invalid JSON, delete custom, protect built-ins and saved workflows.

### P9.5 demonstration follow-up

Fresh-install testing exposed a missing ready-to-run example and a stage configuration issue: declared URL fields with empty selectors were omitted from the source dropdown. The new Books to Scrape Demo button loads an unsaved, bounded two-stage public catalogue example with selectors and sample URLs. Loading is offline and requires existing replacement confirmation. No automatic save or execution. Source dropdown now includes declared URL fields pending selector configuration; runtime validation still requires a configured selector. Six additional offline tests; expected 261 total. Live website markup and Windows GUI require user validation.

## P9.6 — Local project history

P9.5 user confirmed 261/261 regression tests in 11.560 seconds; live Books demo 60 directory and five detail records, zero errors. Individual template library manual checks not separately recorded. History tab uses separate history.sqlite3 and records domain-only successful main HTML analysis, saved site references and saved workflow references. Latest completed/stopped/failed full-run summary for unchanged saved workflows only. No execution of history items, raw page URLs, scraped records, credentials or browser sessions retained by history. Names are existing user-defined saved project labels. Search, filter, pin, remove, confirmed clear and explicit reopen saved configurations. Unsaved workflows, live previews, verification and separate analysis/navigation tools are not tracked. Bounded 200 unpinned and 200 pinned entries; no per-run archive or backfill. Twelve new pure tests; expected 273, pending Windows validation.

## P9.7 — Responsiveness improvements

P9.6 user confirmed 273/273 tests in 19.100 seconds and 25/25 manual checks. Move initial HTML tree and selector suggestion generation and manual suggestions into existing Qt worker, with cancellation checks between parsing steps. Coalesce cumulative preview UI updates with final flush; batch table/tree painting and signals; bound main activity log at 2000 blocks; index workflow parents once; debounce History search. INFO log records inspector analysis and GUI durations, preview and workflow table render durations (milliseconds). No changes to network concurrency, extraction results, result caps or exports. Qt widget creation and JSON rendering remain on GUI thread; cancellation is cooperative between operations, not during a BeautifulSoup parse. Ten new pure tests, expected 283, not independently executed. Benchmark using Books demo and main Analyse URL / multi-page preview; compare UI responsiveness, counts, final preview and logs. No speedup claim before measurement.

### P9.7 regression correction

The initial P9.7 commit accidentally replaced existing performance.py and test_performance.py. Restore the original diagnostic summary implementation and five diagnostic tests, retaining all ten new rendering helper tests in a distinct test class. Expected total remains 283 after restoration. User reported 274 discovered tests with one import error before correction. User retest passed 283/283 in 19.100 seconds; P9-Q/R/S passed 25/25. No measured speedup claim.

## P9.8 — Final review

See [release validation](../releases/P09-validation.md) and [fresh-install demo](../books-demo.md). Documentation-only increment. Final compile, regression, standalone export parity and template library checks pending. No merge performed.
