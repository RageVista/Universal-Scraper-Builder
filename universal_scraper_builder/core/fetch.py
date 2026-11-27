"""Pluggable HTML loading. Selenium stays in the worker, never the UI thread."""
from dataclasses import dataclass
from urllib.parse import urlparse
import requests

@dataclass
class FetchedPage:
    url: str
    html: str
    status_code: int | None
    method: str


def validate_url(url: str) -> str:
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or not parsed.hostname:
        raise ValueError("Enter a complete http:// or https:// website URL")
    return url


def decode_html(response):
    """Honor explicit HTTP charset, then HTML declaration, then UTF-8."""
    from bs4 import UnicodeDammit
    import re
    header = response.headers.get("Content-Type", "")
    match = re.search(r'charset\s*=\s*["\']?([\w.-]+)', header, re.I)
    declared = [match.group(1)] if match else []
    return UnicodeDammit(response.content, known_definite_encodings=declared,
                         user_encodings=["utf-8"], is_html=True).unicode_markup or ""


def fetch(url: str, mode: str = "requests", timeout: int = 25, cancel=None) -> FetchedPage:
    url = validate_url(url)
    if cancel is not None and cancel.is_set():
        raise InterruptedError("Cancelled")
    if mode == "requests":
        with requests.Session() as session:
            session.headers.update({"User-Agent": "Mozilla/5.0 (compatible; UniversalScraperBuilder/0.1)"})
            response = session.get(url, timeout=timeout)
            response.raise_for_status()
            result = FetchedPage(response.url, decode_html(response), response.status_code, mode)
    elif mode == "selenium":
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
        except ImportError as exc:
            raise RuntimeError("Install selenium and Chrome to use browser mode") from exc
        options = Options()
        options.add_argument("--disable-notifications")
        driver = webdriver.Chrome(options=options)
        try:
            driver.set_page_load_timeout(timeout)
            driver.get(url)
            if cancel is not None and cancel.is_set():
                raise InterruptedError("Cancelled")
            result = FetchedPage(driver.current_url, driver.page_source, None, mode)
        finally:
            driver.quit()
    else:
        raise ValueError(f"Unknown fetch mode: {mode}")
    if cancel is not None and cancel.is_set():
        raise InterruptedError("Cancelled")
    return result
