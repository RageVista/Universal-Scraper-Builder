# P8 — External application integration

Status: P8.1 architecture review completed; implementation pending.
Baselines reviewed: Universal Scraper Builder dev `442b036cc126f794b2cf700a07ca5df097c9defd`; ImageScraper dev `a2c7e9cf787965b12275a51a6f6ac4e0ab5e9df2`. P7 regression baseline: 137 tests passed on Windows.

## Existing architecture

Builder: core/models.py defines SiteConfig and field roles; workflow.py links stages using source_stage/source_field and preserves record IDs, parent_id, source URL and data. workflow_export.py generates standalone Python or modular ZIP with the shared runtime; verification compares bounded internal and exported execution. Existing JSON results are not an integration manifest.

ImageScraper: scrapers/base.py defines BaseScraper.supports, scan_profile and scan_details, returning ProfileResult and DetailResult. app/scraper_registry.py declares ScraperSpec capabilities, not execution; new capabilities require corresponding dispatch. app/gui.py instantiates an explicit adapter list and uses existing workers; name_search.py and actress_source_lookup.py have separate dispatch. Some site-specific result shapes differ. README is historical; actual source contracts take precedence.

## Proposed architecture

```mermaid
flowchart LR
 A[Saved builder workflow] --> B[Explicit field mapping]
 B --> C[Versioned manifest and validation]
 C --> D[Local package preview and export]
 D --> E[Consumer review and compatibility validation]
 E --> F[Explicit adapter registration]
 F --> G[Existing read-only scan workers]
 G --> H[Existing user-controlled review/import]
```

Start with a neutral, synthetic, authorized public-media fixture and no real personal records. Keep discovery separate from download, database mutation and identity matching. No automatic imports, file downloads, remote code execution, credentials, browser cookies, challenge bypass, or changes to existing registered sites. No claims that an image URL is full-resolution or verified. Generated configurations must be treated as untrusted data; reject embedded custom Python and unsupported browser/manual authentication steps for initial integration. Require explicit review before any adapter registration; no importing arbitrary Python modules from packages. Exact supported domain checks, bounded request budgets, cancellation and validation of URLs, including redirects and destination policy, must be designed and tested before any live integration. Local fixtures use an explicitly isolated test path.

## Proposed increments

| Increment | Deliverable | Acceptance criteria |
|---|---|---|
| P8.1 | Architecture review and roadmap | Both baselines and actual interfaces documented |
| P8.2 | Versioned integration manifest | Round-trip data-only config, required fields, unknown-version rejection, explicit limits |
| P8.3 | Mapping editor and pure mapping functions | Explicit scalar/list mapping, preserved record relationships, no guessing or merging identities |
| P8.4 | Compatibility validation and preview | Reject unsupported rules/capabilities, invalid URLs, missing fields, and unsafe packages; dry run only |
| P8.5 | Portable local integration package | Manifest and mapping export, deterministic fixtures, no arbitrary executable module loading |
| P8.6 | Consumer import and adapter registration design | Review-first, disabled by default, no existing-site collisions or database writes during preview |
| P8.7 | End-to-end integration tests | Synthetic authorized fixture, cancellation/errors, result parity, no side effects, regression suites for both apps |
| P8.8 | Documentation and release validation | Actual test evidence and explicit branch integration approval |

## Mapping design (proposal, not a frozen schema)

Builder source fields are explicitly mapped into neutral profile/catalogue and media-reference records. The consumer adapter boundary must preserve scalar vs list fields and parent/child association, not flatten unrelated galleries into a single record. ProfileResult has name, source_url, aliases, image_url, description, links, metadata, metadata_provenance and external_sources. DetailResult has images, links, image_sources, image_host_observations, invalid_links, photo_sets, metadata, metadata_provenance and external_sources. Initial implementation should validate against a synthetic generic fixture; specialized site discovery, forum-specific imports, image download, identity linkage and host resolution are outside the initial contract. Optional capabilities stay disabled unless corresponding paths are implemented and tested.

## Test plan

P8.1: confirm branch baseline, read documentation, run existing 137-test suite locally. Later increments add schema/mapping unit tests, malformed input and package safety checks, and bounded offline fixture tests. Do not call unexecuted tests passed. Existing ImageScraper dev/main remain unchanged during architecture review. No application code changes in P8.1.
