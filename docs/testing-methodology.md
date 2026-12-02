# Testing methodology

## Environment

Use a clean or existing Python 3.12+ environment with repository requirements installed. Run commands from the repository root. Chrome is needed only for browser tests. Record OS, Python version, browser version where applicable and the tested Git SHA.

```powershell
git rev-parse HEAD
python --version
python -m unittest discover -s tests -v
python -m compileall universal_scraper_builder
```

## Test layers

| Layer | Method | Evidence |
|---|---|---|
| Unit/regression | unittest discovery | Terminal counts, failures and tracebacks |
| Local browser | HTML fixtures via loopback HTTP | Action logs and captured HTML |
| Live integration | Books to Scrape sandbox | UI summaries, stage counts, field completeness |
| Export parity | Internal engine vs standalone script | Matching records, relationships, URLs, errors and status |
| Independent export | Execute exported .py in terminal | Exit status, JSON output, record counts |

![Testing layers](images/testing-layers.svg)

## Local fixture server

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory tests/fixtures
```

Keep this terminal open. A 404 usually means the server was launched from the wrong working directory. Confirm the fixture exists with `Test-Path tests/fixtures/navigation_growth.html`. Stop the server with Ctrl+C after testing.

## Live test baseline

Use https://books.toscrape.com/ and its individual book pages. Start with one listing page (20 records), expand to three (60 records), then use 20 child inputs (80 total records). The bounded verifier uses at most two listing pages and three child inputs (43 total records). These are expected counts for the known sandbox; live content may change.

The P9 bundled demonstration uses three listing pages and five child inputs (65 total records); see [fresh-install demo](books-demo.md). The 80-record scenario above is a separate configurable test.

## Evidence and release gates

Record test ID, date, commit, steps, expected outcome, observed outcome and status (Passed / Failed / Pending / Not applicable). Preserve failure messages and regression fixes. A successful process exit alone does not prove extracted values are correct. Coverage means populated fields, not semantic accuracy. Image URL discovery is not image download or resolution verification.

Suggested release gate: all regression tests pass; agreed functional tests pass; limitations recorded; independent export succeeds; branch history checked before non-force promotion. Do not claim compile checks, JSON inspection, or screenshots unless actually performed.

## Test inventory

The repository's `tests/` directory is the executable source of truth. Run individual suites with `python -m unittest tests.test_<module> -v`. Tests should use synthetic or authorized sandbox data, avoid external network dependencies for unit tests, and add a regression case for each reproducible defect.

## Validation record template

- Phase / test ID / tested commit:
- Environment / date:
- Preconditions / fixture:
- Steps and expected result:
- Actual result / evidence:
- Status:
- Defect, fix commit, retest:
- Limitations:
