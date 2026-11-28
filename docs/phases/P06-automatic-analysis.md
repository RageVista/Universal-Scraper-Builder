# P6 — Automatic website analysis

## Goal

Start from an unfamiliar authorized URL, discover likely extraction structure, review suggestions, build a workflow and verify a standalone export without manually writing site-specific rules for the demonstrated sandbox.

![Automatic analysis](../images/automatic-analysis.svg)

## Feature breakdown

| Increment | Function | Key implementation |
|---|---|---|
| P6.1 | Page type, headings, counts, warnings | core/website_analysis.py |
| P6.2 | Repeated record candidates | core/website_analysis.py |
| P6.3 | Fields, selectors, attributes and sample coverage | core/field_discovery.py |
| P6.4 | URL, click and Load More pagination candidates | core/field_discovery.py |
| P6.5 | Search inputs, submit controls, suggested actions | core/media_discovery.py |
| P6.6 | Image attributes and gallery URL candidates | core/media_discovery.py |
| P6.7 | Same-origin related URL groups and sample analysis | core/related_pages.py |
| P6.8 | Reviewable two-stage workflow proposal | core/related_pages.py |
| P6.9 | Live field coverage and review flags | core/workflow_verification.py |
| P6.10 | Standalone execution and comparison | core/workflow_verification.py |

All paths above are under universal_scraper_builder/.

## P6.1–P6.2 — Page and container analysis

Enter https://books.toscrape.com/ with Requests. Open Automatic Website Analysis → Analyse Website. Expect repeated listing candidate, top container article.product_pod, 20 matches. Select it and apply; verify Selector Builder has the container. Repeat using Analyse Loaded HTML and Selenium. Analyse the individual book URL below for comparison.

Observed: catalogue 20 records, top structural score 100; individual detail page classified single/uncertain; loaded HTML and Selenium catalogue analysis succeeded. Scores are heuristic, not probabilities.

## P6.3–P6.4 — Fields and pagination

| ID | Procedure | Expected / observed |
|---|---|---|
| A | Select article.product_pod → Detect Fields in Selected Container | Six record fields and next_page |
| B | Apply Selected Fields → Analyse URL → Test Loaded Page | 20 records, 0 errors, six fields 20/20 |
| C | Set Pages=3 → Test Multi-page Live | 60 records, 0 errors, six fields 60/60 |
| D | Analyse individual book → Detect Single-page Fields / Pagination | Six fields, no pagination; initial rating selector defect fixed later |
| E | Analyse local navigation_growth.html?mode=load → Detect Single-page Fields / Pagination | load_more, #load-more, score 85 |

Individual URL: https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html

| Field | Listing selector | Detail selector |
|---|---|---|
| Name | h3 > a / title | h1 / text |
| product_url | h3 > a / href | — |
| image_url | .thumbnail / src | img / src |
| price | .price_color / text | .price_color / text |
| rating | .star-rating / class | .star-rating / class |
| stock | .availability / text | .availability / text |
| description | — | #product_description + p / text |
| next_page | li.next > a / href | — |

Initial stock selector .instock was later replaced by the more stable .availability. The initial .Three rating selector was too specific; the fix excluded common variable classes.

## P6.5–P6.6 — Search and media

Start the fixture server. Open Automatic Website Analysis and click Detect Search Forms / Images / Galleries after each analysis.

| ID | Procedure | Expected |
|---|---|---|
| A | Individual book detection retest | .star-rating, not .Three |
| B | http://127.0.0.1:8765/navigation_search.html | Search #search and submit #submit |
| C | Enter #results marker, copy actions, open Browser Action Builder, enter Python Programming, Run Actions | Seven steps complete; capture one page |
| D | http://127.0.0.1:8765/media_discovery.html | Two occurrences per category: image, larger candidate, direct link, gallery |
| E | Books catalogue media detection | 20 image references; book detail links are not direct image files |

![Generated search actions](../images/search-actions.svg)

Observed C: all seven steps completed, one HTML page captured, Finished. D and E reported working by tester. A later confirmed in workflow proposal. Actual result text for C was not separately inspected; D/E detailed counts were not independently retained.

## P6.7–P6.8 — Related pages and workflow

![Workflow architecture](../images/workflow.svg)

1. Analyse Books catalogue with Requests, select article.product_pod.
2. Click Discover Related Pages / Suggest Workflow. Expect one group, 20 unique URLs, source product_url and /catalogue/{item}/index.html.
3. Select group → Analyse Selected Sample / Suggest Workflow. Expect Directory (7 rules) and Details (6 rules), linked by product_url.
4. Apply Suggested Workflow; confirm replacing in-memory stages, Validate Workflow, Run Full Workflow.
5. Default: 20 listing + 5 detail records, 0 errors.
6. Configure Directory pages=3; Details max inputs=20, workers=5. Run again: 60 + 20 records, 0 errors.

Observed: all above passed; default run 7.5s; expanded run 25.2s. URL pattern width was improved later. A regex escaping defect initially split four URLs into four groups; fixed in 772902b.

## P6.9–P6.10 — Verification and export

![Verification comparison](../images/verification.svg)

1. Load the suggested Requests workflow (not the older Selenium/custom Python Books Workflow).
2. Set Directory pages=3, Details max inputs=20 and workers=5.
3. Click Verify Fields / Test Standalone Scraper, confirm.
4. Expect 40 directory records across two pages and 3 detail records across three pages; 100% coverage, parity Match, exit 0.
5. Close and ensure original settings are retained.
6. Python Code Preview / Export → Export Standalone .py → books_scraper_p6.py.

```powershell
python books_scraper_p6.py --output books_p6_results.json
```

Observed: bounded verification 43 records, 258 populated record-field values, 100% coverage, exact output parity, exit 0, 14.5s. Independent full export: 80 records, 0 errors, completed, about 24s.

## Limitations and remaining improvements

- Current field discovery is heuristic and coverage does not prove semantic correctness.
- Proposals are two stages based on one sample; URL grouping is advisory, not a runtime filter.
- Dynamic browser pagination, gallery chains and alternate selector recommendations require further work.
- Media references are candidates; srcset, CSS background image discovery and image verification/download are not implemented.
- Verification supports Requests-only workflows, no custom Python or browser sessions; at most five stages, two root pages, three child inputs, one worker, minimum one-second delay. Standalone timeout 180s.
- Live content changes can create parity mismatches. A separate execution with the same runtime does not prove independent algorithm correctness.

See [release evidence](../releases/P06-validation.md) for historical counts and fixes.
