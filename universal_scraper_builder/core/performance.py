"""Statistics over retained diagnostic snapshots; no Qt or network dependency."""
from collections import Counter
from statistics import mean
from datetime import datetime

def _fetch_summary(rows):
    durations = [r["duration_ms"] for r in rows if r.get("duration_ms") is not None]
    counts = Counter(r.get("outcome") for r in rows)
    total = len(rows)
    return {"total": total, "success": counts["success"], "error": counts["error"],
            "cancelled": counts["cancelled"], "success_rate": 100*counts["success"]/total if total else None,
            "average_ms": mean(durations) if durations else None,
            "min_ms": min(durations) if durations else None,
            "max_ms": max(durations) if durations else None}

def performance_summary(fetch_rows, timeline_rows):
    """Keep fetch-attempt and workflow populations separate; histories can be cleared independently."""
    fetch_rows = list(fetch_rows)
    timeline_rows = list(timeline_rows)
    result = _fetch_summary(fetch_rows)
    methods = sorted({r.get("method", "unknown") for r in fetch_rows})
    result["methods"] = {m: _fetch_summary([r for r in fetch_rows if r.get("method", "unknown")==m]) for m in methods}
    result["slowest"] = sorted((r for r in fetch_rows if r.get("duration_ms") is not None),
                               key=lambda r: r["duration_ms"], reverse=True)[:20]
    # Estimate observed wall-clock span from first start to last completion.
    # Fetch timestamps are rounded to seconds; do not present a precise network rate.
    spans = []
    for r in fetch_rows:
        try:
            start = datetime.fromisoformat(r["timestamp"]).timestamp()
            spans.append((start, start + r["duration_ms"]/1000))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    span = max((b for a,b in spans), default=0)-min((a for a,b in spans), default=0)
    result["observed_fetches_per_s"] = len(spans)/span if span >= 1 and len(spans)>1 else None
    status = Counter(r.get("status") for r in timeline_rows if r.get("kind")=="worker")
    result["retry_attempts"] = status["Retry fetching"]
    result["recovered"] = status["Recovered"]
    result["retry_failed"] = status["Retry failed"]
    terminal = result["recovered"]+result["retry_failed"]
    result["recovery_rate"] = 100*result["recovered"]/terminal if terminal else None
    starts = {}
    stages = []
    for r in timeline_rows:
        key = (r.get("run_id"), r.get("stage_id"))
        if r.get("kind")=="stage" and key[1]:
            starts[key] = r
        elif r.get("kind")=="stage_end" and key in starts:
            start = starts.pop(key)
            elapsed = r["elapsed_ms"]-start["elapsed_ms"]
            if elapsed >= 0:
                stages.append({"run_id":key[0], "name":r.get("name",""),
                               "duration_ms":elapsed,"status":r.get("status",""),
                               "done":r.get("done",0),"total":r.get("total",0)})
    result["stages"] = stages
    return result

from time import perf_counter

def parent_index(report):
    result={}
    for stage in report.get("stages",[]):
        for record in stage.get("records",[]):
            if record.get("id"):
                result.setdefault(record["id"],record)
    return result

def elapsed_ms(start):
    return max(0.0,(perf_counter()-start)*1000)

def display_rows(rows,limit=5000):
    return rows[:limit]

def preview_refresh_due(page_count,last_rendered,elapsed,interval=0.25):
    """A final flush is always performed by the GUI on worker completion."""
    return page_count>last_rendered and (last_rendered==0 or elapsed>=interval)
