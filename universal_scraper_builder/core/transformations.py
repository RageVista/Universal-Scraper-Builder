"""Ordered, declarative string transformations shared by preview and exports."""
import re
import posixpath
from urllib.parse import urlsplit, urlunsplit, parse_qs, quote, unquote

OPERATIONS = {
    "replace": ("Find", "Replacement"),
    "remove": ("Text to remove",),
    "split": ("Separator", "Index (e.g. -1)"),
    "strip": (),
    "lower": (),
    "upper": (),
    "title": (),
    "capitalize": (),
    "collapse_whitespace": (),
    "prefix": ("Prefix",),
    "suffix": ("Suffix",),
    "regex_extract": ("Python regex pattern", "Group (0, number or name; blank = 0)"),
    "regex_replace": ("Python regex pattern", "Replacement (supports backreferences)"),
    "url_filename": (),
    "url_domain": (),
    "url_path": (),
    "url_extension": (),
    "url_query": (),
    "url_query_param": ("Parameter name",),
    "url_remove_query": (),
    "url_remove_fragment": (),
    "url_replace_component": ("Component: scheme, netloc, path, query, fragment", "New component value"),
    "url_encode": (),
    "url_decode": (),
}

URL_COMPONENTS = ("scheme", "netloc", "path", "query", "fragment")

def _regex_group(value):
    value = value or "0"
    return int(value) if value.isdecimal() else value

def validate_transformations(steps):
    if not isinstance(steps, list):
        raise ValueError("Transformations must be a list")
    for step in steps:
        if not isinstance(step, dict) or step.get("op") not in OPERATIONS:
            raise ValueError("Unknown transformation")
        op = step["op"]
        if op in ("replace", "remove") and not step.get("a"):
            raise ValueError("Find text must not be empty")
        a, b = step.get("a", ""), step.get("b", "")
        if not isinstance(a, str) or not isinstance(b, str):
            raise ValueError("Transformation parameters must be text")
        if op.startswith("regex_"):
            if not a:
                raise ValueError("Regex pattern must not be empty")
            try:
                pattern = re.compile(a)
                if op == "regex_extract":
                    group = _regex_group(b)
                    if (isinstance(group, int) and group > pattern.groups) or (isinstance(group, str) and group not in pattern.groupindex):
                        raise ValueError("Unknown regex capture group: " + str(group))
                else:
                    pattern.sub(b, "")
            except (re.error, IndexError, OverflowError, RecursionError) as exc:
                raise ValueError("Invalid regex: " + str(exc)) from exc
        if op == "url_query_param" and not a:
            raise ValueError("Query parameter name must not be empty")
        if op == "url_replace_component" and a not in URL_COMPONENTS:
            raise ValueError("URL component must be one of: " + ", ".join(URL_COMPONENTS))
        if op == "split":
            try:
                int(step.get("b", ""))
            except (TypeError, ValueError):
                raise ValueError("Split index must be an integer")

def _url_transform(value, op, a, b):
    if op == "url_encode":
        return quote(value, safe="")
    if op == "url_decode":
        return unquote(value)
    parts = urlsplit(value)
    if op == "url_filename":
        return posixpath.basename(parts.path)
    if op == "url_domain":
        return parts.hostname or ""
    if op == "url_path":
        return parts.path
    if op == "url_extension":
        return posixpath.splitext(posixpath.basename(parts.path))[1].lstrip(".")
    if op == "url_query":
        return parts.query
    if op == "url_query_param":
        return parse_qs(parts.query, keep_blank_values=True).get(a, [""])[0]
    if op == "url_remove_query":
        return urlunsplit(parts._replace(query=""))
    if op == "url_remove_fragment":
        return urlunsplit(parts._replace(fragment=""))
    if op == "url_replace_component":
        return urlunsplit(parts._replace(**{a:b}))
    raise ValueError("Unknown URL operation")

def apply_transformations(value, steps):
    validate_transformations(steps)
    for step in steps:
        op = step["op"]
        a, b = step.get("a", ""), step.get("b", "")
        if op == "replace":
            value = value.replace(a, b)
        elif op == "remove":
            value = value.replace(a, "")
        elif op == "split":
            parts = value.split(a or None)
            index = int(b)
            if not -len(parts) <= index < len(parts):
                raise ValueError(f"Split index {index} out of range ({len(parts)} parts)")
            value = parts[index]
        elif op == "regex_extract":
            match = re.search(a, value)
            value = (match.group(_regex_group(b)) or "") if match else ""
            if not value:
                return ""
        elif op == "regex_replace":
            value = re.sub(a, b, value)
        elif op.startswith("url_"):
            value = _url_transform(value, op, a, b)
            if not value:
                return ""
        elif op == "collapse_whitespace":
            value = " ".join(value.split())
        elif op == "prefix":
            value = a + value
        elif op == "suffix":
            value += a
        else:
            value = getattr(value, op)()
    return value

CONDITION_OPERATORS = ("contains", "not_contains", "equals", "not_equals", "starts_with", "ends_with")
CONDITION_ACTIONS = ("keep", "reject", "replace")

def validate_conditions(conditions):
    if not isinstance(conditions, list):
        raise ValueError("Conditions must be a list")
    for rule in conditions:
        if not isinstance(rule, dict) or rule.get("operator") not in CONDITION_OPERATORS:
            raise ValueError("Unknown condition operator")
        if rule.get("action") not in CONDITION_ACTIONS or rule.get("otherwise", "keep") not in CONDITION_ACTIONS:
            raise ValueError("Unknown condition action")
        if not isinstance(rule.get("match", ""), str) or not isinstance(rule.get("replacement", ""), str) or not isinstance(rule.get("else_replacement", ""), str):
            raise ValueError("Condition parameters must be text")

def apply_conditions(value, conditions):
    """Apply conditions in order to a transformed value; rejection is terminal."""
    validate_conditions(conditions)
    for rule in conditions:
        op, target = rule["operator"], rule.get("match", "")
        left, right = (value, target) if rule.get("case_sensitive", True) else (value.casefold(), target.casefold())
        matched = {"contains": lambda: right in left,
                   "not_contains": lambda: right not in left,
                   "equals": lambda: left == right,
                   "not_equals": lambda: left != right,
                   "starts_with": lambda: left.startswith(right),
                   "ends_with": lambda: left.endswith(right)}[op]()
        action = rule["action"] if matched else rule.get("otherwise", "keep")
        if action == "reject":
            return ""
        if action == "replace":
            value = rule.get("replacement" if matched else "else_replacement", "")
        if not value.strip():
            return ""
    return value
