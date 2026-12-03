# P10 final validation record

Release candidate target 1.0.0-rc.1. User-confirmed Windows results through P10.3:

| Increment | Regression | Functional |
|---|---:|---:|
| P10.1 | 288 | 15/15 |
| P10.2 | 293 | 26/26 after browser retest |
| P10.3 | 307 | 26/26 |
| P10.4 | 313 expected | Pending |
| P10.5 | 319 expected | Pending |

P10.2 intermittent WebEngine freeze, five later diagnostic checks passed; P10.3 both modes passed. Root cause unresolved. P10.4 same-machine isolated test and independent clean Windows machine test not yet confirmed.

Final gate: 319 regression tests, compileall, clean working tree, rebuild, isolated two-launch smoke test, package ZIP, verify SHA-256, extract to separate folder and confirm version and GUI using fresh explicit data directory, Books demo 65 records and zero errors, persistence and normal data protection. Independent clean-machine evidence recorded separately if available. Public distribution also requires dependency license/notice review and a signing decision. No publication or tag until explicitly approved.

### Windows test cleanup correction

Final user run discovered 319 tests with nine errors in test_app_data, all WinError 32 during temporary directory cleanup. Test fixture and snapshot assertion used sqlite3 connection context managers which do not close handles. Explicit contextlib.closing now wraps both test connections, with transaction commit retained in setup. Production snapshot code already explicitly closes both connections. No application changes, no suppressed cleanup errors and no removed tests. Windows retest pending (319 expected).

### Isolated version process correction

User reported correct RC version text but combined exit-code/regex check rejected it. Existing regex accepts that text; exact cause not verified on Windows. Replace Start-Process/Refresh with directly owned System.Diagnostics.Process, capture streams asynchronously, retain timeout and check actual exit status separately from exact RC version. Use same direct process ownership for both GUI launches. No executable changes; 319 tests expected. Windows retest pending.
