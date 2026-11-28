"""Reviewable, bounded related-page discovery and two-stage workflow proposals."""
from collections import defaultdict
from urllib.parse import urlparse, urldefrag
import re
from threading import Event
from .field_discovery import suggest_fields, detect_pagination
from .website_analysis import analyze_website
from .analyzer import page_result
from .fetch import fetch, validate_url
from .navigation import check_cancel
from .models import SiteConfig
from .workflow import snapshot, validate_stages

def origin(url):
    p=urlparse(validate_url(url))
    return (p.scheme,p.hostname,p.port or (443 if p.scheme=="https" else 80))

def url_pattern(url):
    path=urlparse(url).path
    path=re.sub(r"/[^/]+(?=/index\\.html$)","/{item}",path)
    path=re.sub(r"(?<=/)\\d+(?=/|$)","{id}",path)
    return path

def related_pages(page,container,cancel=None):
    """Only propose URLs from detected record fields, never crawl arbitrary links."""
    fields=suggest_fields(page.html,page.url,container,cancel)
    rules={f["field"]:{k:f[k] for k in ("selector","attribute","value_type")} for f in fields}
    result=page_result(page.html,page.url,rules,container)
    groups=defaultdict(list)
    seen=set()
    for record in result.get("records",[result["data"]]):
        check_cancel(cancel)
        for field in ("product_url","detail_url"):
            for value in record.get(field,[]):
                try:
                    target=urldefrag(validate_url(value))[0]
                    parsed=urlparse(target)
                    if parsed.username or parsed.password or origin(target)!=origin(page.url) or target==urldefrag(page.url)[0]:
                        continue
                    if re.search(r"\\.(?:jpg|jpeg|png|gif|webp|pdf|zip|mp4)$",parsed.path,re.I):
                        continue
                except (ValueError,TypeError):
                    continue
                if (field,target) not in seen:
                    seen.add((field,target))
                    groups[(field,url_pattern(target))].append(target)
    return {"rules":rules,"groups":[{"field":field,"pattern":pattern,"urls":urls} for (field,pattern),urls in sorted(groups.items(),key=lambda x:-len(x[1]))][:30],
            "pagination":detect_pagination(page.html,page.url,cancel)}

def sample_workflow(page,container,discovery,group_index,cancel=None,fetcher=None):
    """Fetch one explicitly selected sample; never automatically run a workflow."""
    cancel=cancel or Event()
    check_cancel(cancel)
    group=discovery["groups"][group_index]
    sample=group["urls"][0]
    if origin(sample)!=origin(page.url):
        raise ValueError("Sample must be on the same origin")
    sample_page=(fetcher or fetch)(sample,page.method,cancel=cancel)
    check_cancel(cancel)
    if origin(sample_page.url)!=origin(page.url):
        raise ValueError("Sample redirected to another origin; inspect manually")
    report=analyze_website(sample_page.html,sample_page.url,cancel)
    fields=suggest_fields(sample_page.html,sample_page.url,"",cancel)
    if not fields:
        raise ValueError("No detail fields detected; inspect the sample manually")
    if any("access challenge" in w.lower() for w in report["warnings"]):
        raise ValueError("Possible access challenge; inspect manually")
    rules=dict(discovery["rules"])
    next_url=next((p for p in discovery["pagination"] if p["mode"]=="url"),None)
    if next_url:
        rules["next_page"]={"selector":next_url["selector"],"attribute":"href","value_type":"url"}
    a=snapshot(SiteConfig("Directory",page.url,page.method,rules,max_pages=1,record_container=container,preset="Custom Website"),"Directory")
    b=snapshot(SiteConfig("Details",sample_page.url,page.method,{f["field"]:{k:f[k] for k in ("selector","attribute","value_type")} for f in fields},preset="Custom Website"),"Details")
    b.source_stage,b.source_field=a.id,group["field"]
    a.workers=b.workers=1
    b.max_inputs=5
    a.request_delay=b.request_delay=1.0
    errors=validate_stages([a,b])
    if errors:
        raise ValueError("; ".join(errors))
    warnings=["One sample only; verify selectors on additional pages. Run limits start at one directory page and five detail inputs.",
              "The selected link pattern is advisory; the workflow follows all URLs extracted by the source field."]
    if report["page_type"]=="Repeated listing candidate":
        warnings.append("Sample may itself be a listing; review detail rules.")
    if any(p["mode"]!="url" for p in discovery["pagination"]):
        warnings.append("Browser pagination requires manual configuration.")
    return {"stages":[a,b],"fields":fields,"sample":sample_page.url,"warnings":warnings}
