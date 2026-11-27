"""Shared configuration and scraped-document models."""
from dataclasses import dataclass, field
from typing import Dict

ROLES = (
    "actress_name", "aliases", "profile_urls", "gallery_urls",
    "image_urls", "next_page",
)

@dataclass
class SiteConfig:
    name: str
    start_url: str
    fetch_mode: str = "requests"
    selectors: Dict[str, str | dict[str, str]] = field(default_factory=dict)
    max_pages: int = 1
    id: int | None = None
    record_container: str = ""
