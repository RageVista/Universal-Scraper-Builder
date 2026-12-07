# Universal Scraper Builder — Windows 1.1.0

Extract the entire ZIP into a writable folder. Keep UniversalScraperBuilder.exe and _internal together. Double-click the executable or launch from PowerShell. This is an unsigned 64-bit Windows distribution with diagnostic console, not an installer. Do not bypass Windows security warnings for untrusted downloads.

Python is bundled for the GUI; exported standalone scripts require their own Python and dependencies. Selenium requires Chrome and may need network access for a driver. Requests and Visual Inspector are available separately.

## Getting started
Open Workflow Builder, load the bundled Books to Scrape demo, validate and run. Expected 60 directory and five detail records, zero errors, subject to website changes. Save workflows explicitly. Review selectors and results before exporting. Use authorized sites only; do not bypass access controls.

## Website Following Process

Open the tab, load an authorized website, inspect and name fields, configure repeating records and pagination, then add linked page stages as needed. Save Process stores the editable JSON draft. Load Process does not navigate automatically: click Preview Saved Page to inspect. Use Run Selected Mode for extraction and Python for output formatting and export. Right-click process steps to remove them; New / Clear Process never deletes saved files. Test Website Connection checks the selected method without clearing fields. In Fields, optionally skip empty records or mark required fields. In Process, configure a parent group and set fields to Parent scope for inherited headings; require a child-specific field to filter placeholder records. Results displays field-match and filtering statistics. A retrieved page is not proof of access permission or correct extraction.

## Data
Settings About and Data show the actual data directory, normally LocalAppData/Universal Scraper Builder. Replacing the program folder does not intentionally replace saved data. First-run migration copies one existing data folder without merging or overwriting. Close other instances before creating backups. Backups contain saved data, not unsaved edits, and are unencrypted.

For separate testing, run UniversalScraperBuilder.exe --data-dir with an absolute path to a fresh directory. For browser graphics troubleshooting, append --browser-software. This does not disable browser sandbox or HTTPS checks. An earlier intermittent WebEngine freeze could not be reproduced in later testing; root cause remains unknown.

## Verification
Compare Get-FileHash -Algorithm SHA256 against the accompanying .zip.sha256 file before extracting. SHA-256 verifies integrity against a trusted checksum, not publisher authenticity. BUILD-MANIFEST.json records hashes of build files and the source revision at packaging time; it does not independently prove build provenance.

No automatic update, installer, code signing or live external consumer integration is included. Third-party redistribution and license notice review is required before public distribution.
