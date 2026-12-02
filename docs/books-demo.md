# Fresh-install Books demonstration

Workflow Builder → Workflow Templates → Load Books to Scrape Demo (preconfigured). Confirm replacement only if unsaved work can be discarded. Loading is offline and does not run or save.

| Stage | Input | Pages | Workers | Fields |
|---|---|---:|---:|---|
| Directory | https://books.toscrape.com/ | 3 | 2 | product_name, product_url, price, stock, next_page |
| Details | Directory.product_url (max five inputs) | 1 | 2 | title, description, price |

Requests, one-second request start delay, directory container article.product_pod. Validate Workflow, then Run Full Workflow. Expected 60 directory and five detail records, zero errors; live content may change. Save under a new name such as Books Demo Test. Inspect a Details record and parent in Workflow Results. Reopen and run saved workflow to populate History. Edit Rules in Builder on Directory to test multi-page preview; cancel editing if no changes intended.

Structural templates intentionally omit site rules. Save current structure with disposable name, duplicate, export JSON, import, restart, load imported structure, delete custom copies; confirm built-ins cannot be deleted. Configure selectors before running structural templates.

Settings General shows configuration database location. Same directory contains preferences.json, history.sqlite3, workflow_templates/ and scraper_builder.log. Back up local configuration files with application closed. Do not publish sensitive URLs or logs.

## Architecture

```mermaid
flowchart TD
    A[Structural templates] --> B[Unsaved stage editor]
    C[Books demo] --> B
    B --> D[Validate and explicitly run]
    D --> E[Background workflow worker]
    E --> F[Workflow Results]
    B --> G[Explicit save to sites.sqlite3]
    G --> H[History references]
    E --> H
    H --> I[history.sqlite3]
    J[Settings] --> K[preferences.json]
    L[HTML Inspector] --> M[Background analysis]
    M --> N[GUI rendering]
```

History execution summaries apply only to unchanged saved workflows. No automatic execution from history or templates.
