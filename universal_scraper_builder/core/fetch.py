"""Pluggable HTML loading. Selenium stays in the worker, never the UI thread."""
from dataclasses import dataclass
from urllib.parse import urlparse
import requests
from collections import deque
from threading import Lock
from time import monotonic
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

# Bounded, process-local history. No response bodies or sensitive header values.
_FETCH_EVENTS=deque(maxlen=500)
_FETCH_LOCK=Lock()
_FETCH_SEQUENCE=0
_SAFE_HEADERS={'content-type','content-length','content-encoding','cache-control','retry-after','date','server'}

def diagnostic_url(url):
    try:
        p=urlsplit(str(url))
        host=p.hostname or ''
        if ':' in host:
            host='['+host+']'
        if p.port:
            host+=':'+str(p.port)
        return urlunsplit((p.scheme,host,p.path,'[redacted]' if p.query else '', ''))
    except ValueError:
        return '[invalid URL]'

def diagnostic_headers(headers):
    return {str(k):str(v)[:500] for k,v in headers.items() if str(k).lower() in _SAFE_HEADERS}

def record_fetch_event(event):
    global _FETCH_SEQUENCE
    with _FETCH_LOCK:
        _FETCH_SEQUENCE+=1
        _FETCH_EVENTS.append(dict(event,sequence=_FETCH_SEQUENCE))

def fetch_events():
    from copy import deepcopy
    with _FETCH_LOCK:
        return deepcopy(list(_FETCH_EVENTS))

def clear_fetch_events():
    with _FETCH_LOCK:
        _FETCH_EVENTS.clear()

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
    started=monotonic()
    event={"timestamp":datetime.now(timezone.utc).isoformat(timespec="seconds"),"requested_url":diagnostic_url(url),"final_url":"","method":mode,"status_code":None,"outcome":"error","duration_ms":0,"html_chars":None,"body_bytes":None,"request_headers":{},"response_headers":{},"redirects":[],"error_type":""}
    try:
        result=_fetch_impl(url,mode,timeout,cancel,event)
        event.update(final_url=diagnostic_url(result.url),status_code=result.status_code,html_chars=len(result.html),outcome="success")
        return result
    except Exception as exc:
        event["error_type"]=type(exc).__name__
        event["outcome"]="cancelled" if isinstance(exc,InterruptedError) else "error"
        raise
    finally:
        event["duration_ms"]=round((monotonic()-started)*1000)
        record_fetch_event(event)

def _fetch_impl(url,mode,timeout,cancel,event):
    url = validate_url(url)
    if cancel is not None and cancel.is_set():
        raise InterruptedError("Cancelled")
    if mode == "requests":
        with requests.Session() as session:
            session.headers.update({"User-Agent": "Mozilla/5.0 (compatible; UniversalScraperBuilder/0.1)"})
            response = session.get(url, timeout=timeout)
            event.update(final_url=diagnostic_url(response.url),status_code=response.status_code,
                         body_bytes=len(response.content),request_headers=diagnostic_headers(response.request.headers),
                         response_headers=diagnostic_headers(response.headers),
                         redirects=[{"status_code":h.status_code,"url":diagnostic_url(h.url)} for h in response.history])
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
