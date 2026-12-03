# P10 final validation record

Release candidate target 1.0.0-rc.1. User-confirmed Windows release candidate results:

| Increment | Regression | Functional |
|---|---:|---:|
| P10.1 | 288 | 15/15 |
| P10.2 | 293 | 26/26 after browser retest |
| P10.3 | 307 | 26/26 |
| P10.4 | Covered by final 319 | Combined gate passed |
| P10.5 | 319 | 20/20 |

P10.2 intermittent WebEngine freeze, five later diagnostic checks passed; P10.3 both modes passed. Root cause unresolved. P10.4 same-machine isolation and independent Windows test reported passed in final gate.

Final gate: 319 regression tests, compileall, clean working tree, rebuild, isolated two-launch smoke test, package ZIP, verify SHA-256, extract to separate folder and confirm version and GUI using fresh explicit data directory, Books demo 65 records and zero errors, persistence and normal data protection. Independent clean-machine evidence recorded separately if available. Public distribution also requires dependency license/notice review and a signing decision. No publication or tag until explicitly approved.

### Windows test cleanup correction

Final user run discovered 319 tests with nine errors in test_app_data, all WinError 32 during temporary directory cleanup. Test fixture and snapshot assertion used sqlite3 connection context managers which do not close handles. Explicit contextlib.closing now wraps both test connections, with transaction commit retained in setup. Production snapshot code already explicitly closes both connections. No application changes, no suppressed cleanup errors and no removed tests. Windows retest passed 319/319.

### Isolated version process correction

User reported correct RC version text but combined exit-code/regex check rejected it. Existing regex accepts that text; exact cause not verified on Windows. Replace Start-Process/Refresh with directly owned System.Diagnostics.Process, capture streams asynchronously, retain timeout and check actual exit status separately from exact RC version. Use same direct process ownership for both GUI launches. No executable changes; 319 tests passed; isolated session completed.

## Release candidate sign-off — 3 December 2026

Tested repository head: `50883fcd7aaf4865c894ac7cad9dc94b7d2025a7`. User-run Windows regression: 319/319 in 22.640 seconds; compilation and clean working tree confirmed. All 20 final checks passed, including isolated two-launch smoke test, database checks, Books demo (60 directory + 5 details, zero errors), Visual Inspector and Selenium, standalone/results export, saved data persistence, backup/isolation, ZIP creation/extraction, SHA-256 match, extracted executable launch, RC identity and packaged runtime, guide/manifest and no unexpected errors. Independent Windows testing reported passed; exact OS/build and dependency versions not supplied. ZIP Explorer size 232,544 KB. Both regression corrections passed retest. P10.4 validated as part of combined P10.5 gate; no separate 313-test run reported. User approved dev promotion and preparation of final 1.0.0. No public publication or tag approved. Unsigned distribution, dependency licensing review and historical intermittent WebEngine issue remain documented.

## Final 1.0.0 preparation

Release stage suffix removed; milestone P10.5 retained. Smoke script and static test expect exact final version, package name derives from central identity, user/build guides updated. No scraping, storage or browser behaviour changes. Final 1.0.0 binary, 319-test regression, compilation, smoke and distribution verification pending. RC evidence above is not final-binary evidence. Main and tags unchanged.

## Final 1.0.0 sign-off — 3 December 2026

User confirmed all 12 final verification checks on dev at `899ad6c30cf26b17d3a506baa65c29adb0087d1a`: version 1.0.0, 319/319 regression tests, compilation, executable build, isolated smoke test, ZIP generation, SHA-256 match, extraction, extracted executable launch, Books demo 65 records and zero errors, and no unexpected errors. Independent Windows testing was reported passed for the RC. Final test runtime and exact independent OS details not supplied. User approved promotion to main and v1.0.0 Git tag, explicitly excluding public binary publication. Planned development closed; maintenance only. The final sign-off commit changes documentation only, not executable code. Unsigned binaries, third-party redistribution review and historical intermittent WebEngine issue remain documented. Git tag creation requires a separate Git operation; no binary upload or GitHub Release is part of this closure.
