"""Versioned, data-only teaching process persistence."""
import json
import os
import tempfile
from pathlib import Path
from dataclasses import asdict
from urllib.parse import urlsplit
from soupsieve import compile as compile_selector
from .fetch import validate_url
from .following_process import validate_field
from .process_plan import PageDraft, MAX_STAGES

from .process_output import OUTPUT_FORMATS

MAX_BYTES = 1024 * 1024

def decode_process(data):
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("Unsupported process configuration version.")
    mode, sample = data.get("execution"), data.get("sample_size")
    if mode not in ("full", "sample", "directory") or type(sample) is not int or not 1 <= sample <= 1000:
        raise ValueError("Invalid execution settings.")
    if data.get('output_format', 'staged') not in OUTPUT_FORMATS:
        raise ValueError('Invalid output format.')
    pages = data.get("pages")
    if not isinstance(pages, list) or not 1 <= len(pages) <= MAX_STAGES:
        raise ValueError("Expected one to five page stages.")
    drafts = []
    for i, page in enumerate(pages):
        if not isinstance(page, dict):
            raise ValueError("Invalid page.")
        for key in ("name", "url", "mode", "container", "next_selector", "source_field"):
            if not isinstance(page.get(key), str) or len(page[key]) > 4096:
                raise ValueError("Invalid page " + key)
        if not page["name"].strip() or page["mode"] not in ("requests", "selenium"):
            raise ValueError("Invalid page name or method.")
        if page["url"]:
            validate_url(page["url"])
            parts = urlsplit(page["url"])
            if parts.username is not None or parts.password is not None:
                raise ValueError("URLs containing credentials are not supported.")
        for key in ("container", "next_selector"):
            if page[key]:
                compile_selector(page[key])
        for key, maximum in (("max_pages", 100), ("max_inputs", 1000)):
            if type(page.get(key)) is not int or not 1 <= page[key] <= maximum:
                raise ValueError("Invalid " + key)
        fields = page.get("fields")
        if not isinstance(fields, list) or len(fields) > 100:
            raise ValueError("Invalid fields.")
        rows = []
        for f in fields:
            if not isinstance(f, dict) or any(not isinstance(f.get(k), str) for k in ("name", "selector", "attribute")) or type(f.get("as_url")) is not bool:
                raise ValueError("Invalid field.")
            row = validate_field(f["name"], f["selector"], f["attribute"], f["as_url"], f.get("transformations", []))
            if row.name == "next_page" or any(old.name == row.name for old in rows):
                raise ValueError("Duplicate or reserved field name.")
            rows.append(row)
        if not i and page["source_field"]:
            raise ValueError("Directory cannot follow another stage.")
        skip = page.get("skip_empty_records", False)
        required = page.get("required_fields", [])
        if type(skip) is not bool or not isinstance(required, list) or any(not isinstance(n, str) or n not in {r.name for r in rows} for n in required) or len(set(required)) != len(required):
            raise ValueError("Invalid record quality settings.")
        parent_group = page.get('parent_group', '')
        inherited = page.get('inherited_fields', [])
        if not isinstance(parent_group, str) or len(parent_group) > 4096 or not isinstance(inherited, list) or any(not isinstance(n, str) or n not in {r.name for r in rows} for n in inherited) or len(set(inherited)) != len(inherited):
            raise ValueError('Invalid parent group settings.')
        if parent_group:
            compile_selector(parent_group)
        drafts.append(PageDraft(**{k:page[k] for k in ("name","url","mode","container","next_selector","source_field","max_pages","max_inputs")}, fields=rows, skip_empty_records=skip, required_fields=required, parent_group=parent_group, inherited_fields=inherited))
    # Incomplete drafts may be saved. Existing run validation rejects incomplete links.
    return drafts, mode, sample

def save_process(path, drafts, execution, sample_size, output_format='staged'):
    data = {"version":1,"pages":[asdict(d) for d in drafts],"execution":execution,"sample_size":sample_size,"output_format":output_format}
    decode_process(data)
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    if len(payload) > MAX_BYTES:
        raise ValueError("Process configuration exceeds 1 MiB.")
    path = Path(path)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(payload)
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)

def load_process(path, include_output=False):
    with Path(path).open("rb") as stream:
        payload = stream.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("Process configuration exceeds 1 MiB.")
    data = json.loads(payload.decode("utf-8"))
    decoded = decode_process(data)
    return (*decoded, data.get("output_format", "staged")) if include_output else decoded
