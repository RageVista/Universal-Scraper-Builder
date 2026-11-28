"""Bounded, offline HTML comparison and structural selector inspection."""
from collections import Counter
from difflib import SequenceMatcher
from bs4 import BeautifulSoup
from .analyzer import _selector_candidates,_extract_value
from .navigation import check_cancel

MAX_HTML=2_000_000
MAX_LINES=4000
MAX_RECORDS=100

def make_snapshot(page):
    return {"url":page.url,"method":page.method,"html":page.html[:MAX_HTML],
            "length":len(page.html),"truncated":len(page.html)>MAX_HTML}

def compare_snapshots(a,b,cancel=None):
    check_cancel(cancel)
    def tokens(s):
        # Split adjacent tags, retaining text and attributes for a readable diff.
        import re
        lines=re.sub(r">\s*<",">\n<",s["html"]).splitlines()
        return lines[:MAX_LINES],len(lines)>MAX_LINES
    left,lt=tokens(a)
    right,rt=tokens(b)
    matcher=SequenceMatcher(None,left,right,autojunk=True)
    counts=Counter()
    changes=[]
    for op,i,j,k,l in matcher.get_opcodes():
        check_cancel(cancel)
        if op=="equal":
            counts["unchanged"]+=j-i
            continue
        counts["removed"]+=j-i
        counts["added"]+=l-k
        if op=="replace":
            counts["modified_blocks"]+=1
        for line in left[i:j]:
            if len(changes)<2000:
                changes.append("- "+line[:500])
        for line in right[k:l]:
            if len(changes)<2000:
                changes.append("+ "+line[:500])
    def tags(s):
        soup=BeautifulSoup(s["html"],"html.parser")
        return Counter(t.name for t in soup.find_all(True))
    first,second=tags(a),tags(b)
    return {"identical":not(a["truncated"] or b["truncated"]) and a["html"]==b["html"],
            "counts":dict(counts),"changes":changes,"tag_counts":[(tag,first[tag],second[tag]) for tag in sorted(first.keys()|second.keys())],
            "truncated":a["truncated"] or b["truncated"] or lt or rt or counts["removed"]+counts["added"]>len(changes)}

def inspect_selectors(html,url,rules,container="",cancel=None):
    """Inspect primary and fallback candidates without transformations or custom code."""
    soup=BeautifulSoup(html[:MAX_HTML],"html.parser")
    try:
        all_roots=soup.select(container) if container else [soup]
    except Exception as exc:
        return {"container_status":"Invalid container selector","container_error":str(exc),"records":0,"rows":[]}
    roots=all_roots[:MAX_RECORDS]
    rows=[]
    for field,rule in list(rules.items())[:100]:
        check_cancel(cancel)
        attr=rule.get("attribute","auto") if isinstance(rule,dict) else "auto"
        candidates=_selector_candidates(rule)
        scope=[soup] if field=="next_page" else roots
        if not candidates:
            rows.append(dict(field=field,selector="",attribute=attr,matches=0,missing=0,empty=0,populated=0,records=len(scope),status="Not configured",example=""))
            continue
        for selector in candidates[:20]:
            check_cancel(cancel)
            row=dict(field=field,selector=selector,attribute=attr,matches=0,missing=0,empty=0,populated=0,records=len(scope),status="",example="")
            try:
                # Compile even when the container has no matches.
                import soupsieve
                soupsieve.compile(selector)
                for node in scope:
                    check_cancel(cancel)
                    matches=[node] if node is not soup and selector==":scope" else node.select(selector)
                    row["matches"]+=len(matches)
                    hit=False
                    for tag in matches:
                        if attr not in ("auto","text") and not tag.has_attr(attr):
                            row["missing"]+=1
                            continue
                        value=_extract_value(tag,field,url,attr,"text")
                        if not value:
                            row["empty"]+=1
                            continue
                        hit=True
                        if not row["example"]:
                            row["example"]=value[:240]
                    row["populated"]+=int(hit)
                row["status"]=("No record containers" if not scope else "Zero matches" if not row["matches"] else
                    "Missing attribute" if row["missing"]==row["matches"] else "Empty raw value" if not row["populated"] else
                    "Partial coverage" if row["populated"]<len(scope) or row["missing"] or row["empty"] else "Raw values found")
            except InterruptedError:
                raise
            except Exception as exc:
                row["status"]="Invalid selector / inspection error"
                row["example"]=str(exc)[:240]
            rows.append(row)
    return {"container_status":"OK" if roots else "No matching containers","records":len(roots),"total_records":len(all_roots),
            "truncated":len(html)>MAX_HTML or len(all_roots)>MAX_RECORDS or len(rules)>100,"rows":rows}
