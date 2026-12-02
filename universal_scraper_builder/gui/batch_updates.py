"""Exception-safe Qt batch updates; preserve original signal and paint state."""
from contextlib import contextmanager

@contextmanager
def batch_updates(widget):
    updates=widget.updatesEnabled()
    blocked=widget.blockSignals(True)
    widget.setUpdatesEnabled(False)
    try:
        yield
    finally:
        widget.blockSignals(blocked)
        widget.setUpdatesEnabled(updates)
