"""Independent workflow stage definitions. No network or Qt dependency."""
from dataclasses import dataclass, field
from copy import deepcopy
from uuid import uuid4
from .models import SiteConfig

@dataclass
class Stage:
    name: str
    config: SiteConfig
    id: str = field(default_factory=lambda: uuid4().hex)
    source_stage: str = ""
    source_field: str = ""
    enabled: bool = True
    max_inputs: int = 5

def snapshot(config, name):
    return Stage(name=name, config=deepcopy(config))

def url_fields(selectors):
    """Return fields with a configured selector and URL extraction semantics."""
    result = []
    for name, rule in selectors.items():
        if name == "next_page":
            continue
        selector = rule.get("selector", "") if isinstance(rule, dict) else rule
        kind = rule.get("value_type", "auto") if isinstance(rule, dict) else "auto"
        if selector.strip() and (kind == "url" or
                (kind == "auto" and name in {"profile_urls", "gallery_urls", "image_urls"})):
            result.append(name)
    return result

def validate_stages(stages):
    errors = []
    earlier = {}
    if not stages:
        return ["Add at least one stage."]
    for stage in stages:
        label = stage.name.strip() or "(unnamed)"
        if not stage.name.strip():
            errors.append("Stage name is required.")
        if stage.id in earlier:
            errors.append(f"{label}: duplicate stage ID.")
        if stage.enabled and stage.source_stage:
            parent = earlier.get(stage.source_stage)
            if parent is None or not parent.enabled:
                errors.append(f"{label}: source must be an earlier enabled stage.")
            else:
                rule = parent.config.selectors.get(stage.source_field, "")
                selector = rule.get("selector", "") if isinstance(rule, dict) else rule
                if not selector or stage.source_field == "next_page":
                    errors.append(f"{label}: select an extracted URL field from its source.")
                elif stage.source_field not in url_fields(parent.config.selectors):
                    errors.append(f"{label}: source field must use URL value type.")
        elif stage.enabled and earlier:
            errors.append(f"{label}: link this stage to an earlier stage.")
        if not 1 <= stage.max_inputs <= 1000:
            errors.append(f"{label}: input limit must be 1–1000.")
        earlier[stage.id] = stage
    if not any(s.enabled for s in stages):
        errors.append("Enable at least one stage.")
    return errors

def run_workflow(stages, cancel, progress=lambda message: None, fetcher=None):
    """Sequential bounded execution. Keep source record identity on every job."""
    from .fetch import fetch, validate_url
    from .analyzer import page_result
    fetcher = fetcher or fetch
    errors = validate_stages(stages)
    if errors:
        raise ValueError("; ".join(errors))
    outputs = {}
    report = {"status": "completed", "stages": []}
    for stage in stages:
        if cancel.is_set():
            break
        if not stage.enabled:
            continue
        jobs = []
        if not stage.source_stage:
            jobs.append((stage.config.start_url, None))
        else:
            for item in outputs.get(stage.source_stage, []):
                for value in item["data"].get(stage.source_field, []):
                    try:
                        url = validate_url(value)
                    except (ValueError, TypeError, AttributeError):
                        continue
                    jobs.append((url, item["id"]))
        # Deduplicate identical URL within the same parent, not across parents.
        jobs = list(dict.fromkeys(jobs))[:stage.max_inputs]
        out = []
        outputs[stage.id] = out
        entry = {"id": stage.id, "name": stage.name, "inputs": len(jobs),
                 "processed": 0, "pages": [], "records": out, "errors": []}
        report["stages"].append(entry)
        if stage.source_stage and not jobs:
            entry["errors"].append({"url": "", "field": stage.source_field, "message": "No valid input URLs from source stage"})
        progress(f"{stage.name}: {len(jobs)} input URL(s)")
        for index, (start, parent_id) in enumerate(jobs):
            if cancel.is_set():
                break
            url, seen = start, set()
            for page_index in range(stage.config.max_pages):
                if cancel.is_set() or url in seen:
                    break
                seen.add(url)
                progress(f"{stage.name}: input {index+1}/{len(jobs)}, page {page_index+1}: {url}")
                try:
                    page = fetcher(url, stage.config.fetch_mode, cancel=cancel)
                    if cancel.is_set():
                        break
                    result = page_result(page.html, page.url, stage.config.selectors, stage.config.record_container)
                    entry["pages"].append({"url": page.url, "parent_id": parent_id, "errors": result["errors"]})
                    for key, message in result["errors"].items():
                        entry["errors"].append({"url": page.url, "field": key, "message": message})
                        progress(f"{stage.name}: {key}: {message} ({page.url})")
                    records = result.get("records", [{k:v for k,v in result["data"].items() if k != "next_page"}])
                    for data in records:
                        out.append({"id": f"{stage.id}:{len(out)+1}", "parent_id": parent_id,
                                    "url": page.url, "data": data})
                    following = result["data"].get("next_page", [])
                    if not following:
                        break
                    url = validate_url(following[0])
                except InterruptedError:
                    cancel.set()
                    break
                except Exception as exc:
                    entry["errors"].append({"url": url, "message": str(exc)})
                    progress(f"{stage.name}: {type(exc).__name__}: {exc}")
                    break
            if not cancel.is_set():
                entry["processed"] += 1
        progress(f"{stage.name}: {len(out)} records, {len(entry['errors'])} errors")
    if cancel.is_set():
        report["status"] = "stopped"
    elif any(stage["errors"] for stage in report["stages"]):
        report["status"] = "completed with errors"
    return report
