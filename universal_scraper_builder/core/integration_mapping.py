"""Read-only projection of generic catalogue records."""
from copy import deepcopy
from urllib.parse import urlsplit

DESTINATIONS = {"title": "scalar", "description": "scalar", "reference_urls": "list"}
MAX_PREVIEW_RECORDS = 5000

def validate_mapping(mapping, stages):
    if not isinstance(mapping, dict):
        raise ValueError("Mapping must be an object")
    available = {s["id"]: s["config"]["selectors"] for s in stages}
    for sid, fields in mapping.items():
        if sid not in available or not isinstance(fields, dict) or not fields:
            raise ValueError("Unknown stage or empty stage mapping")
        for target, source in fields.items():
            if target not in DESTINATIONS or not isinstance(source, str):
                raise ValueError("Unknown destination or invalid source")
            if source == "$page_url":
                if target != "reference_urls":
                    raise ValueError("Page URL may only map to reference URLs")
                continue
            if source not in available[sid] or source == "next_page":
                raise ValueError("Unknown source field")
            rule = available[sid][source]
            kind = rule.get("value_type", "auto") if isinstance(rule, dict) else "auto"
            is_url = kind == "url" or (kind == "auto" and source in ("profile_urls", "gallery_urls", "image_urls"))
            if target == "reference_urls" and not is_url:
                raise ValueError("Reference URLs require URL extraction semantics")
            if target != "reference_urls" and is_url:
                raise ValueError("Text destination requires a text field")
    return deepcopy(mapping)

def _values(raw):
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list) or any(not isinstance(v, str) for v in raw):
        raise ValueError("Expected text values")
    return list(dict.fromkeys(v.strip() for v in raw if v.strip()))

def _reference(value):
    try:
        p = urlsplit(value)
        return (p.scheme in ("http", "https") and bool(p.hostname)
                and p.username is None and p.password is None
                and not any(c.isspace() or ord(c) < 32 for c in value)
                and "\\" not in value and p.port in (None, 80 if p.scheme == "http" else 443))
    except ValueError:
        return False

def project_records(manifest, report):
    """Preview existing results, not a consumer import or network operation."""
    from .integration_manifest import validate_manifest
    manifest = validate_manifest(manifest)
    if not manifest["mapping"]:
        raise ValueError("Configure at least one field mapping")
    if not isinstance(report, dict) or report.get("status") != "completed":
        raise ValueError("A completed workflow report without errors is required")
    stages = manifest["workflow"]["stages"]
    entries = report.get("stages", [])
    if (not isinstance(entries, list) or any(not isinstance(e, dict) for e in entries)
            or [e.get("id") for e in entries] != [s["id"] for s in stages]):
        raise ValueError("Report stage IDs do not match selected workflow")
    output, seen = [], {}
    for stage, entry in zip(stages, entries):
        if entry.get("errors"):
            raise ValueError("Report contains errors")
        rows = entry.get("records", [])
        if not isinstance(rows, list):
            raise ValueError("Invalid record list")
        for row in rows:
            if len(output) >= MAX_PREVIEW_RECORDS:
                raise ValueError("Preview exceeds record limit")
            if not isinstance(row, dict):
                raise ValueError("Invalid record")
            rid, parent = row.get("id"), row.get("parent_id")
            if not isinstance(rid, str) or not rid or rid in seen:
                raise ValueError("Invalid or duplicate record ID")
            expected = stage["source_stage"]
            if (expected and (not isinstance(parent, str) or seen.get(parent) != expected)) or (not expected and parent is not None):
                raise ValueError("Invalid parent record relationship")
            seen[rid] = stage["id"]
            data = row.get("data", {})
            if not isinstance(data, dict):
                raise ValueError("Invalid record data")
            mapped, warnings = {}, []
            for target, source in manifest["mapping"].get(stage["id"], {}).items():
                values = _values(row.get("url") if source == "$page_url" else data.get(source))
                if not values:
                    warnings.append(target + ": missing value")
                if target == "reference_urls":
                    valid = [v for v in values if _reference(v)]
                    if len(valid) != len(values):
                        warnings.append(target + ": invalid URL omitted")
                    mapped[target] = valid
                else:
                    if len(values) > 1:
                        warnings.append(target + ": multiple distinct values; scalar left empty")
                    mapped[target] = values[0] if len(values) == 1 else ""
            output.append({"id": rid, "parent_id": parent, "stage_id": stage["id"],
                           "values": mapped, "warnings": warnings})
    return output
