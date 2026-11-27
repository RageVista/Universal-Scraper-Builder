"""Shared configuration and scraped-document models."""
from dataclasses import dataclass, field
from typing import Dict, Any

ROLES = (
    "actress_name", "aliases", "profile_urls", "gallery_urls",
    "image_urls", "next_page",
)

@dataclass
class SiteConfig:
    name: str
    start_url: str
    fetch_mode: str = "requests"
    selectors: Dict[str, str | dict[str, Any]] = field(default_factory=dict)
    max_pages: int = 1
    id: int | None = None
    record_container: str = ""
    preset: str = ""

PRESETS = ("ImageScraper", "Custom Website", "Product Catalogue")

def resolve_preset(saved, selectors):
    """Use explicit saved choice, or infer a preset for older configurations."""
    if saved in PRESETS:
        return saved
    keys = set(selectors)
    if {"product_name", "product_url", "price"}.issubset(keys):
        return "Product Catalogue"
    if not keys or (keys.issubset(ROLES) and keys != {"next_page"}) or {"actress_name", "profile_urls"}.issubset(keys):
        return "ImageScraper"
    return "Custom Website"
