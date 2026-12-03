# P10 — Release and executable packaging

Baseline: Phase 9 merged into dev at 43fa4e5964abe29f85f168a7784a01399744e0e1; user confirmed 283 regression tests, 29 final functional checks, compilation and clean working tree. Separate feature/release-packaging branch. Main untouched.

| Increment | Scope |
|---|---|
| P10.1 | Central release identity, About information, version CLI |
| P10.2 | Windows executable build specification and repeatable build script |
| P10.3 | Data and resource paths, packaging compatibility |
| P10.4 | Clean Windows executable smoke tests |
| P10.5 | Distribution, checksums and release validation |

## P10.1

Provisional first public version target 1.0.0, development label 1.0.0-dev; not a released binary or tag. Central version.py provides display title and CLI. Settings About shows version, milestone, source/frozen runtime, Python and actual database directory. Startup log includes version. --version exits before importing Qt or creating data directories. Existing Qt application identity and storage path deliberately unchanged until migration review. Five new tests, expected 288, not independently run. Test source CLI, module CLI, About, startup title, saved data retention and full regression. P10.2 will review PyInstaller and Qt WebEngine/Selenium requirements before building. No executable built yet.

P10.1 user confirmed 288/288 tests, compilation, clean working tree and all 15 checks.

## P10.2

Tracked onedir console spec, Windows PowerShell build script, separate build requirements and smoke guide. Qt hooks and Selenium data/binaries; component checks and frozen/source version comparison. Five static configuration tests, expected 293 total. Build and GUI smoke tests pending on Windows. No binary release, signing, migration or single-file build yet. See [Windows build guide](../windows-build.md).

P10.2 user confirmed 293 regression tests, compilation and all 26 build/executable/scraping checks, including WebEngine and Selenium.

## P10.3

Fixed product directory, explicit first-run legacy copy, separate data-dir override, local backup and open folder controls. No automatic merge or overwrite. Ten new pure tests, expected 303. Windows migration and rebuilt executable checks pending. See [application data](../application-data.md).

### P10.2 browser follow-up and P10.3 integration

User reported an intermittent packaged Visual Inspector freeze after initial build success. Five subsequent diagnostic checks passed: source, packaged software mode, packaged normal mode, responsiveness and Stop Browser. Chromium GLES context errors were reported in software mode, and the HTTPS sandbox blocked an insecure HTTP script. Root cause remains unconfirmed; do not claim permanent resolution. Normal rendering remains default; optional --browser-software preserves security settings and can be combined with --data-dir. Added progress, renderer termination and load warning diagnostics; native GUI deadlocks may prevent signals/timers. P10.3 code already present at 6a5db0a; integrated prepared diagnostics without replacing storage migration. Expected 307 tests (303 storage baseline + four diagnostic tests), pending user regression/rebuild. P10.3 migration, backup and path consistency require local validation. No changes to dev/main.

P10.3 user confirmed 307/307 regression tests, compilation, and all 26 functional checks: migration/data retention, backup/isolation and rebuilt executable including normal/software Visual Inspector. Historical intermittent graphics issue remains documented; no recurrence in latest checks.

## P10.4

Added a relocated same-machine smoke runner with isolated data, separate working directory, reduced PATH and cleared Python/Qt variables, bounded version check and two interactive GUI launches. Retains test files and restores process environment. Six static regression checks, expected 313. Independent Windows machine or Sandbox test remains separate; no claim of clean-machine compatibility until actually run. See [clean Windows test](../clean-windows-test.md). No changes to storage migration or packaging mode.

## P10.5

Local unsigned release candidate 1.0.0-rc.1; package script checks clean tree and executable version, creates ZIP with user guide and manifest, verifies archive content and generates SHA-256 sidecar. Six new synthetic tests, expected 319. P10.4 results not supplied; carry forward final isolated smoke run. No release publication or branch promotion. See [validation record](../releases/P10-validation.md).

### Windows test cleanup correction

Final user run discovered 319 tests with nine errors in test_app_data, all WinError 32 during temporary directory cleanup. Test fixture and snapshot assertion used sqlite3 connection context managers which do not close handles. Explicit contextlib.closing now wraps both test connections, with transaction commit retained in setup. Production snapshot code already explicitly closes both connections. No application changes, no suppressed cleanup errors and no removed tests. Windows retest passed 319/319.

## Release candidate sign-off — 3 December 2026

Tested repository head: `50883fcd7aaf4865c894ac7cad9dc94b7d2025a7`. User-run Windows regression: 319/319 in 22.640 seconds; compilation and clean working tree confirmed. All 20 final checks passed, including isolated two-launch smoke test, database checks, Books demo (60 directory + 5 details, zero errors), Visual Inspector and Selenium, standalone/results export, saved data persistence, backup/isolation, ZIP creation/extraction, SHA-256 match, extracted executable launch, RC identity and packaged runtime, guide/manifest and no unexpected errors. Independent Windows testing reported passed; exact OS/build and dependency versions not supplied. ZIP Explorer size 232,544 KB. Both regression corrections passed retest. P10.4 validated as part of combined P10.5 gate; no separate 313-test run reported. User approved dev promotion and preparation of final 1.0.0. No public publication or tag approved. Unsigned distribution, dependency licensing review and historical intermittent WebEngine issue remain documented.

## Final 1.0.0 preparation

Release stage suffix removed; milestone P10.5 retained. Smoke script and static test expect exact final version, package name derives from central identity, user/build guides updated. No scraping, storage or browser behaviour changes. Final 1.0.0 binary, 319-test regression, compilation, smoke and distribution verification pending. RC evidence above is not final-binary evidence. Main and tags unchanged.

## Final 1.0.0 sign-off — 3 December 2026

User confirmed all 12 final verification checks on dev at `899ad6c30cf26b17d3a506baa65c29adb0087d1a`: version 1.0.0, 319/319 regression tests, compilation, executable build, isolated smoke test, ZIP generation, SHA-256 match, extraction, extracted executable launch, Books demo 65 records and zero errors, and no unexpected errors. Independent Windows testing was reported passed for the RC. Final test runtime and exact independent OS details not supplied. User approved promotion to main and v1.0.0 Git tag, explicitly excluding public binary publication. Planned development closed; maintenance only. The final sign-off commit changes documentation only, not executable code. Unsigned binaries, third-party redistribution review and historical intermittent WebEngine issue remain documented. Git tag creation requires a separate Git operation; no binary upload or GitHub Release is part of this closure.
