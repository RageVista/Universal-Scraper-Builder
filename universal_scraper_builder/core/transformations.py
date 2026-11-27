"""Ordered, declarative string transformations shared by preview and exports."""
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
}

def validate_transformations(steps):
    if not isinstance(steps, list):
        raise ValueError("Transformations must be a list")
    for step in steps:
        if not isinstance(step, dict) or step.get("op") not in OPERATIONS:
            raise ValueError("Unknown transformation")
        op = step["op"]
        if op in ("replace", "remove") and not step.get("a"):
            raise ValueError("Find text must not be empty")
        if op == "split":
            try:
                int(step.get("b", ""))
            except (TypeError, ValueError):
                raise ValueError("Split index must be an integer")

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
