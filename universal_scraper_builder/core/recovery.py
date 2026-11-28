"""Bounded recovery for idempotent Requests fetches only."""
import requests

def retryable(exc):
    if isinstance(exc, requests.HTTPError):
        response = exc.response
        # Do not retry rate limits or explicit server wait instructions.
        return (response is not None and response.status_code in (500, 502, 503, 504)
                and not response.headers.get("Retry-After"))
    return (isinstance(exc, (requests.Timeout, requests.ConnectionError))
            and not isinstance(exc, requests.exceptions.SSLError))

def fetch_with_recovery(fetcher, url, mode, cancel, throttle, notify, delay=1.0):
    if cancel.is_set():
        raise InterruptedError("Cancelled")
    try:
        return fetcher(url, mode, cancel=cancel)
    except Exception as exc:
        if mode != "requests" or not retryable(exc):
            raise
        notify("Retry waiting", type(exc).__name__)
        if cancel.wait(delay) or not throttle() or cancel.is_set():
            raise InterruptedError("Cancelled") from exc
        notify("Retry fetching", type(exc).__name__)
        try:
            result = fetcher(url, mode, cancel=cancel)
        except Exception as second:
            notify("Retry failed", type(second).__name__)
            raise
        if cancel.is_set():
            raise InterruptedError("Cancelled")
        notify("Recovered", "")
        return result
