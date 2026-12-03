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
