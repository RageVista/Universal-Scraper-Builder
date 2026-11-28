"""P6: bounded, read-only HTML analysis and repeated-record discovery."""
from collections import Counter, defaultdict
from urllib.parse import urljoin, urlparse
import re
from bs4 import BeautifulSoup, Tag
from soupsieve import escape
from .fetch import validate_url
from .navigation import check_cancel

EXCLUDED = {"nav","footer","header","aside","script","style","template","noscript"}
CONTAINERS = {"article","div","li","tr","section","figure","dl"}
GENERIC = {"row","col","container","wrapper","active","selected","clearfix","hidden","visible","even","odd"}

def in_chrome(node):
    return any(isinstance(p,Tag) and (p.name in EXCLUDED or p.get("role") in ("navigation","banner","contentinfo","complementary") or set(p.get("class",[])) & {"breadcrumb","breadcrumbs","pager","pagination"}) for p in [node,*node.parents])

def shape(node):
    return tuple(child.name for child in node.children if isinstance(child,Tag) and child.name not in EXCLUDED)[:20]

def repeated_candidates(soup, cancel=None):
    groups=defaultdict(list)
    for index,node in enumerate(soup.find_all(list(CONTAINERS))):
        if index % 100 == 0:
            check_cancel(cancel)
        if index >= 12000:
            break
        if in_chrome(node):
            continue
        classes=[str(c) for c in node.get("class",[]) if str(c).lower() not in GENERIC and not re.search(r"\d",str(c))]
        # Single stable classes tolerate secondary state/layout classes.
        for cls in classes[:5]:
            groups[node.name+"."+escape(cls)].append(node)
        if node.name in ("article","li","tr","figure") and isinstance(node.parent,Tag):
            parent=node.parent
            if parent.get("id"):
                prefix="#"+escape(str(parent["id"]))
            elif parent.get("class"):
                prefix=parent.name+"."+escape(str(parent["class"][0]))
            else:
                continue
            groups[prefix+" > "+node.name].append(node)
    ranked=[]
    seen=set()
    # Bound costly selector validation, favor repeated candidates.
    for selector, nodes in sorted(groups.items(),key=lambda x:(-len(x[1]),x[0]))[:250]:
        check_cancel(cancel)
        if len(nodes)<2:
            continue
        matches=soup.select(selector)
        if len(matches)!=len(nodes) or any(a is not b for a,b in zip(matches,nodes)):
            continue
        identity=tuple(id(n) for n in matches)
        if identity in seen:
            continue
        sample=matches[:30]
        shapes=Counter(shape(n) for n in sample)
        consistency=max(shapes.values())/len(sample)
        links=sum(bool(n.find("a",href=True)) for n in sample)/len(sample)
        images=sum(bool(n.find("img") or n.name=="figure" and n.find("picture")) for n in sample)/len(sample)
        text=sum(bool(n.get_text(" ",strip=True)) for n in sample)/len(sample)
        headings=sum(bool(n.find(["h1","h2","h3","h4"])) for n in sample)/len(sample)
        if not (links or images or text):
            continue
        # Favor repeated, similar, information-bearing units rather than menus.
        score=round(30*consistency+15*links+15*images+15*headings+10*text+min(len(matches),20)*0.5+(5 if nodes[0].name=="article" else 0))
        if len(matches)>500:
            score-=10
        if any(n.find(lambda child: isinstance(child,Tag) and child is not n and child.name==n.name and set(n.get("class",[])) and set(n.get("class",[])).issubset(child.get("class",[]))) for n in sample):
            score-=15
        seen.add(identity)
        examples=[n.get_text(" ",strip=True)[:160] or "(image / non-text item)" for n in sample[:3]]
        ranked.append(dict(selector=selector,count=len(matches),score=max(0,min(100,score)),examples=examples,
            link_coverage=round(100*links),image_coverage=round(100*images),structure_consistency=round(100*consistency)))
    return sorted(ranked,key=lambda x:(-x["score"],-x["count"],x["selector"]))[:30]

def analyze_website(html, url, cancel=None):
    url=validate_url(url)
    check_cancel(cancel)
    if len(html)>5_000_000:
        raise ValueError("HTML exceeds the 5 million character analysis limit")
    soup=BeautifulSoup(html,"html.parser")
    host=urlparse(url).hostname
    title=soup.title.get_text(" ",strip=True) if soup.title else ""
    links=set()
    external=set()
    for index,a in enumerate(soup.find_all("a",href=True)):
        if index%100==0:
            check_cancel(cancel)
        raw=a["href"].strip()
        if not raw or raw.startswith("#"):
            continue
        target=urljoin(url,raw)
        parsed=urlparse(target)
        if parsed.scheme in ("http","https") and parsed.hostname:
            (links if parsed.hostname==host else external).add(target.split("#",1)[0])
    candidates=repeated_candidates(soup,cancel)
    headings=[h.get_text(" ",strip=True)[:180] for h in soup.find_all(["h1","h2","h3"])[:15]]
    scripts=len(soup.find_all("script"))
    forms=len(soup.find_all("form"))
    images=len(soup.find_all("img"))
    description=soup.find("meta",attrs={"name":"description"})
    warnings=[]
    if title.lower() in ("just a moment...","access denied","attention required!") or soup.select_one("#challenge-form"):
        warnings.append("Possible access challenge; inspect manually. No automatic bypass is attempted.")
    if not candidates:
        warnings.append("No repeated containers found. Single-record page or dynamic content may require manual inspection.")
    if scripts and not links and not headings:
        warnings.append("Sparse HTML with scripts; consider explicitly selecting Selenium.")
    page_type="Repeated listing candidate" if candidates and candidates[0]["score"]>=55 else "Single page / uncertain"
    return dict(url=url,hostname=host,title=title,description=(description.get("content","") if description else ""),
        page_type=page_type,html_chars=len(html),internal_links=len(links),external_links=len(external),
        images=images,forms=forms,scripts=scripts,headings=headings,candidates=candidates,warnings=warnings)
