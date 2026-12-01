# P8 release validation — 1 December 2026

Status: Builder-only offline draft milestone tested; release review pending.

Tested code commit: `6e550e83b4807855cdfb3c99a6ffa1afaa208c33` on feature/external-integration.
Environment: user-run Windows development environment; exact dependency versions not captured. Test evidence is user-reported, not independently executed by the documentation author.

| Increment | Regression passed | Runtime (seconds) | Manual checks passed |
|---|---:|---:|---:|
| P7 baseline | 137 | 10.781 | — |
| P8.2 | 149 | 11.601 | — |
| P8.3 | 161 | 5.226 | 35 |
| P8.4 | 173 | 4.896 | 26 |
| P8.5 | 185 | 5.564 | 25 |
| P8.6 | 195 | 5.023 | 15 |
| P8.7 | 207 | 11.109 | — |

Final user terminal excerpt:

```text
Ran 207 tests in 11.109s

OK
```

70 additional tests versus P7. 101 reported manual checks across A–P; final three F checks were inferred from the user's later all-passed confirmation. No new manual GUI changes in P8.7.

## Manual evidence

| IDs | Area | Passed |
|---|---|---:|
| A–B | Startup and workflow load | 10/10 |
| C–D | Manifest and result preview | 13/13 |
| E–F | Stale result and clear mapping | 12/12 |
| G–H | Compatibility without and with results | 15/15 |
| I–J | Missing mappings and stale configuration | 11/11 |
| K–L | Export and inspection | 15/15 |
| M–N | Export protection and invalid ZIP | 10/10 |
| O–P | Review simulation and invalid ZIP | 15/15 |

## Release boundary

Delivered: versioned data-only manifests, generic mapping, offline compatibility, bounded package inspection, checksums, disabled registration preview and fixture-based pipeline tests. Not delivered: actual consumer adapter, registry integration, import into another application, runtime network destination enforcement, independent consumer regression suite or package authentication. No claim of live deployment readiness. Existing standalone scraper features unchanged by P8.8.

## Branch state at documentation preparation

- dev: 442b036cc126f794b2cf700a07ca5df097c9defd
- main: c7519607e9c2bc69c72af4ff06165437341cf6bb
- feature branch: tested code commit above, followed by documentation-only changes.

Before merging, review scope, pull documentation and optionally rerun full suite. Explicit approval required. No release tag or merge performed.
