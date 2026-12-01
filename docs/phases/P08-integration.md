# P8 — External application integration

Status: P8.1–P8.8 documentation and implemented offline draft scope complete; feature branch awaiting merge approval. Live consumer integration remains deferred.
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


## P8.2 — Version 1 manifest

The new core/integration_manifest.py module converts enabled stages to a data-only JSON manifest. It does not execute or install anything. Existing storage and standalone exports are unchanged. The first schema uses exact keys, a fixed target and version, discovery-only capability, empty reserved mapping, and a request budget. The manifest strips database IDs and unused navigation metadata; it preserves stage IDs, source links, selectors and execution settings. Unsupported features are rejected rather than silently converted. Initial rules support simple selectors, text/URL extraction and string fallback selectors only; transformations, conditions, validations, Selenium and nontrivial navigation are deferred. Start/sample URLs require the exact declared DNS hostname, HTTP(S), default port, no credentials/query/fragment. This is structural validation, not destination/DNS/redirect enforcement; no live execution is enabled. Limits: 256 KiB JSON, 10 stages, 100 fields per stage, 10 pages, 25 inputs, 5 workers, 0.5–60 seconds delay, 250 estimated attempts including one retry per possible page. Budget does not account for redirects and is not runtime enforcement. Duplicate JSON keys and unknown schema versions rejected. Explicit mapping arrives in P8.3. No GUI yet.

APIs: manifest_from_workflow(name, domain, stages, description), validate_manifest(data), dumps_manifest(data), loads_manifest(text). Run python -m unittest tests.test_integration_manifest -v or discovery if tests is not a package; full suite python -m unittest discover -s tests -v. Twelve new tests: tester confirmed 149/149.


## P8.3 — Generic field mapping and preview

P8.2 tester reported 149/149 tests passed in 11.601 seconds. Mapping now accepts explicit stage-ID to destination/source dictionaries. Generic destinations: title and description (scalar), reference_urls (list). Source fields must exist, with matching URL/text semantics; $page_url is available only for reference_urls. Scalar ambiguity produces an empty value and warning, not a guessed value; lists deduplicate and omit syntactically invalid URLs with warning. Missing values produce warnings. No fetching, semantic verification, external registration or database writes. All records and parent IDs are preserved, including unmapped records. Completed error-free report required; stage IDs and parent relationships validated; preview capped at 5000 records. GUI additionally compares a deep copy of the executed stage configuration to the current stages and loaded snapshot. Core projection alone does not prove provenance. Mapping remains transient and resets on reload.

Integration / Export tab: Load Current Workflow, choose mappings, Preview Manifest, Preview Existing Results, Clear Mapping. Use a compatible Books to Scrape workflow (Requests, exact same hostname, no transformations, conditions, validations or browser navigation; within P8.2 limits). Use a plain URL directory stage with product_name and product_url and optionally a linked detail stage. Run Full Workflow; load current workflow in Integration / Export; map title to product_name and reference_urls to product_url. Preview Manifest and Existing Results. Verify ID and parent preservation, unmapped fields omitted, clear resets mapping, and changed stage configuration rejects stale previews. Existing reports with errors or stopped status are intentionally rejected. No package export yet. Twelve new mapping tests: tester confirmed 161/161.


## P8.4 — Offline compatibility assessment

P8.3 regression: tester screenshot confirms 161/161 in 5.226 seconds. A–E and four F checks explicitly confirmed; tester's subsequent "all passed" interpreted as covering the three remaining F checks. New validator assesses manifest configuration, CSS syntax (existing Soup Sieve dependency), required root title/reference_urls mapping, stage mapping coverage, matching executed snapshot, record relationships, populated root values, per-stage record coverage, URL syntax and mapping warnings. Root title/reference_urls are required by this draft policy; optional missing descriptions warn. Empty stages, incomplete root records, invalid mapped URLs and failed/stopped reports block draft readiness. Missing or stale evidence is not checked, never passed. Warnings alone permit draft review. No runtime destination policy, URL reachability, actual ImageScraper compatibility or package installation is established. No export yet; future export must recompute checks. GUI button Validate Compatibility uses the existing preview area and current snapshot guard. Twelve new tests: tester confirmed 173/173.

Manual checks: valid Books workflow with root title/product_name and reference_urls/product_url, optional detail mapping; validate before running (not checked), after successful run (draft ready if complete), clear mapping (not ready), change stage settings (stale snapshot blocked). Optional missing descriptions warn. No new network calls by validator.


## P8.5 — Data-only integration draft packages

P8.4 tester confirmed 26/26 manual checks and 173/173 regression tests in 4.896 seconds. New package module exports deterministic ZIP with manifest.json, package_info.json, validation.json (aggregate producer claims only), README.md and checksums.json. No raw records, executable code, cookies, credentials fields or database included; configuration text itself should be reviewed for secrets. Package reader requires exact names, rejects duplicates, extra files, oversized members, unsupported types, encryption, checksum mismatch and invalid version/schema. It reads bounded bytes into memory without extracting. Rechecks static compatibility independently; producer result claims are not authenticated or independently rerun. SHA-256 is integrity only, not signature. No network, runtime destination enforcement or external application registration. Export recomputes assessment after save dialog; warnings require confirmation; refuses overwrite and does not change saved workflows. Inspect Integration Package shows read-only metadata and manifest; does not replace active mapping. No runtime adapters yet.

Manual tests: run valid Books workflow, map required root fields, export to a new ZIP, inspect same ZIP, verify five files and verified integrity, cancel export, attempt export after clear mapping, inspect malformed ZIP and confirm rejection. Tester confirmed 185/185 (12 new tests).


## P8.6 — Receiving-side review simulation

P8.5 tester confirmed 185/185 regression tests in 5.564 seconds and 25/25 functional checks. P8.6 implements a generic catalogue review simulation inside Builder, not a deployed consumer integration. It independently invokes the bounded package inspector, reports static configuration and package hash, and produces a disabled registration preview. The pure review API accepts an optional caller-supplied inventory for exact DNS, overlapping parent/subdomain and case-insensitive name conflict checks; absence of an inventory is explicitly not checked. No live registry access, persistence, adapter installation, runtime execution, database writes or changes to ImageScraper. The GUI Review Package (Simulation) button uses no inventory and therefore reports conflicts not checked. Actual consumer compatibility remains not checked. Ten new unit tests: tester confirmed 195/195. Manual test: select exported Books package, verify static/integrity fields, unknown inventory, disabled registration and unchanged workflow; reject invalid ZIP. P8.7 should use synthetic offline generic fixtures; no personal record collection or live integration.


## P8.7 — Offline end-to-end pipeline verification

P8.6 tester confirmed 195/195 regression tests in 5.023 seconds and 15/15 manual checks. Twelve new pipeline tests use real workflow execution and HTML extraction with an injected in-memory fetcher, two generic catalogue items and their detail pages. Requests Session.request is patched to reject network access. Tests cover exact values and parent linkage, manifest round-trip, compatibility, export/review parity using the original local report, deterministic packages across runs, cancellation before and during fetching, synthetic fetch failure, invalid mappings, caller-reported stale provenance, inventory conflicts, tampered packages, exclusion of extracted content and input immutability. The receiving review is still a simulation, not independent execution of imported rules. No actual consumer registry, database integration or network destination enforcement is tested. Tester confirmed full suite 207/207 in 11.109 seconds. No GUI changes. Run targeted tests with python -m unittest discover -s tests -p "test_integration_pipeline.py" -v, then full regression.


## P8.8 — Release documentation and scope reconciliation

User-run regression and manual evidence consolidated in [P8 validation](../releases/P08-validation.md). [User guide](../integration-drafts.md) documents supported export and review workflows. The implemented release is a Builder-only offline draft milestone. Original proposed live receiving application registration, independent consumer execution and regression testing of both applications were not delivered; they must not be represented as completed. No new runtime code or tests in this increment. Branch merge requires explicit approval.
