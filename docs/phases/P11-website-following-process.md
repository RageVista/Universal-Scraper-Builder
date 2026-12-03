# P11 — Website Following Process

Baseline: validated 1.0.0, main/dev 4b2a85969f86a18080d453193b3f3861b164d2d5. New feature branch; stable branches untouched.

P11.1: independent tab with URL, Requests/Selenium selection, lazy embedded Visual Inspector, click-to-capture named fields, text/attribute/absolute URL extraction, field table, remove/clear, worker-based live test, Python preview/export. Draft binds to the actual selected browser page URL; different-page capture requires clearing. Preview uses Qt WebEngine; selected backend is used by Test Fields and exported script. Sessions are not shared. Named values are independent lists, not grouped records. No persistence, multistep navigation, pagination, automatic execution, or generated-code execution inside the UI yet. Ten new tests expected (329 total). Windows GUI validation pending.

Next: editable ordered actions, saved process drafts, follow-link stages and record grouping, then workflow integration and export validation. No changes to existing workflow formats.

Manual: load Books sandbox, enable Inspect Elements, select price, Assign Selector, name price, choose text; select book link, name book_url, href with resolve URLs; test Requests then Selenium, review values, generate/export script and execute separately. Check invalid names/duplicate protection, removal/clear, cancellation and existing tabs.
