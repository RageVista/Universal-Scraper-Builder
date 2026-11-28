"""Evidence-based field and pagination suggestions. No browser actions are executed."""
from collections import defaultdict
from urllib.parse import urljoin, urlparse
import re
from bs4 import BeautifulSoup, Tag
from soupsieve import escape
from .navigation import check_cancel
from .website_analysis import in_chrome, GENERIC

def css_candidates(node, root):
    tag=node.name
    if node is root:
        return [":scope"]
    out=[]
    if node.get("id"):
        out.append("#"+escape(str(node["id"])))
    classes=[str(c) for c in node.get("class",[]) if str(c).lower() not in GENERIC | {"one","two","three","four","five","zero","instock","outofstock","in-stock","out-of-stock","disabled","loading"} and not re.search(r"\d",str(c))]
    for cls in classes[:4]:
        out.append(tag+"."+escape(cls))
        out.append("."+escape(cls))
    if isinstance(node.parent,Tag) and node.parent is not root and node.parent.name in ("h1","h2","h3","h4","figure"):
        out.append(node.parent.name+" > "+tag)
    out.append(tag)
    return list(dict.fromkeys(out))

def raw_value(node, attr, url, kind):
    value=node.get_text(" ",strip=True) if attr=="text" else node.get(attr,"")
    if isinstance(value,list):
        value=" ".join(value)
    value=str(value).strip()
    if kind=="url" and value:
        value=urljoin(url,value)
        if urlparse(value).scheme not in ("http","https") or not urlparse(value).hostname:
            return ""
    return value

def field_evidence(node, root, url, grouped):
    text=node.get_text(" ",strip=True)
    classes=" ".join(node.get("class",[])).lower()
    hints=" ".join([classes,str(node.get("id","")).lower(),str(node.get("itemprop","")).lower()])
    heading=node.name in ("h1","h2","h3","h4")
    heading_link=node.name=="a" and isinstance(node.parent,Tag) and node.parent.name in ("h1","h2","h3","h4")
    if heading or heading_link:
        if heading_link and node.get("title"):
            yield ("product_name" if grouped else "name","title","text",95)
        if text:
            yield ("product_name" if grouped else "name","text","text",85 if heading else 80)
    if node.name=="a" and node.get("href") and heading_link:
        yield ("product_url" if grouped else "detail_url","href","url",95)
    if node.name=="img":
        for attr in ("data-original","data-src","src"):
            if node.get(attr):
                yield ("image_url","%s"%attr,"url",90 if attr!="src" else 85)
    if re.search(r"(?:price|cost|amount)",hints) and re.fullmatch(r"(?:[£$€¥₹]\s*)?\d[\d,.]*(?:\s*[A-Z]{3})?",text):
        yield ("price","text","text",95)
    if re.search(r"availability|stock",hints) and text and len(text)<180:
        yield ("stock","text","text",95)
    if re.search(r"star-rating|rating|stars",hints):
        if node.get("class"):
            yield ("rating","class","text",90)
        elif text:
            yield ("rating","text","text",80)
    if not grouped and node.name=="p" and re.search(r"description|summary",hints) and len(text)>20:
        yield ("description","text","text",85)
    if not grouped and node.name=="p" and node.find_previous_sibling() is not None and node.find_previous_sibling().get("id")=="product_description":
        yield ("description","text","text",95)

def suggest_fields(html,url,container="",cancel=None):
    soup=BeautifulSoup(html,"html.parser")
    grouped=bool(container)
    roots=soup.select(container)[:30] if grouped else [soup]
    if not roots:
        return []
    candidates={}
    for root in roots[:3]:
        check_cancel(cancel)
        nodes=([root] if grouped else [])+list(root.find_all(["a","h1","h2","h3","h4","p","span","div","img","strong"],limit=1800))
        for node in nodes:
            if in_chrome(node):
                continue
            for field,attr,kind,score in field_evidence(node,root,url,grouped):
                selectors=css_candidates(node,root)
                if field=="description" and node.name=="p":
                    prev=node.find_previous_sibling()
                    if prev and prev.get("id"):
                        selectors.insert(0,"#"+escape(str(prev["id"]))+" + p")
                for selector in selectors:
                    key=(field,selector,attr,kind)
                    candidates[key]=max(score,candidates.get(key,0))
    ranked=defaultdict(list)
    for (field,selector,attr,kind),base in sorted(candidates.items(),key=lambda kv:-kv[1])[:350]:
        check_cancel(cancel)
        values=[]
        hits=0
        for root in roots:
            matches=[root] if selector==":scope" else root.select(selector)
            if len(matches)!=1:
                continue
            value=raw_value(matches[0],attr,url,kind)
            if not value:
                continue
            if field=="price" and not re.fullmatch(r"(?:[£$€¥₹]\s*)?\d[\d,.]*(?:\s*[A-Z]{3})?",value):
                continue
            # Verify semantic evidence on every matched record.
            if not any(f==field and a==attr for f,a,k,s in field_evidence(matches[0],root,url,grouped)):
                continue
            hits+=1
            values.append(value)
        coverage=round(hits*100/len(roots))
        if coverage<60:
            continue
        specificity=3 if " > " in selector or " + " in selector else 2 if "." in selector or "#" in selector else 0
        score=min(100,round(base*.8+coverage*.17+specificity))
        ranked[field].append(dict(field=field,selector=selector,attribute=attr,value_type=kind,score=score,coverage=coverage,example=values[0][:240]))
    return [sorted(items,key=lambda x:(-x["score"],len(x["selector"]),x["selector"]))[0] for field,items in sorted(ranked.items())]

def detect_pagination(html,url,cancel=None):
    soup=BeautifulSoup(html,"html.parser")
    results=[]
    for node in soup.find_all(["a","button","link"],limit=5000):
        check_cancel(cancel)
        text=node.get_text(" ",strip=True).lower()
        hints=" ".join([str(node.get("aria-label","")),str(node.get("title","")),str(node.get("id",""))," ".join(node.get("class",[]))]).lower()
        rel=node.get("rel",[])
        parent=node.parent
        parent_next=isinstance(parent,Tag) and "next" in parent.get("class",[])
        disabled=node.has_attr("disabled") or node.get("aria-disabled")=="true" or "disabled" in node.get("class",[]) or (isinstance(parent,Tag) and "disabled" in parent.get("class",[]))
        if disabled:
            continue
        more=bool(re.search(r"load[\s_-]*more|show[\s_-]*more|view[\s_-]*more",text+" "+hints))
        next_hint= "next" in rel or parent_next or text in ("next","next page","›","»","→") or bool(re.search(r"\bnext(?:[\s_-]*page)?\b",hints))
        if not more and not next_hint:
            continue
        if more and node.name=="link":
            continue
        target=raw_value(node,"href",url,"url") if node.get("href") and not node["href"].startswith("#") else ""
        if target and (target.split("#",1)[0]==url.split("#",1)[0] or urlparse(target).hostname!=urlparse(url).hostname):
            target=""
        mode="load_more" if more else "url" if target else "next"
        if node.name=="link" and mode!="url":
            continue
        selectors=css_candidates(node,soup)
        if "next" in rel:
            selectors.insert(0,node.name+'[rel~="next"]')
        if parent_next:
            selectors.insert(0,parent.name+".next > "+node.name)
        if node.get("aria-label"):
            selectors.insert(0,node.name+"[aria-label="+escape(str(node["aria-label"]))+"]")
        selector=next((s for s in selectors if len(soup.select(s))==1 and soup.select_one(s) is node),None)
        if not selector:
            continue
        score=98 if "next" in rel or parent_next else 85 if text in ("next","next page","load more","show more") else 65
        results.append(dict(mode=mode,selector=selector,score=score,example=target or node.get_text(" ",strip=True)[:120],attribute="href" if mode=="url" else ""))
    return sorted(results,key=lambda x:(-x["score"],x["selector"]))[:15]
