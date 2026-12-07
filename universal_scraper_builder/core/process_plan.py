"""Translate visual page drafts into the existing bounded workflow runtime."""
from dataclasses import dataclass, field
from soupsieve import compile as compile_selector
from .following_process import NamedField, make_config
from .models import SiteConfig
from .workflow import Stage, validate_stages

MAX_STAGES = 5

@dataclass
class PageDraft:
    name: str
    url: str = ""
    mode: str = "requests"
    fields: list = field(default_factory=list)
    container: str = ""
    next_selector: str = ""
    max_pages: int = 1
    source_field: str = ""
    max_inputs: int = 1000

def build_stages(drafts, execution='full', sample_limit=5):
    if execution not in ('full', 'sample', 'directory'):
        raise ValueError('Invalid execution mode.')
    if not 1 <= sample_limit <= 1000:
        raise ValueError('Sample limit must be 1–1000.')
    if execution == 'directory':
        drafts = drafts[:1]
    stages = []
    if not 1 <= len(drafts) <= MAX_STAGES:
        raise ValueError("Configure between one and five sequential page stages.")
    for index, draft in enumerate(drafts):
        config = make_config(draft.url, draft.mode, draft.fields)
        if not 1 <= draft.max_pages <= 100 or not 1 <= draft.max_inputs <= 1000:
            raise ValueError("Invalid page or detail limit.")
        if draft.container:
            compile_selector(draft.container)
        rules = {}
        for f in config["fields"]:
            if f["name"] == "next_page":
                raise ValueError("Use the dedicated Next Page control for pagination.")
            rules[f["name"]] = {"selector": f["selector"], "attribute": f["attribute"],
                                "value_type": "url" if f["as_url"] else "text",
                                "transformations": f["transformations"]}
        if draft.next_selector:
            compile_selector(draft.next_selector)
            rules["next_page"] = {"selector": draft.next_selector, "attribute": "href", "value_type": "url"}
        elif draft.max_pages > 1:
            raise ValueError("Select a Next Page link before increasing the page limit.")
        if index and not draft.source_field:
            raise ValueError("Choose a URL field from the preceding stage.")
        if index and not any(f.name == draft.source_field and f.as_url and f.attribute == "href" for f in drafts[index-1].fields):
            raise ValueError(f"{draft.name}: select a URL field from the preceding stage.")
        stage = Stage(draft.name, SiteConfig(draft.name, config["url"], draft.mode, rules,
                      draft.max_pages, record_container=draft.container),
                      source_stage=stages[-1].id if index else "",
                      source_field=draft.source_field if index else "",
                      max_inputs=(min(sample_limit, draft.max_inputs) if execution == 'sample' else draft.max_inputs) if index else 1, workers=1, request_delay=1.0)
        stages.append(stage)
    errors = validate_stages(stages)
    if errors:
        raise ValueError("; ".join(errors))
    return stages

def describe_plan(drafts):
    lines = []
    for i, d in enumerate(drafts):
        lines.append(f"Page {i+1}: {d.name}")
        lines.append(f"  Load {'each '+d.source_field if i else d.url or '(choose URL)'} using {d.mode}")
        if i:
            lines.append(f"  Follow discovered links (safety cap {d.max_inputs})")
        if d.container:
            lines.append("  For each record: " + d.container)
        else:
            lines.append("  Extract from whole page")
        for f in d.fields:
            lines.append(f"    {f.name} = {f.attribute} from {f.selector}")
        if d.next_selector:
            lines.append(f"  Follow next page: {d.next_selector} (maximum {d.max_pages} pages)")
    lines.append("Return results with directory/detail parent relationships.")
    return "\n".join(lines)


def coverage_summary(report, stages):
    """Count parent-link jobs, not just child records (a child may yield many)."""
    from .fetch import validate_url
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


def progress_view(event, stages, stage_index=0):
    """Show actual completed inputs; directory pagination has unknown final size."""
    kind = event.get("kind")
    if kind == "stage":
        stage_index = next((i for i, s in enumerate(stages) if s.id == event["stage_id"]), stage_index)
    stage = stages[stage_index]
    prefix = f"Stage {stage_index + 1}/{len(stages)} — {stage.name}"
    total = event.get("total", 0)
    if kind == "stage":
        return stage_index, prefix + f": {total} input URL(s) scheduled", 0, total if stage.config.max_pages == 1 and total else 0
    if kind == "worker" and event.get("page"):
        return stage_index, prefix + f": {event.get('status', 'Working')}, input {event.get('input', 1)}, page {event['page']}", None, None
    if kind == "progress":
        done = event.get("done", 0)
        return stage_index, prefix + f": {done}/{total} inputs processed", done, total
    return stage_index, "", None, None
