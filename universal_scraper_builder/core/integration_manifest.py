"""Version 1 data-only integration manifest. No fetching or execution."""
from dataclasses import asdict, dataclass
from copy import deepcopy
import json
import math
import re
from urllib.parse import urlsplit

SCHEMA_VERSION = 1
MAX_BYTES = 262144
MAX_STAGES = 10
MAX_FIELDS = 100
MAX_REQUESTS = 250

@dataclass(frozen=True)
class IntegrationManifest:
    name: str
    domain: str
    stages: list
    description: str = ""

    def to_dict(self):
        return validate_manifest({"schema_version": SCHEMA_VERSION,
            "target": "ImageScraper", "name": self.name, "domain": self.domain,
            "description": self.description,
            "capabilities": {"discovery": True, "downloads": False},
            "workflow": {"stages": deepcopy(self.stages)},
            "mapping": {},
            "limits": {"max_requests": MAX_REQUESTS}})

def _keys(obj, expected, label):
    if not isinstance(obj, dict) or set(obj) != set(expected.split()):
        raise ValueError(f"Invalid {label} fields")

def _text(value, label, limit=512, empty=False):
    if not isinstance(value,str) or len(value)>limit or (not empty and not value.strip()):
        raise ValueError(f"Invalid {label}")
    if any(ord(c)<32 for c in value):
        raise ValueError(f"Invalid {label}")
    return value

def _integer(value, low, high, label):
    if type(value) is not int or not low<=value<=high:
        raise ValueError(f"Invalid {label}")

def _domain(value):
    _text(value,"domain",253)
    if value != value.lower() or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",value):
        raise ValueError("Domain must be a lowercase DNS name")
    return value

def _url(value, domain):
    _text(value,"start URL",2048)
    try:
        p=urlsplit(value)
        if (p.scheme not in ("http","https") or p.hostname!=domain
            or p.username is not None or p.password is not None
            or p.port not in (None,80 if p.scheme=="http" else 443)
            or p.query or p.fragment or "\\" in value
            or any(c.isspace() for c in value)):
            raise ValueError("URL must use the exact declared domain without credentials, query or fragment")
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid start URL") from exc

def _rule(rule):
    if isinstance(rule,str):
        _text(rule,"selector",2048)
        return
    if not isinstance(rule,dict) or set(rule)-{"selector","attribute","value_type","fallbacks","transformations","conditions","validations"}:
        raise ValueError("Unsupported extraction rule")
    _text(rule.get("selector",""),"selector",2048)
    _text(rule.get("attribute","auto"),"attribute",128)
    if rule.get("value_type","auto") not in ("auto","text","url"):
        raise ValueError("Unsupported value type")
    fallbacks=rule.get("fallbacks",[])
    if not isinstance(fallbacks,list) or len(fallbacks)>10:
        raise ValueError("Invalid fallbacks")
    for fallback in fallbacks:
        _text(fallback,"fallback",2048)
    # Initial format deliberately excludes all executable or complex rule steps.
    for key in ("transformations","conditions","validations"):
        if rule.get(key,[]) != []:
            raise ValueError(f"Unsupported {key} in integration version 1")

def validate_manifest(data):
    """Return a detached validated snapshot. Validation performs no network calls."""
    _keys(data,"schema_version target name domain description capabilities workflow mapping limits","manifest")
    if type(data["schema_version"]) is not int or data["schema_version"]!=SCHEMA_VERSION:
        raise ValueError("Unsupported schema version")
    if data["target"]!="ImageScraper":
        raise ValueError("Unsupported target")
    _text(data["name"],"name",128)
    _text(data["description"],"description",1024,True)
    domain=_domain(data["domain"])
    _keys(data["capabilities"],"discovery downloads","capabilities")
    if data["capabilities"]["discovery"] is not True or data["capabilities"]["downloads"] is not False:
        raise ValueError("Only discovery capability is supported")
    if not isinstance(data["mapping"],dict):
        raise ValueError("Mapping must be an object")
    _keys(data["limits"],"max_requests","limits")
    _integer(data["limits"]["max_requests"],1,MAX_REQUESTS,"request budget")
    _keys(data["workflow"],"stages","workflow")
    stages=data["workflow"]["stages"]
    if not isinstance(stages,list) or not 1<=len(stages)<=MAX_STAGES:
        raise ValueError("Invalid stage count")
    seen={}
    budget=0
    for i,s in enumerate(stages):
        _keys(s,"id name source_stage source_field max_inputs workers request_delay config","stage")
        sid=_text(s["id"],"stage ID",128)
        _text(s["name"],"stage name",128)
        if sid in seen:
            raise ValueError("Duplicate stage ID")
        parent=_text(s["source_stage"],"source stage",128,True)
        field=_text(s["source_field"],"source field",128,True)
        if i==0:
            if parent or field:
                raise ValueError("Root stage cannot have a parent")
        else:
            if parent not in seen or field=="next_page" or field not in seen[parent]:
                raise ValueError("Source must reference an earlier stage URL field")
            rule=seen[parent][field]
            kind=rule.get("value_type","auto") if isinstance(rule,dict) else "auto"
            if kind!="url" and not (kind=="auto" and field in ("profile_urls","gallery_urls","image_urls")):
                raise ValueError("Source field must have URL semantics")
        _integer(s["max_inputs"],1,25,"input limit")
        _integer(s["workers"],1,5,"worker limit")
        delay=s["request_delay"]
        if type(delay) not in (int,float) or not math.isfinite(delay) or not 0.5<=delay<=60:
            raise ValueError("Invalid request delay")
        c=s["config"]
        _keys(c,"start_url fetch_mode max_pages record_container selectors","config")
        _url(c["start_url"],domain)
        if c["fetch_mode"]!="requests":
            raise ValueError("Only Requests mode is supported")
        _integer(c["max_pages"],1,10,"page limit")
        _text(c["record_container"],"record container",2048,True)
        rules=c["selectors"]
        if not isinstance(rules,dict) or not 1<=len(rules)<=MAX_FIELDS:
            raise ValueError("Invalid selectors")
        for key,rule in rules.items():
            _text(key,"field name",128)
            _rule(rule)
        seen[sid]=rules
        # Reserve two attempts per possible page, including a retry.
        budget+=2*(1 if i==0 else s["max_inputs"])*c["max_pages"]
    from .integration_mapping import validate_mapping
    validate_mapping(data["mapping"],stages)
    if budget>data["limits"]["max_requests"]:
        raise ValueError("Workflow exceeds request budget")
    try:
        encoded=json.dumps(data,ensure_ascii=False,allow_nan=False).encode("utf-8")
    except (TypeError,ValueError,UnicodeError) as exc:
        raise ValueError("Manifest must be JSON data") from exc
    if len(encoded)>MAX_BYTES:
        raise ValueError("Manifest too large")
    return deepcopy(data)

def manifest_from_workflow(name, domain, stages, description=""):
    """Convert active stages without changing the source workflow."""
    rows=[]
    for stage in stages:
        if not stage.enabled:
            continue
        if stage.navigation not in ({},{"mode":"url"}):
            raise ValueError("Only plain URL navigation is supported")
        c=stage.config
        rows.append({"id":stage.id,"name":stage.name,"source_stage":stage.source_stage,
            "source_field":stage.source_field,"max_inputs":stage.max_inputs,
            "workers":stage.workers,"request_delay":stage.request_delay,
            "config":{k:deepcopy(getattr(c,k)) for k in
                ("start_url","fetch_mode","max_pages","record_container","selectors")}})
    return IntegrationManifest(name,domain,rows,description).to_dict()

def dumps_manifest(data):
    return json.dumps(validate_manifest(data),ensure_ascii=False,indent=2,allow_nan=False)

def _unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("Duplicate JSON key")
        result[k]=v
    return result

def loads_manifest(text):
    if not isinstance(text,str) or len(text.encode("utf-8"))>MAX_BYTES:
        raise ValueError("Invalid manifest size")
    try:
        data=json.loads(text,object_pairs_hook=_unique)
    except (ValueError,RecursionError) as exc:
        raise ValueError("Invalid manifest JSON") from exc
    return validate_manifest(data)
