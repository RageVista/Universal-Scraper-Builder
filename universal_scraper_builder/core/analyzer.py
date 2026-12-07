"""DOM analysis, selector candidate generation, and extraction. No Qt dependencies."""
from collections import Counter
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
import re
from bs4 import BeautifulSoup, Tag
from soupsieve.util import SelectorSyntaxError

from .models import ROLES
from .transformations import apply_transformations, apply_conditions, validate_extracted_values

_HINTS = {
    "actress_name": ("h1", "profile-name", "model-name", "actress-name", "user-name", "username", "title"),
    "aliases": ("alias", "aka", "also-known", "other-name"),
    "profile_urls": ("profile", "model", "actress", "performer", "user"),
    "gallery_urls": ("gallery", "album", "set", "collection"),
    "image_urls": ("photo", "image", "picture", "gallery"),
    "next_page": ("next", "pagination", "pager"),
}

@dataclass
class Suggestion:
    role: str
    selector: str
    score: int
    matches: int
    example: str
    attribute: str = "auto"


def _safe_token(token: str) -> str:
    return re.sub(r"([^a-zA-Z0-9_-])", lambda m: "\\" + m.group(1), token)


def element_selector(tag: Tag) -> str:
    """Readable candidate selector for one element; never claims uniqueness."""
    if tag.get("id"):
        return f"#{_safe_token(str(tag['id']))}"
    classes = [str(c) for c in tag.get("class", []) if str(c)]
    if classes:
        return f"{tag.name}." + ".".join(_safe_token(c) for c in classes[:2])
    return tag.name


def _extract_value(tag: Tag, role: str, base_url: str, attribute: str = "auto", value_type: str = "auto", transformations=None, conditions=None) -> str:
    if attribute == "text":
        candidate = tag.get_text(" ", strip=True)
    elif attribute != "auto":
        candidate = tag.get(attribute)
    elif role == "image_urls":
        # Explicitly distinguish a thumbnail reference from confirmed full-size URLs.
        candidate = tag.get("data-full") or tag.get("data-original") or tag.get("src") or tag.get("href")
    elif role in {"profile_urls", "gallery_urls", "next_page"}:
        candidate = tag.get("href") or tag.get("data-url")
    else:
        candidate = tag.get_text(" ", strip=True)
    if not candidate:
        return ""
    value = (" ".join(candidate) if isinstance(candidate, list) else str(candidate)).strip()
    if not value:
        return ""
    if transformations:
        value = apply_transformations(value, transformations)
    if conditions and value.strip():
        value = apply_conditions(value, conditions)
    if not value.strip():
        return ""
    if value_type == "url" or (value_type == "auto" and role in {"image_urls", "profile_urls", "gallery_urls", "next_page"}):
        value = urljoin(base_url, value)
        if urlparse(value).scheme not in {"http", "https"}:
            return ""
    return value


def _selector_candidates(rule):
    primary = rule.get("selector", "") if isinstance(rule, dict) else rule
    fallbacks = rule.get("fallbacks", []) if isinstance(rule, dict) else []
    return [selector.strip() for selector in [primary, *fallbacks] if selector.strip()]


def extract_field(node, role, base_url, rule, grouped=False):
    """Try each selector in order; only accepted nonempty values stop fallback."""
    attribute = rule.get("attribute", "auto") if isinstance(rule, dict) else "auto"
    value_type = rule.get("value_type", "auto") if isinstance(rule, dict) else "auto"
    steps = rule.get("transformations", []) if isinstance(rule, dict) else []
    conditions = rule.get("conditions", []) if isinstance(rule, dict) else []
    errors = []
    validations = rule.get("validations", []) if isinstance(rule, dict) else []
    for selector in _selector_candidates(rule):
        try:
            matches = [node] if grouped and selector == ":scope" else node.select(selector)
            values = []
            for tag in matches:
                try:
                    value = _extract_value(tag, role, base_url, attribute, value_type, steps, conditions)
                    if value:
                        values.append(value)
                except (ValueError, SyntaxError, TypeError) as exc:
                    errors.append(f"{selector}: {exc}")
            values, rejected = validate_extracted_values(values, [v for v in validations if v["op"] != "required"])
            errors.extend(rejected)
            if values:
                return (values if grouped else list(dict.fromkeys(values))), selector, list(dict.fromkeys(errors))
        except (ValueError, SyntaxError, TypeError, SelectorSyntaxError) as exc:
            errors.append(f"{selector}: {exc}")
    _, missing = validate_extracted_values([], validations)
    return [], "", list(dict.fromkeys(errors + missing))


def extract(html, base_url, selectors):
    soup = BeautifulSoup(html, "html.parser")
    values, errors = {}, {}
    roles = ROLES if set(selectors).issubset(ROLES) else selectors
    for role in roles:
        values[role], _, problems = extract_field(soup, role, base_url, selectors.get(role, ""))
        if problems:
            errors[role] = "; ".join(problems)
    return values, errors


def extract_records(html, base_url, selectors, container, parent_group='', inherited_fields=()):
    soup = BeautifulSoup(html, "html.parser")
    records, errors = [], {}
    try:
        containers = soup.select(container)
    except (ValueError, SyntaxError, TypeError) as exc:
        return [], {"record_container": str(exc)}
    if not containers:
        return [], {"record_container": "No matching containers"}
    for node in containers:
        group = node.find_parent() if parent_group else None
        if parent_group:
            import soupsieve
            while group is not None and not soupsieve.match(parent_group, group):
                group = group.parent
            if group is None:
                errors['parent_group'] = 'Some records have no matching parent group.'
        record = {}
        for role, rule in selectors.items():
            if role == "next_page" or (not _selector_candidates(rule) and not (isinstance(rule, dict) and rule.get("validations"))):
                continue
            scope = group if role in inherited_fields else node
            if scope is None:
                record[role] = []
                continue
            record[role], _, problems = extract_field(scope, role, base_url, rule, grouped=True)
            if problems:
                errors[role] = "; ".join(problems)
        records.append(record)
    return records, errors

def page_result(html, url, selectors, container="", diagnostics=False, parent_group="", inherited_fields=()):
    data, errors = extract(html, url, selectors)
    result = {"url": url, "data": data, "errors": errors}
    if container.strip():
        records, record_errors = extract_records(html, url, selectors, container, parent_group, inherited_fields)
        result["records"] = records
        result["errors"] = {key: value for key, value in errors.items() if key == "next_page"}
        result["errors"].update(record_errors)
    if diagnostics:
        result["diagnostics"] = selector_diagnostics(html, url, selectors, container)
    return result

def suggest_containers(html):
    soup = BeautifulSoup(html, "html.parser")
    counts = Counter()
    for node in soup.find_all(["article", "li", "div", "tr", "section"]):
        if node.get("class") and node.find("a", href=True):
            counts[element_selector(node)] += 1
    return [(selector, count) for selector, count in counts.most_common(30) if count > 1]

def suggest(html: str, base_url: str, limit_per_role: int = 8, rules=None) -> list[Suggestion]:
    soup = BeautifulSoup(html, "html.parser")
    results: list[Suggestion] = []
    roles = ROLES if rules is None else tuple(rules)
    hints = {**_HINTS, "product_name": ("product-name", "title", "h3"), "product_url": ("product", "catalogue", "h3"), "price": ("price", "cost"), "stock": ("stock", "availability"), "image_url": ("image", "photo", "thumbnail"), "book_rating": ("rating", "star"), "name": ("name", "title", "h1")}
    candidates: dict[str, Tag] = {}
    for tag in soup.find_all(True):
        if tag.name in {"script", "style", "meta", "link", "head"}:
            continue
        if not (tag.get("id") or tag.get("class") or tag.name in {"h1", "h2", "img", "a"}):
            continue
        selector = element_selector(tag)
        candidates.setdefault(selector, tag)
        if tag.name == "a" and tag.parent and tag.parent.name:
            candidates.setdefault(element_selector(tag.parent) + " > a", tag)
    for selector, tag in candidates.items():
        try:
            matches = soup.select(selector)
        except Exception:
            continue
        if len(matches) > 250 or not matches:
            continue
        haystack = " ".join([
            selector.lower(), str(tag.get("rel", "")).lower(), str(tag.get("aria-label", "")).lower(),
            str(tag.get("title", "")).lower(), str(tag.get("href", "")).lower(),
        ])
        # Evaluate pagination markers on both the element and its ancestors.
        def pagination_link(node):
            if node.name != "a":
                return False
            for ancestor in [node, *list(node.parents)[:3]]:
                classes = ancestor.get("class", [])
                tokens = set(re.split(r"[^a-z0-9]+", " ".join([*classes, str(ancestor.get("id", "")), str(ancestor.get("rel", "")), str(ancestor.get("aria-label", ""))]).lower()))
                if tokens & {"next", "prev", "previous", "pagination", "pager"}:
                    return True
            return False
        for role in roles:
            rule = (rules or {}).get(role, {})
            attribute = rule.get("attribute", "auto") if isinstance(rule, dict) else "auto"
            value_type = rule.get("value_type", "auto") if isinstance(rule, dict) else "auto"
            hint_count = sum(h in haystack for h in hints.get(role, tuple(x for x in role.lower().replace("-", "_").split("_") if len(x)>2)))
            if role in {"image_urls", "image_url"} and tag.name == "img":
                hint_count += 2
            if role == "next_page" and str(tag.get("rel", "")).lower().find("next") >= 0:
                hint_count += 4
            if role == "actress_name" and tag.name == "h1":
                hint_count += 3
            if role in {"profile_urls", "gallery_urls", "next_page"} and tag.name != "a":
                hint_count = max(0, hint_count - 1)
            if hint_count <= 0:
                continue
            is_detail_link = role in {"product_url", "profile_urls", "gallery_urls"} or (role != "next_page" and role.endswith(("_url", "_urls")) and attribute == "href")
            if is_detail_link and any(pagination_link(node) for node in matches):
                continue
            example = next((value for t in matches if (value := _extract_value(t, role, base_url, attribute, value_type))), "")
            if not example:
                continue
            score = hint_count * 10 + (8 if len(matches) == 1 and role in {"actress_name", "next_page"} else 0)
            if role == "price" and attribute in {"auto", "text"}:
                # Prefer a single monetary value, not a container with stock/button text.
                price_pattern = r"(?:[£$€¥₹]\s*)?\d[\d,.]*(?:\s*[A-Z]{3})?"
                if re.fullmatch(price_pattern, example.strip()):
                    score += 20
                else:
                    score -= 15
            results.append(Suggestion(role, selector, score, len(matches), example[:150], attribute))
    best: list[Suggestion] = []
    for role in roles:
        items = sorted((s for s in results if s.role == role), key=lambda s: (-s.score, s.matches, s.selector))
        best.extend(items[:limit_per_role])
    return best


def html_tree(html: str, max_nodes: int = 2000):
    """Yield (depth, label, selector) tuples, capped to avoid UI overload."""
    soup = BeautifulSoup(html, "html.parser")
    root = soup.body or soup.html or soup
    stack = [(root, 0)]
    count = 0
    while stack and count < max_nodes:
        tag, depth = stack.pop()
        if not isinstance(tag, Tag):
            continue
        label = f"<{tag.name}>"
        if tag.get("id"):
            label += f"  id={tag.get('id')}"
        if tag.get("class"):
            label += "  class=" + " ".join(tag.get("class", [])[:3])
        label += "  " + tag.get_text(" ", strip=True)[:65] if tag.name in {"a", "h1", "h2", "span", "img"} else ""
        yield depth, label, element_selector(tag)
        count += 1
        children = [x for x in tag.children if isinstance(x, Tag)]
        stack.extend((child, depth + 1) for child in reversed(children))

def selector_diagnostics(html, url, selectors, container=""):
    """Inspect selector matches and trace built-in steps without executing custom code."""
    soup = BeautifulSoup(html, "html.parser")
    diagnostics = {}
    for role, rule in selectors.items():
        candidates = _selector_candidates(rule)
        if not candidates:
            continue
        grouped = bool(container and role != "next_page")
        info = {"matches": {}, "trace": []}
        diagnostics[role] = info
        try:
            nodes = soup.select(container)[:10] if grouped else [soup]
            for selector in candidates:
                matches = [tag for node in nodes for tag in ([node] if grouped and selector == ":scope" else node.select(selector))]
                info["matches"][selector] = len(matches)
                if not matches or info["trace"]:
                    continue
                attr = rule.get("attribute", "auto") if isinstance(rule, dict) else "auto"
                value = _extract_value(matches[0], role, url, attr, "text")
                info["trace"].append({"step":"raw", "value":value[:500]})
                for step in (rule.get("transformations", []) if isinstance(rule, dict) else []):
                    if step["op"] == "custom_python":
                        info["trace"].append({"step":"custom_python", "value":"See accepted extraction result; not rerun for diagnostics"})
                        break
                    value = apply_transformations(value, [step])
                    info["trace"].append({"step":step["op"], "value":value[:500]})
            if not any(info["matches"].values()):
                info["warning"] = "Zero selector matches"
        except Exception as exc:
            info["warning"] = str(exc)
    return diagnostics
