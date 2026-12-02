# P9 release validation — 2 December 2026

P9.1–P9.8 validated; user approved dev promotion. Tested code head: `5d3fb81e20a1808708eaf72506c0b915271d6e43`. Windows user-run evidence; Python 3.13 visible in failure traceback, exact patch/dependency versions not recorded. No independent execution.

| Increment | Regression passed | Seconds | Manual checks explicitly reported |
|---|---:|---:|---|
| P9.1 | 207 | 14.632 | 9/9 |
| P9.2 | 219 | 12.064 | 20/20 |
| P9.3 | 231 | 12.084 | 25/25 |
| P9.4 | 243 | 12.222 | 24/24 |
| P9.5 | 261 | 11.560 | Live demo passed; remaining library checks completed in P9.8 |
| P9.6 | 273 | 19.100 | 25/25 |
| P9.7 | 283 | 19.100 | 25/25 |

128 explicitly counted manual passes outside P9.5; 76 additional regression tests versus P8. Books demo: 60 directory records, five details, zero errors, repeated in P9.7. P9.7 initially overwrote existing diagnostic performance helpers and tests, causing ImportError; corrective commit restored original and new tests. User retest passed 283/283. Responsiveness and timing logs confirmed; no controlled speedup measurement.

## Final release gate — passed

1. Pull feature/gui-improvements; record SHA and Python version.
2. Run unittest discovery (283 expected) and compileall.
3. Start application; confirm saved workflows, preferences, history and table layouts survive restart.
4. Load bundled Books demo, validate and run; expect 65 records, zero errors. Export standalone script and independently execute according to its CLI; compare counts, URLs, relationships and errors.
5. Complete custom template save, duplicate, export/import, restart persistence, deletion and replacement checks; reject invalid JSON/URL and protect built-ins and saved workflows.
6. Confirm no terminal errors; report deviations and working tree status.
7. Explicitly approve dev promotion after validation; recheck ancestry and never force push.

## Limitations

Structural templates omit selectors and site URLs. Separate demo includes public sandbox selectors. History stores latest summary only, no backfill, domain-only unsaved website activity. Dynamic tables excluded from persistent layouts. Cancellation cooperative; widget creation and JSON rendering remain on GUI thread. No live external consumer integration or executable packaging. Compilation, independent export execution and final release gate confirmed by user.

## Branch review

dev: 24e145ab81333ab82dcc5833cc2a7a0da91052a1
main: c7519607e9c2bc69c72af4ff06165437341cf6bb

Feature code head was 9 commits ahead and 0 behind dev. Documentation-only increment follows. No merge or tag performed.

## Final evidence — 2 December 2026

User confirmed 283/283 regression tests, successful compileall, clean working tree, P9-T 8/8, P9-U 8/8 including independent exported script and matching relationships, and P9-V 13/13 including invalid URL and JSON rejection and deletion safeguards. 29/29 final functional checks; 157 individually counted manual passes across Phase 9 excluding earlier demo-only observations. User explicitly approved promotion into dev and start of P10. Final tested documentation head: `e6b7201587cbcd139d80b7cb0f7bd357e1d2f30d`. Exact Python patch version and final test runtime not supplied. Main remains unchanged.
