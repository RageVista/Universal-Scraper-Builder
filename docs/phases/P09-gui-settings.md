# P9 — GUI improvements and settings

Status: P9.1 validated; P9.2 preferences implemented, Windows validation pending.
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
