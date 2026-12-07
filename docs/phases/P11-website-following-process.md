# P11 — Website Following Process

Baseline: validated 1.0.0, main/dev 4b2a85969f86a18080d453193b3f3861b164d2d5. New feature branch; stable branches untouched.

P11.1: independent tab with URL, Requests/Selenium selection, lazy embedded Visual Inspector, click-to-capture named fields, text/attribute/absolute URL extraction, field table, remove/clear, worker-based live test, Python preview/export. Draft binds to the actual selected browser page URL; different-page capture requires clearing. Preview uses Qt WebEngine; selected backend is used by Test Fields and exported script. Sessions are not shared. Named values are independent lists, not grouped records. No persistence, multistep navigation, pagination, automatic execution, or generated-code execution inside the UI yet. Ten new tests expected (329 total). Windows GUI validation pending.

Next: editable ordered actions, saved process drafts, follow-link stages and record grouping, then workflow integration and export validation. No changes to existing workflow formats.

Manual: load Books sandbox, enable Inspect Elements, select price, Assign Selector, name price, choose text; select book link, name book_url, href with resolve URLs; test Requests then Selenium, review values, generate/export script and execute separately. Check invalid names/duplicate protection, removal/clear, cancellation and existing tabs.

### P11.1 UI correction

User screenshot showed inherited predefined field dropdown. Custom capture mode now replaces it with inline New field name, Resolve relative URLs and Add Field; hides unused record-container button; defaults to text and uses selected attribute. Existing Visual Inspector keeps its original roles and assignment. Add Field disabled until a selection is received and after navigation or renderer termination. Naming errors retain entered name for correction; successful capture clears name only. Added one core test for extracting two attributes from one element (330 total expected). Windows validation pending.

### P11.1 compact layout

Combined inspector and captured fields into one resizable right sidebar with Inspect, Fields (count), Results and Python tabs. Website preview occupies the remaining space; duplicate browser address/load controls hidden in this mode. Inspect stays selected after capture, field count updates, test and generation switch to Results and Python respectively. Separate results and code views invalidate on draft changes. Stop available on Results during background test. Original Visual Inspector defaults unchanged. Existing 330 tests expected; Windows GUI layout validation pending.

### Guided process prototype

Compact sidebar already present at f9c8971. Added Process tab with repeating ancestor suggestions (heuristic, explicit selection), record container highlighting, next-link capture and bounded pagination, one linked detail stage opened from a selected href example, stage switching, ordered read-only process summary, full workflow test/export using existing engine. Directory pagination completes before detail jobs; no per-record interleaving yet. Select record-relative CSS selectors (e.g. h3 > a) and verify results; automatic selector rebasing and saved drafts not implemented. Default one worker and one-second request start delay, five detail inputs, one page until pagination configured. Four tests added (334 expected); Windows GUI and runtime tests pending. Existing stable branches untouched.

### P11.3 first increment

User JSON verified 60 directory records, five linked details; default five-input limit was deliberate but unclear. New full mode defaults to 1000 detail URL safety cap, sample mode defaults to five, directory-only ignores child draft. Run/export share selected mode. GUI report includes discovered/scheduled/processed/not-scheduled counts, not successful-request count. Table value mode suggests a checked row-specific structural selector when clicking a td with a th sibling; displays row label, but row order changes can invalidate it. True label-based matching, automatic relative selector rebasing, cardinality warnings, and combined output remain pending. Three added tests (337 expected). Windows test pending. No stable branch changes.

### P11.3 syntax correction

User compileall identified malformed escaped quotes in coverage and table-row status f-strings. Removed the erroneous backslashes from both lines; added a source compilation regression test covering every application Python file without importing Qt or writing bytecode. Expected 338 tests. Windows regression and GUI validation pending.

### P11.4 first increment — visible execution and process tree

User confirmed P11.3 execution modes and table tests, supplied full and exported JSON with 60 directory + 60 detail records. User reported 337 tests; branch also contains an added source compilation test, so current baseline expected 338. P11.4 adds two tests (340 expected). Always-visible progress strip uses existing workflow monitor via queued Qt signal. Directory pagination is indeterminate until input completes; detail progress measures processed inputs, not successful requests. Final status shows pages/records/errors, cancellation and failures are explicit. Process summary replaced with hierarchical tree; double-click field selects it, stage selects page. Field rename and reorder controls added, linked source name updated on rename. Arbitrary step reordering, persistence, nested output and selector improvements remain pending. No shared workflow engine changes or stable branch changes. Windows GUI and suite pending.

### P11.4 persistence

Added Save/Load Process JSON with versioned bounded data-only validation, atomic replacement, incomplete draft support, explicit replacement confirmation, saved stage preview without clearing fields, no automatic network on load. Preserves both stages, fields, selectors, pagination, method, link source, limits and run mode. Six tests added (346 expected including prior progress/tree tests). Windows validation pending. Combined output and arbitrary action editing remain pending.

### P11.4 sign-off — 7 December 2026

User reports 346/346 regression tests, compilation, 32/32 manual checks passed. Mixed-content warning on Books to Scrape is Qt WebEngine blocking the site's HTTP jQuery script on an HTTPS page; no functional failure reported. No browser security settings changed.

### P11.5 sequential linked stages

Up to five sequential page stages; each follows a named href URL field from its immediate predecessor. Existing version 1 teaching JSON stays compatible. Full/sample limits apply separately to each linked stage; directory-only runs root. Append from last stage, remove a stage with its dependent tail after confirmation, rename propagates to immediate child, removal/clear protects linked fields. Replacing an earlier stage clears later dependents after confirmation. No arbitrary branching or shared-URL dedup across parents. Four additional tests (350 expected), GUI and regression validation pending.

### P11.5 sign-off

User reports 350/350 regression and 23/23 manual checks passed, including independent three-stage export. Mixed-content and document.write warnings are website-originated; browser protections unchanged.

### P11.6 field properties and cleanup

Edit name, selector, attribute, URL flag and up to 20 ordered built-in cleanup operations; manual sample preview; no custom code. Existing rename retains cleanup, linked URL type protected. Version 1 saved drafts remain readable; optional transformations stored and passed to shared workflow runtime and standalone workflow export. Legacy single-page generator rejects cleanup rather than silently ignoring it. Four tests added (354 expected). Automatic duplicate-prefix removal, live DOM preview and label-based table matching remain pending. Windows validation pending.

### P11.6 sign-off

User reports 354/354 regression and 31/31 manual checks passed. JSON evidence to follow.

### P11.7 output formatting

Three output formats: staged retains existing report and coverage; combined adds one root record with stage-qualified linked field lists; nested adds recursive child records. All retain original stages for diagnostics and do not discard duplicate or unmatched root records. GUI and standalone share formatter, exported CLI supports --output-format override. Existing config files default to staged. Configuration is pretty-printed in generated Python, runtime remains shared and embedded. Three new tests (357 expected). Windows validation pending.

### P11.8 UI stability correction

User reports 357 regression tests and 22/29 final functional checks passed. Loading a saved process after stopping a run hides the preview splitter pane and leaves old run progress. Keep pane visible with placeholder, disable stale capture until explicit preview, reset old output/progress on successful replacement, prevent splitter collapse and size process tree first column to content. Invalid/cancelled load remains unchanged. Windows retest pending; no new automated tests in this patch.

### P11.7 and P11.8 sign-off / RC1

User reports 357/357 regression, 24/24 P11.7, 29/29 final functional and 14/14 layout correction checks passed. Three output formats and cleanup reported working. Added context menu for field, repeating group, pagination, linked stage and whole-process removal; confirmations and dependency protection, no disk deletion. New / Clear Process resets draft, output and preview. RC1 version and Windows smoke test expectation updated. New UI and package validation pending; no new automated tests. Stable branches unchanged.

### RC1 sign-off and packaging preparation

User reports 357/357 automated and 24/24 RC1 manual checks passed. Added original vector globe/workflow icon, About branding, multi-size ICO build generation, and packaged core source resources needed by standalone exporters. No new automated tests. Windows build and frozen export validation pending. Stable branches unchanged.

### RC1 layout refinement

Two-row main navigation keeps all 14 pages accessible without tab scrolling; full names and existing indices remain unchanged. Process controls grouped into six sections, compact two-line pagination, shorter labels and visible right-click hint. No extraction or configuration schema changes. Windows GUI and packaging retest pending.

### P11.9 A–C: record quality controls

Per-stage optional skip-empty and required-field filtering before record IDs and dependent URL scheduling. Candidate field-match counts and retained/filtered counts in report and Results summary. Older drafts default to no filtering. Standalone workflow uses same Stage runtime. Connection testing and nested groups remain next increments.

### P11.9 D–E: connection test and parent-group inheritance

User reports 361/361 regression and 21/21 functional checks passed for A–C. Add separate cancellable single-fetch connection test, no automatic fallback or access-control changes. Add optional nearest enclosing parent CSS group and per-field parent scope; preserve flat records, linked stages and pagination. Require child URL where inherited headings alone would otherwise retain placeholder cards. Two-level grouping only. Validation pending.

### P11.9 final sign-off — 7 December 2026

User reports 365/365 regression tests passed (19.450 seconds), D–E functioning, and all 16 final packaging checks passed: Windows build, icon, two-row navigation, grouped Process layout, saved preview placement, connection testing, empty/required filtering, parent inheritance, quality statistics, saved configurations, standalone export and execution, existing Books workflow, isolated Windows smoke test, normal shutdown and no unexpected Python exceptions. Tested application revision: `0152e51a35908c1192483e802dee0f1578474180`. The reported checks were performed by the user, not independently rerun by the assistant. Isolated smoke testing is on the user's machine, not independent clean-machine certification. P11.9 implementation and validation complete; integrate by fast-forward into dev. Version remains 1.1.0-rc1 until final release preparation. Main, tags and public binaries unchanged.

### Final 1.1.0 sign-off — 7 December 2026

All 14 final release checks reported passed, including 365 regression tests and verified local distribution checksum. See [P11 release validation](../releases/P11-validation.md). User approved stable promotion and v1.1.0 tag, with no public binary publication. P11 development complete.
