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
