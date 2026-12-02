"""Bundled, bounded public book-catalogue demonstration. No network on load."""
from .workflow import Stage
from .models import SiteConfig

START_URL="https://books.toscrape.com/"
SAMPLE_URL=START_URL+"catalogue/a-light-in-the-attic_1000/index.html"

def rule(selector,attribute="text",kind="text"):
    return {"selector":selector,"attribute":attribute,"value_type":kind}

def demo_stages():
    directory=Stage(name="Directory",config=SiteConfig(
        name="Books demo directory",start_url=START_URL,fetch_mode="requests",
        preset="Custom Website",max_pages=3,record_container="article.product_pod",
        selectors={"product_name":rule("h3 a","title"),
                   "product_url":rule("h3 a","href","url"),
                   "price":rule(".price_color"),
                   "stock":rule(".availability"),
                   "next_page":rule("li.next a","href","url")}),
        workers=2,request_delay=1.0,max_inputs=1)
    details=Stage(name="Details",config=SiteConfig(
        name="Books demo details",start_url=SAMPLE_URL,fetch_mode="requests",
        preset="Custom Website",max_pages=1,
        selectors={"title":rule(".product_main h1"),
                   "description":rule("#product_description + p"),
                   "price":rule(".product_main .price_color")}),
        source_stage=directory.id,source_field="product_url",
        workers=2,request_delay=1.0,max_inputs=5)
    return [directory,details]

def configured_url_field_names(selectors):
    """Include declared URL fields even while selectors are awaiting configuration."""
    from .workflow import url_fields
    names=url_fields(selectors)
    for name,rule in selectors.items():
        if name!="next_page" and isinstance(rule,dict) and rule.get("value_type")=="url" and name not in names:
            names.append(name)
    return names
