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
