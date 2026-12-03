"""Translate visual page drafts into the existing bounded workflow runtime."""
from dataclasses import dataclass, field
from soupsieve import compile as compile_selector
from .following_process import NamedField, make_config
from .models import SiteConfig
from .workflow import Stage, validate_stages

@dataclass
class PageDraft:
    name: str
    url: str = ""
    mode: str = "requests"
    fields: list = field(default_factory=list)
    container: str = ""
    next_selector: str = ""
    max_pages: int = 1
    source_field: str = ""
    max_inputs: int = 5

def build_stages(drafts):
    stages = []
    if not 1 <= len(drafts) <= 2:
        raise ValueError("Configure one directory and optionally one detail page.")
    for index, draft in enumerate(drafts):
        config = make_config(draft.url, draft.mode, draft.fields)
        if not 1 <= draft.max_pages <= 100 or not 1 <= draft.max_inputs <= 1000:
            raise ValueError("Invalid page or detail limit.")
        if draft.container:
            compile_selector(draft.container)
        rules = {}
        for f in config["fields"]:
            if f["name"] == "next_page":
                raise ValueError("Use the dedicated Next Page control for pagination.")
            rules[f["name"]] = {"selector": f["selector"], "attribute": f["attribute"],
                                "value_type": "url" if f["as_url"] else "text"}
        if draft.next_selector:
            compile_selector(draft.next_selector)
            rules["next_page"] = {"selector": draft.next_selector, "attribute": "href", "value_type": "url"}
        elif draft.max_pages > 1:
            raise ValueError("Select a Next Page link before increasing the page limit.")
        if index and not draft.source_field:
            raise ValueError("Choose a directory URL field for the detail page.")
        stage = Stage(draft.name, SiteConfig(draft.name, config["url"], draft.mode, rules,
                      draft.max_pages, record_container=draft.container),
                      source_stage=stages[0].id if index else "",
                      source_field=draft.source_field if index else "",
                      max_inputs=draft.max_inputs if index else 1, workers=1, request_delay=1.0)
        stages.append(stage)
    errors = validate_stages(stages)
    if errors:
        raise ValueError("; ".join(errors))
    return stages

def describe_plan(drafts):
    lines = []
    for i, d in enumerate(drafts):
        lines.append(f"Page {i+1}: {d.name}")
        lines.append(f"  Load {'each '+d.source_field if i else d.url or '(choose URL)'} using {d.mode}")
        if d.container:
            lines.append("  For each record: " + d.container)
        else:
            lines.append("  Extract from whole page")
        for f in d.fields:
            lines.append(f"    {f.name} = {f.attribute} from {f.selector}")
        if d.next_selector:
            lines.append(f"  Follow next page: {d.next_selector} (maximum {d.max_pages} pages)")
    lines.append("Return results with directory/detail parent relationships.")
    return "\n".join(lines)
