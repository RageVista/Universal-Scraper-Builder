"""Data-only report formatting shared by teaching UI and standalone export."""
from .fetch import validate_url

OUTPUT_FORMATS = ("staged", "combined", "nested")

def coverage_summary(report, stages):
    """Count parent-link jobs, not just child records (a child may yield many)."""
    rows = {s["id"]: s for s in report["stages"]}
    summary = []
    for stage in stages:
        if not stage.source_stage:
            continue
        parent = rows.get(stage.source_stage, {})
        jobs = set()
        for record in parent.get("records", []):
            for value in record["data"].get(stage.source_field, []):
                try:
                    jobs.add((validate_url(value), record["id"]))
                except (ValueError, TypeError, AttributeError):
                    continue
        child = rows.get(stage.id, {})
        # Redirected URLs and pagination may differ from input URLs: report
        # processed jobs separately, not as a count of successful records.
        scheduled = child.get("inputs", 0)
        summary.append({"stage": stage.name, "discovered": len(jobs),
                        "scheduled": scheduled, "processed": child.get("processed", 0),
                        "not_scheduled": max(0, len(jobs) - scheduled),
                        "records": len(child.get("records", [])),
                        "errors": len(child.get("errors", []))})
    return summary



def format_process_report(report, stages, output_format="staged"):
    """Keep diagnostic stage reports; add one root record per discovered entity.

    Combined records use stage-qualified field keys for descendants; multiple
    descendants retain lists, including empty lists, rather than discarding data.
    Nested records retain each child and its parent relationship.
    """
    if output_format not in OUTPUT_FORMATS:
        raise ValueError("Unknown output format.")
    result = dict(report)
    result["coverage"] = coverage_summary(report, stages)
    if output_format == "staged":
        return result
    by_parent = {}
    for stage in report["stages"]:
        for record in stage["records"]:
            by_parent.setdefault(record["parent_id"], []).append((stage["name"], record))
    def nested(name, record):
        return {"id":record["id"], "stage":name, "url":record["url"],
                "data":record["data"],
                "children":[nested(n,r) for n,r in by_parent.get(record["id"], [])]}
    def combined(name, record):
        data = dict(record["data"])
        def collect(parent_id, depth):
            for child_name, child in by_parent.get(parent_id, []):
                for key, values in child["data"].items():
                    # Namespace descendant fields by stage depth; preserve
                    # each descendant's values in a separate list.
                    child_fields.setdefault(f"{depth}:{child_name}:{key}", []).append(values)
                collect(child["id"], depth+1)
        child_fields = {}
        collect(record["id"], 2)
        return {"id":record["id"], "url":record["url"], "data":data,
                "linked_fields":child_fields}
    convert = nested if output_format == "nested" else combined
    result["output_format"] = output_format
    result["records"] = [convert(name, record) for name,record in by_parent.get(None, [])]
    return result
