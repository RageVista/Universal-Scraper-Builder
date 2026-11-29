"""Bounded process-local workflow timeline, independent of Qt."""
from collections import deque
from threading import Lock
from time import monotonic
from datetime import datetime, timezone
from uuid import uuid4
from .fetch import diagnostic_url

_rows = deque(maxlen=2000)
_lock = Lock()
_sequence = 0

def timeline_events():
    with _lock:
        return [dict(row) for row in _rows]

def clear_timeline():
    with _lock:
        _rows.clear()

class Timeline:
    def __init__(self):
        self.run_id = uuid4().hex
        self.started = monotonic()

    def emit(self, event):
        global _sequence
        row = {key: event[key] for key in ("kind", "name", "stage_id", "status", "slot", "input", "page", "done", "total", "workers", "error_type") if key in event}
        if "url" in event:
            row["url"] = diagnostic_url(event["url"])
        with _lock:
            _sequence += 1
            row.update(sequence=_sequence, run_id=self.run_id,
                       elapsed_ms=round((monotonic()-self.started)*1000),
                       timestamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds"))
            _rows.append(row)
