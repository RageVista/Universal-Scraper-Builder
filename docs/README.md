# Development documentation

This section records why features were built, how to reproduce tests, and what was actually observed. It is intended for contributors as well as users.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| [P1](phases/P01-foundation.md) | Application foundation | Implemented |
| [P2](phases/P02-visual-selector.md) | Visual selector builder | Implemented |
| [P3](phases/P03-workflows.md) | Multi-stage workflows | Implemented |
| [P4](phases/P04-extraction.md) | Advanced extraction and transformations | Implemented |
| [P5](phases/P05-navigation.md) | Browser navigation | Tested milestone |
| [P6](phases/P06-automatic-analysis.md) | Automatic website analysis | Tested milestone |
| [P7](phases/P07-debugging.md) | Advanced debugging and diagnostics | Tested milestone |
| [P8](phases/P08-integration.md) | Portable integration drafts and offline review | Tested milestone; merged into dev |
| [P9](phases/P09-gui-settings.md) | GUI improvements and settings | Validated; merged into dev |
| [P10](phases/P10-release-packaging.md) | Release and executable packaging | Version 1.0.0 validated; development complete |
| [P11](phases/P11-website-following-process.md) | Website Following Process | RC validated; merged into dev; final release verification pending |

![Roadmap](images/roadmap.svg)

## How to read the records

- [P11 release validation](releases/P11-validation.md): 365 regression tests and 16 final RC packaging checks; final version verification gate.

- [P10 final validation](releases/P10-validation.md): final 1.0.0 sign-off and release limitations.

- [P9 validation](releases/P09-validation.md): 283 regression tests and final release gate.
- [Books demonstration](books-demo.md): repeatable fresh-install test.

- [P8 release validation](releases/P08-validation.md): 207 user-run regression tests and 101 manual checks; offline scope only.
- [Integration draft guide](integration-drafts.md): export, inspect and simulate receiving-side review.

- [P7 release validation](releases/P07-validation.md): final regression and functional evidence, with limitations.

- [Testing methodology](testing-methodology.md): repeatable test protocol and evidence conventions.
- [P6 release validation](releases/P06-validation.md): actual regression counts, functional results and known defects/fixes.
- P1–P4 guides are retrospective feature descriptions and reproducible test plans; original per-phase test counts/screenshots were not recovered for this documentation update. Do not interpret expected results as historical proof.
- P5 and P6 include recorded user-run observations. Diagrams are newly authored illustrations, not captured application screenshots.

## Completed P7 work

Central diagnostics, HTTP inspection, HTML snapshot comparison, failed-selector analysis, alternate selectors, missing fields, retry/recovery, execution timeline, performance statistics and diagnostic export. These features are implemented and validated; see [P7 validation](releases/P07-validation.md).

## Maintaining this documentation

Every new phase should add or update its phase guide and a dated validation record. Include the tested commit, environment, commands, test IDs, expected vs actual, failures and fixes, remaining limitations, and evidence references. Use redacted screenshots when available. Never publish credentials, cookies, private paths, personal identifiers or private website content. Mark unexecuted tests as pending.
