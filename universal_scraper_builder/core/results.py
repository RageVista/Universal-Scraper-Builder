"""Pure result formatting and exports; never infer record relationships."""
import csv
import json
from pathlib import Path

def flatten_results(results):
    grouped = any("records" in page for page in results)
    rows = [(page["url"], record) for page in results for record in page.get("records", [])]
    if not grouped:
        rows = [(page["url"], {"field": key, "value": value})
                for page in results for key, values in page["data"].items() for value in values]
    fields = list(dict.fromkeys(key for _, record in rows for key in record))
    return grouped, fields, rows

def display_value(value):
    return " | ".join(str(v) for v in value) if isinstance(value, list) else str(value)

def export_results(results, path, kind):
    path = Path(path)
    if kind == "json":
        path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    elif kind == "csv":
        _, fields, rows = flatten_results(results)
        def safe(value):
            # Prevent spreadsheet formula injection from untrusted scraped text.
            value = display_value(value)
            return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")) else value
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["Page URL"] + [safe(key) for key in fields])
            for url, record in rows:
                writer.writerow([safe(url)] + [safe(record.get(key, "")) for key in fields])
    else:
        raise ValueError("Unknown export format")
    return path
