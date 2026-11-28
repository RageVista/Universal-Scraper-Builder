# P4 — Advanced extraction and transformations

## Purpose

Improve data quality with ordered transformations, fallback selectors, conditions, validation and optional trusted custom Python.

## Example rules

| Field | Selector / attribute | Transformation or validation |
|---|---|---|
| price | .product_main .price_color / text | Remove £; numeric range |
| description | #product_description + p / text | Fallback where appropriate |
| rating | .product_main p.star-rating / class | Remove star-rating, strip, uppercase |
| stock_quantity | .product_main .availability / text | Regex digits |
| cover_filename | #product_gallery img / src | URL filename; remove .jpg |

## Reproducible tests (retrospective plan)

| ID | Procedure | Expected |
|---|---|---|
| P4-A | Apply text and regex transformations | Clean extracted values |
| P4-B | Use intentionally missing primary selector plus valid fallback | Fallback value extracted |
| P4-C | Configure condition and validation | Invalid values flagged |
| P4-D | Review custom Python before explicit authorization | No silent code execution |
| P4-E | Export and compare internal/external extraction | Matching supported output |

```powershell
python -m unittest tests.test_transformations tests.test_advanced_transformations tests.test_field_rules tests.test_validation_custom tests.test_p4_export_parity -v
```

Custom Python has account permissions; a subprocess is not a security sandbox. Only run trusted code. P4-only historical results not retained in this document.
