# P2 — Visual selector builder

## Purpose

Reduce manual CSS authoring through rendered-page inspection, DOM inspection and selector assignment.

## Implementation areas

[Visual inspector](../../universal_scraper_builder/gui/visual_inspector.py), [main window](../../universal_scraper_builder/gui/main_window.py), [analyzer](../../universal_scraper_builder/core/analyzer.py).

## Reproducible tests (retrospective plan)

| ID | Procedure | Expected |
|---|---|---|
| P2-A | Load authorized sandbox HTML | DOM tree is populated |
| P2-B | Open Visual Inspector and select an element | Candidate selector available |
| P2-C | Transfer a selector to an extraction rule | Rule editable in Selector Builder |
| P2-D | Test loaded page | Extracted value agrees with visible element |
| P2-E | Choose a repeated record container | Preview contains separate records |

Validate uniqueness within each record rather than across the entire page. Dynamic DOM and selectors containing changing classes need review. Original P2-specific screenshots and test counts not retained here.
