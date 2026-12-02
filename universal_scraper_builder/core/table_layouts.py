"""Validated fixed-schema table preferences; no Qt dependency."""
TABLES = {
    "rules":"Selector Builder — fields",
    "suggestions":"Selector Builder — suggestions",
    "stages":"Workflow Builder — stages",
    "workers":"Workflow Builder — workers",
    "analysis":"Website Analysis — candidates",
    "diagnostics":"Diagnostics — requests",
    "mapping":"Integration / Export — mappings",
}
DENSITIES={"Compact":22,"Normal":30,"Comfortable":42}

def validate_layouts(layouts):
    if not isinstance(layouts,dict) or set(layouts)-set(TABLES):
        raise ValueError("Unknown table layout")
    result={}
    for key,entry in layouts.items():
        if not isinstance(entry,dict) or set(entry)!={"headers","widths","order","hidden","density","alternating"}:
            raise ValueError("Invalid table layout fields")
        h,w,o,hidden=(entry[k] for k in ("headers","widths","order","hidden"))
        if not isinstance(h,list) or not 1<=len(h)<=32 or any(not isinstance(s,str) or not s or len(s)>128 for s in h) or len(set(h))!=len(h):
            raise ValueError("Invalid table headers")
        n=len(h)
        if not isinstance(w,list) or len(w)!=n or any(type(v)is not int or not 20<=v<=2000 for v in w):
            raise ValueError("Invalid column widths")
        if not isinstance(o,list) or any(type(v)is not int for v in o) or sorted(o)!=list(range(n)):
            raise ValueError("Invalid column order")
        if not isinstance(hidden,list) or any(type(v)is not int or not 0<=v<n for v in hidden) or len(set(hidden))!=len(hidden) or len(hidden)>=n:
            raise ValueError("Invalid hidden columns")
        if entry["density"] not in DENSITIES or type(entry["alternating"]) is not bool:
            raise ValueError("Invalid table appearance")
        result[key]={k:list(v) if isinstance(v,list) else v for k,v in entry.items()}
    return result

def matching_layout(layouts,key,headers):
    entry=layouts.get(key)
    return entry if entry and entry["headers"]==list(headers) else None
