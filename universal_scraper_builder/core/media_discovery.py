"""Read-only search and media discovery; findings are candidates, never verified downloads."""
import re
from urllib.parse import urljoin,urlparse
from bs4 import BeautifulSoup,Tag
from soupsieve import escape
from .field_discovery import css_candidates,raw_value
from .navigation import check_cancel

def unique_selector(node,soup):
    options=css_candidates(node,soup)
    if node.get("name"):
        options.insert(1,node.name+"[name="+escape(str(node["name"]))+"]")
    if node.get("type"):
        options.append(node.name+"[type="+escape(str(node["type"]))+"]")
    return next((s for s in options if len(soup.select(s))==1 and soup.select_one(s) is node),"")

def detect_search_forms(html,url,cancel=None):
    soup=BeautifulSoup(html,"html.parser")
    results=[]
    for node in soup.find_all("input",limit=1000):
        check_cancel(cancel)
        typ=node.get("type","text").lower()
        if typ not in ("text","search") or node.has_attr("disabled") or node.has_attr("readonly"):
            continue
        form=node.find_parent("form")
        if form and (form.select_one('input[type="password"]') or any(x in str(form.get("action","")).lower() for x in ("login","signin","register","checkout"))):
            continue
        hints=" ".join(str(node.get(k,"")) for k in ("name","id","placeholder","aria-label","class")).lower()
        search=typ=="search" or bool(re.search(r"search|query|keyword|\bq\b",hints))
        if not search:
            continue
        selector=unique_selector(node,soup)
        if not selector:
            continue
        submit=""
        if form:
            for button in form.select('button:not([type]),button[type="submit"],input[type="submit"]'):
                if not button.has_attr("disabled"):
                    submit=unique_selector(button,soup)
                    if submit:
                        break
        method=form.get("method","get").upper() if form else "Unknown"
        action=urljoin(url,form.get("action","")) if form else ""
        if action and urlparse(action).scheme not in ("http","https"):
            action=""
        results.append(dict(selector=selector,submit=submit,method=method,action=action,
            score=95 if typ=="search" else 85,example=str(node.get("placeholder",""))))
    return results[:20]

def search_steps(candidate,marker="",timeout=15):
    selector=candidate["selector"]
    steps=[("wait_visible",selector,""),("clear_input",selector,""),("enter_text",selector,"{search_term}")]
    # User supplies a results marker for AJAX; otherwise URL change must be verified.
    steps.append(("remember_content",marker,"") if marker else ("remember_url","",""))
    steps.append(("click",candidate["submit"],"") if candidate["submit"] else ("press_enter",selector,""))
    steps.append(("wait_content_changed",marker,"") if marker else ("wait_url_changed","",""))
    steps.append(("capture","",""))
    return [dict(action=a,selector=s,value=v,timeout=timeout) for a,s,v in steps]

IMAGE_EXT=re.compile(r"\.(?:jpe?g|png|webp|gif|avif|bmp|svg|tiff?)(?:$)",re.I)
def discover_media(html,url,container="",cancel=None):
    soup=BeautifulSoup(html,"html.parser")
    roots=soup.select(container)[:30] if container else [soup]
    rows={}
    def add(kind,node,attr,root):
        value=raw_value(node,attr,url,"url")
        if not value or str(node.get(attr,"")).startswith("#"):
            return
        options=css_candidates(node,root)
        selector=next((s for s in options if s==":scope" or root.select(s)),node.name)
        key=(kind,selector,attr)
        if key not in rows:
            rows[key]=dict(kind=kind,selector=selector,attribute=attr,count=0,example=value)
        rows[key]["count"]+=1
    for root in roots:
        check_cancel(cancel)
        for node in root.find_all("img",limit=1000):
            check_cancel(cancel)
            for attr in ("src","data-src","data-original","data-full","data-fullsize","data-large"):
                if node.get(attr):
                    add("Image reference" if attr in ("src","data-src") else "Possible larger image",node,attr,root)
            anchor=node.find_parent("a",href=True)
            if anchor and (not container or anchor is root or root in anchor.parents):
                href=raw_value(anchor,"href",url,"url")
                if IMAGE_EXT.search(urlparse(href).path):
                    add("Direct image link candidate",anchor,"href",root)
        for node in root.find_all("a",href=True,limit=2000):
            check_cancel(cancel)
            href=raw_value(node,"href",url,"url")
            if not href:
                continue
            path=urlparse(href).path
            if IMAGE_EXT.search(path):
                # Already accounted for image-wrapping links above.
                if not node.find("img"):
                    add("Direct image link candidate",node,"href",root)
            elif re.search(r"(?:^|[/_-])(?:gallery|galleries|album|albums|photos|sets)(?:[/_-]|$)",path,re.I):
                add("Gallery page candidate",node,"href",root)
    return sorted(rows.values(),key=lambda x:(x["kind"],-x["count"],x["selector"]))[:100]
