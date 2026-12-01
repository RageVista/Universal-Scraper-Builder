"""Offline receiving-side simulation for generic catalogue draft review."""
import re
import hashlib
from .integration_package import inspect_package

def _domain(value):
    if not isinstance(value, str):
        raise ValueError("Inventory domains must be DNS names")
    value = value.strip().lower().rstrip(".")
    if len(value)>253 or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",value):
        raise ValueError("Invalid inventory domain")
    return value

def review_draft(raw, inventory=None):
    """Return a disabled review proposal; inventory is caller-supplied, never authoritative."""
    package = inspect_package(raw)
    manifest = package["manifest"]
    domain = manifest["domain"]
    name = manifest["name"]
    if inventory is not None and (not isinstance(inventory, (list, tuple)) or len(inventory)>1000):
        raise ValueError("Invalid review inventory")
    conflicts = []
    for row in inventory or []:
        if not isinstance(row, dict) or set(row)!={"name","domain"}:
            raise ValueError("Invalid inventory entry")
        other = _domain(row["domain"])
        label = row["name"]
        if not isinstance(label,str) or not label.strip() or len(label)>128 or any(ord(c)<32 for c in label):
            raise ValueError("Invalid inventory name")
        reasons = []
        if domain == other:
            reasons.append("same domain")
        elif domain.endswith("."+other) or other.endswith("."+domain):
            reasons.append("overlapping DNS namespace")
        if name.strip().casefold() == label.strip().casefold():
            reasons.append("same name")
        if reasons:
            conflicts.append({"name":label,"domain":other,"reasons":reasons})
    return {"name":name,"domain":domain,"package_sha256":hashlib.sha256(raw).hexdigest(),
            "package_version":package["package_info"]["package_version"],
            "integrity":package["integrity"],"authenticity":"not_verified",
            "static_configuration":"passed",
            "inventory_scope":"not_supplied" if inventory is None else "caller_supplied_only",
            "conflict_status":"conflict" if conflicts else ("not_checked" if inventory is None else "no_conflicts_in_supplied_inventory"),
            "conflicts":conflicts,"consumer_compatibility":"not_checked",
            "registration_preview":{"state":"review_only","enabled":False,"registered":False,
                                    "execution_allowed":False},
            "producer_validation":package["producer_validation"],
            "manifest":manifest}
