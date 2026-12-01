# P9 — GUI improvements and settings

Status: P9.1 initial navigation improvements implemented; Windows validation pending.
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
