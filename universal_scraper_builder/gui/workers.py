"""Cancelable Qt background tasks; never mutate widgets in worker thread."""
from threading import Event
from time import perf_counter
from ..core.performance import elapsed_ms
from PySide6.QtCore import QObject, QThread, Signal, Slot
from universal_scraper_builder.core.fetch import fetch
from universal_scraper_builder.core.analyzer import page_result, html_tree, suggest

class Worker(QObject):
    progress = Signal(str)
    page_ready = Signal(object)
    inspector_ready = Signal(object)
    preview_ready = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, task: str, url: str, mode: str, selectors=None, max_pages: int = 1, record_container: str = ""):
        super().__init__()
        self.task = task
        self.url = url
        self.mode = mode
        self.selectors = selectors or {}
        self.max_pages = max_pages
        self.record_container = record_container
        self._stop = Event()

    def cancel(self):
        self._stop.set()

    @Slot()
    def run(self):
        try:
            if self.task == "local":
                page = self.loaded_page
                if not self._stop.is_set():
                    self.preview_ready.emit([page_result(page.html, page.url, self.selectors, self.record_container, diagnostics=True)])
            elif self.task == "load":
                self.progress.emit(f"Loading {self.url}")
                page = fetch(self.url, self.mode, cancel=self._stop)
                if not self._stop.is_set():
                    started=perf_counter()
                    nodes=list(html_tree(page.html))
                    if self._stop.is_set():
                        return
                    rows=suggest(page.html,page.url,rules=self.selectors)
                    if self._stop.is_set():
                        return
                    self.inspector_ready.emit((page,nodes,rows,elapsed_ms(started)))
                    if not self._stop.is_set():
                        self.preview_ready.emit([page_result(page.html, page.url, self.selectors, self.record_container, diagnostics=True)])
            elif self.task == "suggest":
                page=self.loaded_page
                started=perf_counter()
                rows=suggest(page.html,page.url,rules=self.selectors)
                if not self._stop.is_set():
                    self.inspector_ready.emit((None,[],rows,elapsed_ms(started)))
            elif self.task == "preview":
                url = self.url
                seen = set()
                results = []
                for index in range(self.max_pages):
                    if self._stop.is_set() or url in seen:
                        break
                    seen.add(url)
                    self.progress.emit(f"Page {index + 1}/{self.max_pages}: {url}")
                    page = fetch(url, self.mode, cancel=self._stop)
                    if self._stop.is_set():
                        break
                    result = page_result(page.html, page.url, self.selectors, self.record_container, diagnostics=True)
                    results.append(result)
                    self.preview_ready.emit(results.copy())
                    following = result["data"].get("next_page", [])
                    if not following:
                        break
                    url = following[0]
            else:
                raise ValueError(f"Unknown task {self.task}")
        except InterruptedError:
            self.progress.emit("Stopped")
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        finally:
            self.finished.emit()
