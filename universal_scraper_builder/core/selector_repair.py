"""Conservative offline selector repair candidates and missing-record evidence."""
import re
from bs4 import BeautifulSoup
from soupsieve import compile as compile_selector
from .analyzer import _extract_value,_selector_candidates
from .field_discovery import css_candidates,field_evidence
from .html_diagnostics import MAX_HTML,MAX_RECORDS
from .navigation import check_cancel
from .website_analysis import in_chrome

ALIASES={"name":{"name","product_name"},"product_name":{"name","product_name"},
         "book_name":{"name","product_name"},"rating":{"rating"},"book_rating":{"rating"},
         "link":{"detail_url","product_url"},"product_url":{"detail_url","product_url"},
         "detail_url":{"detail_url","product_url"},"image_urls":{"image_url"}}
ATTRS=("text","title","href","src","alt","data-src","data-original","data-full","class")

def _tokens(value):
    return {s for s in re.findall(r"[a-z]+",str(value).lower()) if len(s)>2}

def _specificity(selector):
    """Prefer stable class/id/attribute or structural constraints over bare tags."""
    return int(bool(re.search(r"[.#\[>+~]",selector) or " " in selector))

def _matches(root,selector,grouped):
    return [root] if grouped and selector==":scope" else root.select(selector)

def _evaluate(roots,selector,attr,field,url,kind,grouped,cancel):
    compile_selector(selector)
    values=[]
    reasons=[]
    ambiguous=0
    for root in roots:
        check_cancel(cancel)
        nodes=_matches(root,selector,grouped)
        accepted=[]
        for node in nodes:
            value=_extract_value(node,field,url,attr,kind)
            if value:
                accepted.append(value)
        if accepted:
            values.append(accepted[0][:240])
            reasons.append("")
            ambiguous+=int(len(nodes)>1)
        else:
            values.append("")
            reasons.append("Zero matches" if not nodes else "Missing attribute" if attr not in ("auto","text") and all(not n.has_attr(attr) for n in nodes) else "Empty or invalid raw value")
    return values,reasons,ambiguous

def investigate_fields(html,url,rules,container="",cancel=None):
    check_cancel(cancel)
    soup=BeautifulSoup(html[:MAX_HTML],"html.parser")
    try:
        roots_all=soup.select(container) if container else [soup]
    except Exception as exc:
        return {"status":"Invalid container: "+str(exc),"fields":[],"candidates":[],"truncated":False}
    roots=roots_all[:MAX_RECORDS]
    if not roots:
        return {"status":"No matching record containers","fields":[],"candidates":[],"truncated":False}
    fields=[]
    recommendations=[]
    for field,rule in list(rules.items())[:100]:
        check_cancel(cancel)
        rule=rule if isinstance(rule,dict) else {"selector":rule}
        selectors=_selector_candidates(rule)
        if not selectors:
            continue
        attr=rule.get("attribute","auto")
        kind=rule.get("value_type","auto")
        grouped=bool(container and field!="next_page")
        scope=roots if grouped else [soup]
        accepted=[""]*len(scope)
        reasons=[""]*len(scope)
        primary=selectors[0]
        for selector in selectors[:20]:
            try:
                vals,why,_=_evaluate(scope,selector,attr,field,url,kind,grouped,cancel)
            except InterruptedError:
                raise
            except Exception:
                vals=[""]*len(scope)
                why=["Invalid selector"]*len(scope)
            for i,value in enumerate(vals):
                if not accepted[i]:
                    accepted[i]=value
                    reasons[i]="" if value else (reasons[i] or why[i])
        missing=[i for i,v in enumerate(accepted) if not v]
        fields.append({"field":field,"populated":len(scope)-len(missing),"total":len(scope),
            "missing":[{"record":i+1,"reason":reasons[i],"context":scope[i].get_text(" ",strip=True)[:160]} for i in missing]})
        if not missing or field=="next_page" or len(recommendations)>=300:
            continue
        # Semantic hints and same-selector attribute repairs only; never rank by coverage alone.
        desired=ALIASES.get(field,{field})
        field_tokens=_tokens(field)
        selector_tokens=_tokens(primary)-{"div","span","article","class","href","text"}
        proposals={}
        def add(selector,attribute,evidence,score):
            if (selector,attribute)==(primary,attr):
                return
            if kind=="url" and attribute in ("text","class","alt","title"):
                return
            key=(selector,attribute)
            if score>proposals.get(key,("",0))[1]:
                proposals[key]=(evidence,score)
        for root in scope[:5]:
            check_cancel(cancel)
            try:
                existing=_matches(root,primary,grouped)
            except Exception:
                existing=[]
            for node in existing[:20]:
                for alternative in ATTRS:
                    # URL-bearing attributes must actually exist, and changing a text field to
                    # unrelated attributes is not recommended.
                    if alternative!=attr and node.has_attr(alternative) and (kind=="url" and alternative in ("href","src","data-src","data-original","data-full") or attr not in ("text","auto") and alternative in ("title","alt")):
                        add(primary,alternative,"Same matched element; alternate attribute",80)
            for node in root.find_all(["a","h1","h2","h3","h4","p","span","div","img","strong"],limit=350):
                check_cancel(cancel)
                if in_chrome(node):
                    continue
                attrs=[(a,k,s) for f,a,k,s in field_evidence(node,root,url,grouped) if f in desired]
                hints=_tokens(" ".join([str(node.get("id","")),*node.get("class",[]),str(node.get("itemprop",""))]))
                if hints & (field_tokens|selector_tokens):
                    attrs.append((attr,kind,65))
                for a,k,score in attrs:
                    if kind=="url" and k not in ("url","auto"):
                        continue
                    for candidate in css_candidates(node,root):
                        if candidate==node.name and score<80:
                            continue
                        add(candidate,a,"Field semantics / class-name evidence",score)
        ranked=[]
        for (selector,attribute),(evidence,score) in sorted(proposals.items(),key=lambda x:(-x[1][1],-_specificity(x[0][0]),len(x[0][0]),x[0]))[:80]:
            check_cancel(cancel)
            try:
                values,_,ambiguous=_evaluate(scope,selector,attribute,field,url,kind,grouped,cancel)
            except InterruptedError:
                raise
            except Exception:
                continue
            recovered=sum(bool(values[i]) for i in missing)
            lost=sum(bool(v) and not values[i] for i,v in enumerate(accepted))
            changed=sum(bool(v) and bool(values[i]) and v!=values[i] for i,v in enumerate(accepted))
            if not recovered or lost:
                continue
            ranked.append({"field":field,"current_selector":primary,"current_attribute":attr,
                "selector":selector,"attribute":attribute,"before":len(scope)-len(missing),
                "after":sum(bool(v) for v in values),"total":len(scope),"recovered":recovered,
                "changed":changed,"ambiguous":ambiguous,"evidence":evidence,"score":score,
                "example":next((v for v in values if v),"")})
        ranked.sort(key=lambda x:(-x["recovered"],x["changed"],x["ambiguous"],-x["score"],-_specificity(x["selector"]),len(x["selector"]),x["selector"]))
        recommendations.extend(ranked[:5])
    return {"status":"OK","fields":fields,"candidates":recommendations,
            "truncated":len(html)>MAX_HTML or len(roots_all)>MAX_RECORDS or len(rules)>100}
