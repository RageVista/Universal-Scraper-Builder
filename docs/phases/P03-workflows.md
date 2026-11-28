# P3 — Multi-stage workflow builder

## Purpose

Connect directory records to detail pages using extracted URL fields. Preserve parent-child relationships, per-stage configurations and structured results.

![Workflow architecture](../images/workflow.svg)

## Implementation

[Workflow runtime](../../universal_scraper_builder/core/workflow.py), [Workflow Builder](../../universal_scraper_builder/gui/workflow_builder.py), [results](../../universal_scraper_builder/gui/workflow_results.py), [workflow export](../../universal_scraper_builder/core/workflow_export.py).

## Reproducible tests (retrospective plan)

Use Books to Scrape. Directory container: `article.product_pod`. Extract `product_name` via `h3 > a` attribute title, `product_url` via href with URL type, `next_page` via `li.next a` href. Detail stage source: Directory → product_url. Extract name via h1/text and description via `#product_description + p`.

| ID | Procedure | Expected |
|---|---|---|
| P3-A | Create directory stage | 20 listing records |
| P3-B | Link detail stage, max inputs 5 | 5 detail records, linked to parents |
| P3-C | Validate invalid source or dependency | Validation prevents invalid execution |
| P3-D | Save/load and compare stages | Rules and links retained |
| P3-E | Export JSON / standalone code | Structured results and runnable script |

```powershell
python -m unittest tests.test_workflow tests.test_workflow_execution tests.test_parallel_workflow tests.test_workflow_export -v
```

These steps are a reconstructed test plan; original P3-only results not retained. P5/P6 later confirmed end-to-end workflows.
