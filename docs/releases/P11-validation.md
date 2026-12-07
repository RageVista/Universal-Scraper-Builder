# P11 release validation — 1.1.0

## Release candidate sign-off — 7 December 2026

User-reported regression: 365/365, 19.450 seconds. Tested application revision: `0152e51a35908c1192483e802dee0f1578474180`. All 16 final Windows packaging checks passed: build, icon, two-row navigation, grouped Process layout, saved preview placement, connection test, empty and required filtering, parent groups, quality statistics, saved configurations, standalone export/execution, Books workflow, same-machine isolated smoke test, normal close and no unexpected Python exceptions. P11.9A–C previously passed 361 tests and 21 manual checks. D–E functioning confirmed by user. Remote dev integration independently verified at `8120ca09f7f1f5dde990df08265ba108b39bfb26`; tests were not independently rerun by assistant.

## Final release preparation

Remove rc1 suffix, identify milestone P11.9, align smoke script and regression assertion, update current guides and roadmap. No scraping or storage behavior changes. Final source and frozen builds must report Universal Scraper Builder 1.1.0 (P11.9).

## Final gate — pending

- Clean working tree, 365 regression tests, compilation and exact source version.
- Rebuild Windows onedir executable, verify exact frozen version, icon and same-machine isolated two-launch test.
- Create local unsigned ZIP and SHA-256, verify checksum, extract to fresh folder, launch with fresh explicit data directory, verify Books workflow and teaching-process export including parent grouping/quality filters.
- Confirm normal shutdown, persistence and no unexpected errors. Record tested revision and actual results before stable promotion.
- Independent clean-machine testing for this version not yet established. Public redistribution requires dependency license/notice review and signing decision; no public binaries planned.

Limitations: two-level parent grouping, up to five sequential linked stages, no automatic access-control bypass, metadata/URL discovery only. HTTP access and selector quality depend on site. Historical intermittent WebEngine issue root cause unresolved. ZIP manifest records packaging-time source revision, not independent build provenance.

Main and release tags remain unchanged during preparation.
