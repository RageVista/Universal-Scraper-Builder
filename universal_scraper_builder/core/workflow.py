"""Independent workflow stage definitions. No network or Qt dependency."""
from dataclasses import dataclass, field
from copy import deepcopy
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from threading import Lock
from time import monotonic
import math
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
    workers: int = 5
    request_delay: float = 0.5
    navigation: dict = field(default_factory=dict)
    skip_empty_records: bool = False
    required_fields: list = field(default_factory=list)
    report_quality: bool = False
    parent_group: str = ''
    inherited_fields: list = field(default_factory=list)

def record_has_value(values):
    return any(str(value).strip() for value in values if value is not None)

def record_quality(records, fields, skip_empty=False, required=()):
    """Measure candidate records before optional filtering, preserving order."""
    counts = {name: 0 for name in fields}
    kept = []
    empty = missing = 0
    for record in records:
        data = record["data"]
        present = {name for name, values in data.items() if record_has_value(values)}
        for name in counts:
            counts[name] += name in present
        if not present:
            empty += 1
        if any(name not in present for name in required):
            missing += 1
        if (skip_empty and not present) or any(name not in present for name in required):
            continue
        kept.append(record)
    return kept, {"candidates": len(records), "retained": len(kept),
                  "empty": empty, "missing_required": missing,
                  "filtered": len(records)-len(kept), "field_matches": counts}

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
    from .workflow_navigation import validate_navigation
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
        if not isinstance(stage.workers, int) or not 1 <= stage.workers <= 10:
            errors.append(f"{label}: workers must be 1–10.")
        if not math.isfinite(stage.request_delay) or not 0 <= stage.request_delay <= 60:
            errors.append(f"{label}: request delay must be 0–60 seconds.")
        if type(stage.skip_empty_records) is not bool or type(stage.report_quality) is not bool or not isinstance(stage.required_fields, list) or any(not isinstance(name, str) or name == 'next_page' or name not in stage.config.selectors for name in stage.required_fields):
            errors.append(f'{label}: invalid record quality settings.')
        try:
            from soupsieve import compile as compile_selector
            if not isinstance(stage.parent_group, str) or not isinstance(stage.inherited_fields, list) or any(not isinstance(n, str) or n == 'next_page' or n not in stage.config.selectors for n in stage.inherited_fields):
                raise ValueError('Invalid inherited fields.')
            if stage.parent_group:
                if not stage.config.record_container:
                    raise ValueError('Parent grouping requires a repeating record container.')
                compile_selector(stage.parent_group)
            elif stage.inherited_fields:
                raise ValueError('Choose a parent group for inherited fields.')
        except (ValueError, TypeError, SyntaxError) as exc:
            errors.append(f'{label}: {exc}')
        try:
            if stage.enabled:
                validate_navigation(stage)
        except (ValueError, TypeError, AttributeError) as exc:
            errors.append(f"{label}: {exc}")
        earlier[stage.id] = stage
    if not any(s.enabled for s in stages):
        errors.append("Enable at least one stage.")
    return errors

def run_workflow(stages, cancel, progress=lambda message: None, fetcher=None, monitor=lambda event: None, resume=None, waiting=lambda b: None):
    """Bounded parallel inputs; sequential pagination and deterministic record order."""
    from .timeline import Timeline
    timeline = Timeline()
    original_monitor = monitor
    stage_context = {}
    def monitor(event):
        if event["kind"] == "stage":
            stage_context.update(name=event["name"], stage_id=event["stage_id"])
        timeline.emit({**stage_context, **event})
        original_monitor(event)
    def stage_finished(event):
        timeline.emit(event)
    timeline.emit({"kind": "run", "status": "Started"})
    try:
        report = _run_workflow(stages, cancel, progress, fetcher, monitor, resume, waiting, stage_finished)
    except Exception as exc:
        timeline.emit({"kind": "run", "status": "Error", "error_type": type(exc).__name__})
        raise
    timeline.emit({"kind": "run", "status": report["status"]})
    return report

def _run_workflow(stages, cancel, progress, fetcher, monitor, resume, waiting, stage_finished):
    from .recovery import fetch_with_recovery
    from .fetch import fetch, validate_url
    from .analyzer import page_result
    from .workflow_navigation import stage_browser_pages
    import json
    fetcher = fetcher or fetch
    errors = validate_stages(stages)
    if errors:
        raise ValueError("; ".join(errors))
    if any(s.enabled and s.navigation.get('manual') for s in stages) and resume is None:
        raise ValueError('Manual authentication requires a Resume control')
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
        nav_mode = stage.navigation.get('mode','url')
        browser = nav_mode not in ('url','single') or (nav_mode == 'single' and stage.config.fetch_mode == 'selenium')
        slots = min(stage.workers, len(jobs))
        if stage.navigation.get('persistent') or stage.navigation.get('manual'):
            slots = min(slots, 1)
        monitor({"kind":"stage", "name":stage.name, "stage_id":stage.id, "status":"Started", "total":len(jobs), "workers":slots})
        gate = Lock()
        next_request = 0.0

        def throttle():
            nonlocal next_request
            with gate:
                now = monotonic()
                scheduled = max(now, next_request)
                next_request = scheduled + stage.request_delay
            return not cancel.wait(max(0.0, scheduled - monotonic()))

        def process(index, job, slot):
            start, parent_id = job
            url, seen = start, set()
            pages, records, errors = [], [], []
            if browser:
                if not throttle():
                    return pages, records, errors, False
                monitor({'kind':'worker','slot':slot,'status':'Navigating','url':start,'input':index+1,'page':1})
                captured = set()
                try:
                    from contextlib import closing
                    with closing(stage_browser_pages(stage,start,cancel,lambda msg: progress(f'{stage.name}: {msg}'),resume,waiting)) as stream:
                        for page in stream:
                            if cancel.is_set():
                                break
                            result = page_result(page.html,page.url,stage.config.selectors,stage.config.record_container, parent_group=stage.parent_group, inherited_fields=stage.inherited_fields)
                            pages.append({'url':page.url,'parent_id':parent_id,'errors':result['errors']})
                            for key,message in result['errors'].items():
                                errors.append({'url':page.url,'field':key,'message':message})
                            for data in result.get('records',[{k:v for k,v in result['data'].items() if k != 'next_page'}]):
                                key = (page.url,json.dumps(data,sort_keys=True,ensure_ascii=False))
                                if nav_mode == 'actions' and key in captured:
                                    continue
                                if nav_mode == 'actions':
                                    captured.add(key)
                                records.append({'parent_id':parent_id,'url':page.url,'data':data})
                            if not throttle():
                                break
                except InterruptedError:
                    cancel.set()
                except Exception as exc:
                    errors.append({'url':start,'message':str(exc)})
                    progress(f'{stage.name}: {type(exc).__name__}: {exc}')
                return pages, records, errors, not cancel.is_set()
            for page_index in range(1 if nav_mode == 'single' else stage.config.max_pages):
                if cancel.is_set() or url in seen or not throttle():
                    break
                seen.add(url)
                monitor({"kind":"worker", "slot":slot, "status":"Fetching", "url":url,
                         "input":index+1, "page":page_index+1})
                progress(f"{stage.name}: input {index+1}/{len(jobs)}, page {page_index+1}: {url}")
                try:
                    def retry_notice(status, error_type):
                        monitor({"kind":"worker", "slot":slot, "status":status, "url":url,
                                 "input":index+1, "page":page_index+1, "error_type":error_type})
                    page = fetch_with_recovery(fetcher, url, stage.config.fetch_mode, cancel, throttle, retry_notice)
                    if cancel.is_set():
                        break
                    result = page_result(page.html, page.url, stage.config.selectors, stage.config.record_container, parent_group=stage.parent_group, inherited_fields=stage.inherited_fields)
                    pages.append({"url":page.url,"parent_id":parent_id,"errors":result["errors"]})
                    for key, message in result["errors"].items():
                        errors.append({"url":page.url,"field":key,"message":message})
                        progress(f"{stage.name}: {key}: {message} ({page.url})")
                    for data in result.get("records", [{k:v for k,v in result["data"].items() if k != "next_page"}]):
                        records.append({"parent_id":parent_id,"url":page.url,"data":data})
                    following = result["data"].get("next_page", [])
                    if not following:
                        break
                    url = validate_url(following[0])
                except InterruptedError:
                    cancel.set()
                    break
                except Exception as exc:
                    errors.append({"url":url,"message":str(exc)})
                    progress(f"{stage.name}: {type(exc).__name__}: {exc}")
                    break
            return pages, records, errors, not cancel.is_set()

        completed = {}
        if slots:
            with ThreadPoolExecutor(max_workers=slots, thread_name_prefix="scrape") as pool:
                pending = {}
                next_index = 0

                def submit(slot):
                    nonlocal next_index
                    if next_index >= len(jobs) or cancel.is_set():
                        return
                    index = next_index
                    next_index += 1
                    pending[pool.submit(process, index, jobs[index], slot)] = (index, slot)

                for slot in range(slots):
                    submit(slot)
                while pending:
                    done, _ = wait(pending, return_when=FIRST_COMPLETED)
                    for future in done:
                        index, slot = pending.pop(future)
                        pages, records, errors, finished = future.result()
                        completed[index] = (pages, records, errors)
                        if finished:
                            entry["processed"] += 1
                        monitor({"kind":"worker","slot":slot,"status":"Stopped" if cancel.is_set() else ("Error" if errors else "Idle"),"url":jobs[index][0],"input":index+1})
                        monitor({"kind":"progress","done":entry["processed"],"total":len(jobs)})
                        submit(slot)
        candidates = []
        for index in sorted(completed):
            pages, records, errors = completed[index]
            entry["pages"].extend(pages)
            entry["errors"].extend(errors)
            candidates.extend(records)
        if stage.report_quality or stage.skip_empty_records or stage.required_fields:
            candidates, quality = record_quality(candidates, [name for name in stage.config.selectors if name != "next_page"], stage.skip_empty_records, stage.required_fields)
            entry["quality"] = quality
        for record in candidates:
            record["id"] = f"{stage.id}:{len(out)+1}"
            out.append(record)
        stage_finished({"kind":"stage_end","name":stage.name,"stage_id":stage.id,
                        "status":"stopped" if cancel.is_set() else ("completed with errors" if entry["errors"] else "completed"),
                        "done":entry["processed"],"total":len(jobs)})
        progress(f"{stage.name}: {len(out)} records, {len(entry['errors'])} errors")
    if cancel.is_set():
        report["status"] = "stopped"
    elif any(stage["errors"] for stage in report["stages"]):
        report["status"] = "completed with errors"
    return report
