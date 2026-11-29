"""Privacy-minimised diagnostic reports, independent of Qt."""
import json
from html import escape
from datetime import datetime, timezone
from pathlib import Path
import platform
from .performance import performance_summary

SECTIONS = ("fetch_history", "timeline", "performance", "errors", "environment")
FETCH_KEYS = ("sequence","timestamp","method","status_code","outcome","duration_ms","html_chars","body_bytes","error_type")
TIMELINE_KEYS = ("sequence","timestamp","run_id","stage_id","kind","status","slot","input","page","done","total","workers","elapsed_ms","error_type")

def _pick(row, keys):
    return {k: row[k] for k in keys if k in row}

def build_diagnostic_report(fetches, timeline, sections=SECTIONS):
    """Omit URLs, headers, stage names and arbitrary error messages entirely."""
    sections = set(sections)
    if sections - set(SECTIONS):
        raise ValueError("Unknown diagnostic report section")
    fetches = [_pick(row, FETCH_KEYS) for row in fetches]
    timeline = [_pick(row, TIMELINE_KEYS) for row in timeline]
    result = {"schema_version": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
              "scope": "Retained independent histories; URLs, headers and stage names omitted.",
              "fetch_count": len(fetches), "timeline_count": len(timeline)}
    if "fetch_history" in sections:
        result["fetch_history"] = fetches
    if "timeline" in sections:
        result["timeline"] = timeline
    if "performance" in sections:
        result["performance"] = performance_summary(fetches, timeline)
    if "errors" in sections:
        result["errors"] = {"fetch": [r for r in fetches if r.get("outcome")=="error"],
                            "workflow": [r for r in timeline if r.get("status","").lower() in ("error","retry failed","completed with errors")]}
    if "environment" in sections:
        result["environment"] = {"python": platform.python_version(), "system": platform.system()}
    return result

def diagnostic_report_html(report):
    parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Diagnostic report</title>',
             '<style>body{font:15px system-ui;margin:2rem;max-width:1100px;color:#222}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f3f5;padding:1rem}h2{margin-top:2rem}</style><h1>Universal Scraper Builder — Diagnostic report</h1>']
    for key,value in report.items():
        parts.append("<h2>"+escape(key.replace("_"," ").title())+"</h2><pre>"+escape(json.dumps(value,ensure_ascii=False,indent=2))+"</pre>")
    return "".join(parts)+"</html>"

def write_diagnostic_report(path, report, format):
    if format not in ("json","html"):
        raise ValueError("Unsupported report format")
    content = diagnostic_report_html(report) if format=="html" else json.dumps(report,indent=2,ensure_ascii=False)
    Path(path).write_text(content,encoding="utf-8")
