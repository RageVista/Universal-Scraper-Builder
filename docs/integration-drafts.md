# Integration drafts: user guide

This feature exports and reviews generic catalogue workflow configurations locally. It does not install or run external integrations.

## Create a draft

1. Build an authorized Requests workflow with plain URL navigation and simple CSS selectors.
2. Run it successfully in Workflow Builder.
3. Open Integration / Export and click Load Current Workflow.
4. Map the root title and reference_urls fields; description is optional. Map other stages explicitly if needed.
5. Preview Manifest and Preview Existing Results.
6. Validate Compatibility. Errors or unchecked evidence block export. Review warnings.
7. Export Integration Package to a new ZIP filename. Existing files are protected from overwrite.

## Inspect or review

Inspect Integration Package reads the five expected members without extracting them. Review Package (Simulation) additionally shows a fingerprint and disabled registration preview. The GUI has no consumer inventory connection; conflicts and consumer compatibility are not checked. Producer claims are not independently verified runtime evidence. Checksums detect changes, not authorship.

```mermaid
flowchart TD
 A[Workflow and completed report] --> B[Explicit mapping]
 B --> C{Offline compatibility}
 C -->|Errors or unchecked| D[Correct and rerun]
 C -->|Ready| E[Export data-only ZIP]
 E --> F[Inspect integrity and static rules]
 F --> G[Review simulation]
 G --> H[Registration disabled]
```

## Troubleshooting

| Message or issue | Action |
|---|---|
| Workflow changed or busy | Finish editing or execution; reload snapshot |
| Result provenance not checked | Run the current workflow |
| Root mapping error | Map title and reference_urls |
| Required root values missing | Correct selectors and rerun |
| Package rejected | Verify correct file and supported version |
| Existing destination | Choose a new filename |

Mapping selections are transient. Reloading a workflow clears mapping selections. Review configuration text for secrets before sharing. No extracted records are included.

## Test commands

```powershell
python -m unittest discover -s tests -p "test_integration_pipeline.py" -v
python -m unittest discover -s tests -v
```
