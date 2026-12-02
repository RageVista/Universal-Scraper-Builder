"""Portable, data-only structural workflow templates.

Templates deliberately do not retain selectors, site URLs, transformations,
browser actions, credentials, runtime results or code.
"""
import json
import re
import os
import tempfile
from pathlib import Path
from .models import SiteConfig
from .workflow import Stage

LIMIT=65536
FIELD=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
# Structural fields only; arbitrary site-specific field definitions are supported
# as plain names and types, with empty selectors.
def stage_spec(name,fields,source=None,source_field="",pages=1):
    return {"name":name,"fields":[{"name":n,"type":t} for n,t in fields],
            "source":source,"source_field":source_field,"pages":pages}

def template(name,stages):
    return {"version":1,"name":name,"stages":stages}

def builtins():
    listing=[("product_name","text"),("product_url","url")]
    detail=[("title","text"),("description","text"),("price","text")]
    return [
        template("Single Page",[stage_spec("Page",detail)]),
        template("Directory and Details",[stage_spec("Directory",listing),
            stage_spec("Details",detail,0,"product_url")]),
        template("Paginated Catalogue",[stage_spec("Directory",listing+[("next_page","url")],pages=3),
            stage_spec("Details",detail,0,"product_url")]),
        template("Multi-level Catalogue",[stage_spec("Categories",[("category_name","text"),("category_url","url")]),
            stage_spec("Listings",listing,0,"category_url"),
            stage_spec("Details",detail,1,"product_url")]),
        template("Blank Workflow",[stage_spec("Page",[])])
    ]

def clean_name(value):
    if not isinstance(value,str) or not 1<=len(value.strip())<=100 or any(ord(c)<32 for c in value):
        raise ValueError("Name must contain 1–100 printable characters")
    return value.strip()

def validate_template(data):
    if not isinstance(data,dict) or set(data)!={"version","name","stages"} or type(data["version"]) is not int or data["version"]!=1:
        raise ValueError("Unsupported template format")
    name=clean_name(data["name"])
    stages=data["stages"]
    if not isinstance(stages,list) or not 1<=len(stages)<=20:
        raise ValueError("Templates must have 1–20 stages")
    result=[]
    for i,s in enumerate(stages):
        if not isinstance(s,dict) or set(s)!={"name","fields","source","source_field","pages"}:
            raise ValueError("Unsupported stage fields")
        label=clean_name(s["name"])
        fields=s["fields"]
        if not isinstance(fields,list) or len(fields)>64:
            raise ValueError("Too many fields")
        clean=[]
        seen=set()
        for f in fields:
            if not isinstance(f,dict) or set(f)!={"name","type"} or not isinstance(f["name"],str) or not FIELD.fullmatch(f["name"]) or f["type"] not in ("text","url"):
                raise ValueError("Invalid structural field")
            if f["name"] in seen:
                raise ValueError("Duplicate field name")
            seen.add(f["name"])
            clean.append((f["name"],f["type"]))
        source,field,pages=s["source"],s["source_field"],s["pages"]
        if type(pages)is not int or not 1<=pages<=100:
            raise ValueError("Invalid page limit")
        if i==0:
            if source is not None or field!="":
                raise ValueError("First stage must be independent")
        else:
            if type(source)is not int or not 0<=source<i or not isinstance(field,str) or field=="next_page":
                raise ValueError("Source must be an earlier stage")
            if not any(f["name"]==field and f["type"]=="url" for f in result[source]["fields"]):
                raise ValueError("Source field must be a URL field")
        result.append(stage_spec(label,clean,source,field,pages))
    return template(name,result)

def from_stages(name,stages):
    specs=[]
    ids={}
    for i,s in enumerate(stages):
        if s.id in ids or not s.enabled:
            raise ValueError("Use unique enabled stages for a structural template")
        fields=[]
        for key,rule in s.config.selectors.items():
            kind=rule.get("value_type","auto") if isinstance(rule,dict) else "auto"
            # Existing generic legacy URL roles are represented as ordinary URL fields.
            if kind=="auto":
                kind="url" if key=="next_page" or key.endswith("_url") or key.endswith("_urls") else "text"
            fields.append((key,kind))
        if s.source_stage and s.source_stage not in ids:
            raise ValueError("Source must precede dependent stage")
        specs.append(stage_spec(s.name,fields,ids.get(s.source_stage),s.source_field,s.config.max_pages))
        ids[s.id]=i
    return validate_template(template(name,specs))

def instantiate(data,start_url,workers=5,delay=0.5):
    from .fetch import validate_url
    data=validate_template(data)
    start_url=validate_url(start_url)
    stages=[]
    for spec in data["stages"]:
        config=SiteConfig(name=spec["name"],start_url=start_url,
            selectors={f["name"]:{"selector":"","attribute":"auto","value_type":f["type"]} for f in spec["fields"]},
            max_pages=spec["pages"],preset="Custom Website")
        s=Stage(name=spec["name"],config=config,workers=workers,request_delay=delay)
        if spec["source"] is not None:
            s.source_stage=stages[spec["source"]].id
            s.source_field=spec["source_field"]
        stages.append(s)
    return stages

def read_template(path):
    with Path(path).open("rb") as stream:
        raw=stream.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError("Template exceeds 64 KiB")
    return validate_template(json.loads(raw.decode("utf-8")))

def write_template(path,data):
    data=validate_template(data)
    raw=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    if len(raw)>LIMIT:
        raise ValueError("Template exceeds 64 KiB")
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as stream:
            tmp=Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
