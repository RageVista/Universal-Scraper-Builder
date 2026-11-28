"""Bounded live verification of workflow fields and standalone export parity."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
import json
import subprocess
import sys
from .workflow import run_workflow,validate_stages
from .workflow_export import generate_workflow_script
from .transformations import custom_sources

def bounded_stages(stages):
    errors=validate_stages(stages)
    if errors:
        raise ValueError("; ".join(errors))
    result=deepcopy(stages)
    if len(result)>5:
        raise ValueError("Verification supports up to five stages")
    for stage in result:
        if not stage.enabled:
            continue
        if stage.config.fetch_mode!="requests" or stage.navigation.get("mode","url") not in ("url","single") or stage.navigation.get("manual") or stage.navigation.get("persistent"):
            raise ValueError("Verification currently supports requests-only workflows without browser sessions")
        if custom_sources(stage.config.selectors):
            raise ValueError("Custom Python is not executed by automatic verification")
        stage.config.max_pages=min(stage.config.max_pages,2 if not stage.source_stage else 1)
        stage.max_inputs=min(stage.max_inputs,3)
        stage.workers=1
        stage.request_delay=max(1.0,stage.request_delay)
    return result

def confidence_report(stages,report):
    """Coverage score is empirical completeness, not a probability of correctness."""
    entries={e["id"]:e for e in report["stages"]}
    rows=[]
    for stage in stages:
        if not stage.enabled:
            continue
        entry=entries.get(stage.id,{})
        records=entry.get("records",[])
        pages=entry.get("pages",[])
        errors=entry.get("errors",[])
        fields=[]
        for field in stage.config.selectors:
            if field=="next_page":
                continue
            hits=sum(any(str(v).strip() for v in record["data"].get(field,[]) if v is not None) for record in records)
            total=len(records)
            score=round(100*hits/total) if total else 0
            populated_pages=len({record["url"] for record in records if any(str(v).strip() for v in record["data"].get(field,[]) if v is not None)})
            fields.append({"field":field,"hits":hits,"total":total,"score":score,"pages":populated_pages,
                "review": "Missing values: inspect selector or add fallback" if hits<total or not total else "Single-page evidence" if populated_pages<2 else "Populated across sampled pages"})
        score=round(sum(f["score"] for f in fields)/len(fields)) if fields else 0
        rows.append({"stage":stage.name,"fields":fields,"score":score,"records":len(records),"pages":len(pages),"errors":len(errors)})
    all_fields=[f for row in rows for f in row["fields"]]
    return {"stages":rows,"score":round(sum(f["score"] for f in all_fields)/len(all_fields)) if all_fields else 0}

def compare_reports(a,b):
    """Compare ordered record payloads, ancestry, page URLs, status and errors."""
    def normalized(report):
        return {"status":report["status"],"stages":[{k:e[k] for k in ("id","name","inputs","processed","pages","records","errors")} for e in report["stages"]]}
    return normalized(a)==normalized(b)

def verify_workflow(stages,cancel=None,progress=lambda s:None,timeout=180):
    cancel=cancel or Event()
    stages=bounded_stages(stages)
    script=generate_workflow_script(stages)
    progress("Running bounded internal workflow...")
    internal=run_workflow(stages,cancel,progress)
    if cancel.is_set():
        raise InterruptedError("Verification stopped")
    confidence=confidence_report(stages,internal)
    progress("Running standalone Python export in a temporary directory...")
    with TemporaryDirectory(prefix="usb_verify_") as folder:
        folder=Path(folder)
        source=folder/"scraper.py"
        output=folder/"results.json"
        log=folder/"run.log"
        source.write_text(script,encoding="utf-8")
        with log.open("wb") as stream:
            process=subprocess.Popen([sys.executable,str(source),"--output",str(output)],cwd=folder,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
            try:
                deadline=monotonic()+timeout
                while process.poll() is None:
                    if cancel.wait(.1):
                        raise InterruptedError("Verification stopped")
                    if monotonic()>deadline:
                        raise TimeoutError("Standalone verification exceeded time limit")
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait()
        if not output.exists():
            raise RuntimeError("Standalone produced no output: "+log.read_text(encoding="utf-8",errors="replace")[-2000:])
        standalone=json.loads(output.read_text(encoding="utf-8"))
        parity=compare_reports(internal,standalone)
        passed=parity and process.returncode==0 and internal["status"]=="completed" and all(row["records"] and not row["errors"] for row in confidence["stages"]) and confidence["score"]==100
        return {"confidence":confidence,"parity":parity,"passed":passed,"exit_code":process.returncode,"internal_status":internal["status"],"standalone_status":standalone["status"]}
