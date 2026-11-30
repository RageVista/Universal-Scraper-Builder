"""Offline compatibility assessment for generic integration drafts.

Not a runtime destination policy, consumer registration or semantic verification.
"""
from .integration_manifest import validate_manifest
from .integration_mapping import project_records
import soupsieve

def assess_compatibility(manifest, report=None, *, provenance_matches=False):
    checks = []
    def add(name, status, detail):
        checks.append({"name": name, "status": status, "detail": detail})
    def finish():
        counts = {status: sum(c["status"] == status for c in checks)
                  for status in ("passed", "warning", "error", "not_checked")}
        return {"checks": checks, "counts": counts,
                "draft_ready": not counts["error"] and not counts["not_checked"]}
    try:
        data = validate_manifest(manifest)
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        add("Manifest configuration", "error", str(exc))
        return finish()
    add("Manifest configuration", "passed",
        "Version, target, domain syntax, workflow, supported rules and estimated request budget validated.")
    stages = data["workflow"]["stages"]
    invalid = []
    for stage in stages:
        cfg = stage["config"]
        selectors = [("record container", cfg["record_container"])] if cfg["record_container"] else []
        for field, rule in cfg["selectors"].items():
            selectors.append((field, rule if isinstance(rule, str) else rule["selector"]))
            if isinstance(rule, dict):
                selectors.extend((field + " fallback", s) for s in rule.get("fallbacks", []))
        for field, selector in selectors:
            try:
                soupsieve.compile(selector)
            except (soupsieve.SelectorSyntaxError, ValueError, NotImplementedError, RecursionError):
                invalid.append(stage["name"] + " / " + field)
    add("CSS selector syntax", "error" if invalid else "passed",
        "Invalid selectors: " + "; ".join(invalid) if invalid else "All configured CSS selectors compile.")
    root = stages[0]["id"]
    missing = sorted({"title", "reference_urls"} - set(data["mapping"].get(root, {})))
    add("Root field mapping", "error" if missing else "passed",
        "Map required root destinations: " + ", ".join(missing) if missing else
        "Root title and reference URLs are explicitly mapped.")
    unmapped = [s["name"] for s in stages if s["id"] not in data["mapping"]]
    add("Stage mapping coverage", "warning" if unmapped else "passed",
        "Unmapped stages: " + ", ".join(unmapped) if unmapped else "Every enabled stage has a mapping.")
    if report is None or not provenance_matches:
        add("Result provenance", "not_checked", "Run the current workflow; matching result evidence is required.")
        return finish()
    add("Result provenance", "passed", "Caller confirmed the report matches the executed stage snapshot.")
    if not data["mapping"]:
        add("Mapped results", "not_checked", "Configure mappings before checking results.")
        return finish()
    try:
        rows = project_records(data, report)
    except (ValueError, TypeError) as exc:
        add("Mapped results and relationships", "error", str(exc))
        return finish()
    add("Mapped results and relationships", "passed", f"{len(rows)} records projected; IDs and parents validated.")
    root_rows = [r for r in rows if r["stage_id"] == root]
    incomplete = sum(not r["values"].get("title") or not r["values"].get("reference_urls") for r in root_rows)
    add("Required root values", "error" if not root_rows or incomplete else "passed",
        f"{len(root_rows)-incomplete}/{len(root_rows)} root records have a title and reference URL."
        if root_rows else "No root records were extracted.")
    counts_by_stage = {s["id"]: 0 for s in stages}
    for row in rows:
        counts_by_stage[row["stage_id"]] += 1
    empty = [s["name"] for s in stages if not counts_by_stage[s["id"]]]
    add("Stage result coverage", "error" if empty else "passed",
        "Stages without records: " + ", ".join(empty) if empty else "All enabled stages produced records.")
    invalid_urls = sum(any("invalid URL omitted" in w for w in row["warnings"]) for row in rows)
    add("Mapped URL syntax", "error" if invalid_urls else "passed",
        f"{invalid_urls} records contain invalid mapped URLs." if invalid_urls else
        "No syntactically invalid mapped URLs reported; reachability and destination policy not tested.")
    warnings = sum(bool(row["warnings"]) for row in rows)
    add("Mapped value coverage", "warning" if warnings else "passed",
        f"{warnings}/{len(rows)} records contain missing, ambiguous or invalid mapped values.")
    return finish()

def format_assessment(result):
    counts = result["counts"]
    heading = "Draft ready for review" if result["draft_ready"] else "Draft not ready"
    lines = [heading, " | ".join(f"{k.replace('_', ' ')}: {v}" for k,v in counts.items()), ""]
    for check in result["checks"]:
        lines.append(f"[{check['status'].upper()}] {check['name']}")
        lines.append(check["detail"])
        lines.append("")
    lines.append("Offline evidence only. No consumer compatibility, live URL verification, runtime destination enforcement or package safety test has been performed.")
    return "\n".join(lines)
