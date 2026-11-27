"""Independent workflow stage definitions. No network or Qt dependency."""
from dataclasses import dataclass, field
from copy import deepcopy
from uuid import uuid4
from .models import SiteConfig

@dataclass
class Stage:
    name: str
    config: SiteConfig
    id: str = field(default_factory=lambda: uuid4().hex)
    source_stage: str = ""
    source_field: str = ""
    enabled: bool = True
    max_inputs: int = 5

def snapshot(config, name):
    return Stage(name=name, config=deepcopy(config))

def validate_stages(stages):
    errors = []
    earlier = {}
    if not stages:
        return ["Add at least one stage."]
    for stage in stages:
        label = stage.name.strip() or "(unnamed)"
        if not stage.name.strip():
            errors.append("Stage name is required.")
        if stage.id in earlier:
            errors.append(f"{label}: duplicate stage ID.")
        if stage.enabled and stage.source_stage:
            parent = earlier.get(stage.source_stage)
            if parent is None or not parent.enabled:
                errors.append(f"{label}: source must be an earlier enabled stage.")
            else:
                rule = parent.config.selectors.get(stage.source_field, "")
                selector = rule.get("selector", "") if isinstance(rule, dict) else rule
                if not selector or stage.source_field == "next_page":
                    errors.append(f"{label}: select an extracted URL field from its source.")
                elif isinstance(rule, dict) and rule.get("value_type") == "text":
                    errors.append(f"{label}: source field is configured as text, not URL.")
        elif stage.enabled and earlier:
            errors.append(f"{label}: link this stage to an earlier stage.")
        if not 1 <= stage.max_inputs <= 1000:
            errors.append(f"{label}: input limit must be 1–1000.")
        earlier[stage.id] = stage
    if not any(s.enabled for s in stages):
        errors.append("Enable at least one stage.")
    return errors
