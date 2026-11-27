"""Local Chrome profiles and explicit user-controlled authentication pause."""
from pathlib import Path
from urllib.parse import urlparse
from hashlib import sha256
from threading import Lock
from time import monotonic
import re
import shutil
from .fetch import validate_url
from .navigation import check_cancel

_LOCK = Lock()
_ACTIVE = set()

def profile_path(root, url, name):
    host = urlparse(validate_url(url)).hostname.lower()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name):
        raise ValueError("Profile name must contain 1–40 letters, digits, underscores or hyphens")
    # Hash avoids collisions and unsafe filesystem names.
    domain = sha256(host.encode()).hexdigest()
    return Path(root).expanduser().resolve() / domain / ("profile-" + name.lower())

def clear_profile(root, url, name):
    path = profile_path(root, url, name)
    with _LOCK:
        if path in _ACTIVE:
            raise RuntimeError("Close the active browser before clearing this profile")
        if path.exists():
            shutil.rmtree(path)

class BrowserSession:
    def __init__(self, root, url, name="Default", persistent=False, manual=False,
                 resume=None, cancel=None, progress=lambda s: None, waiting=lambda b: None,
                 auth_timeout=300, authenticated_selector="", driver_factory=None):
        self.path = profile_path(root, url, name) if persistent else None
        self.manual, self.resume, self.cancel = manual, resume, cancel
        self.progress, self.waiting = progress, waiting
        self.auth_timeout, self.authenticated_selector = auth_timeout, authenticated_selector.strip()
        self.driver_factory = driver_factory

    def create(self):
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        check_cancel(self.cancel)
        if self.manual and self.resume is None:
            raise ValueError("Manual authentication requires a Resume control")
        if self.path is not None:
            with _LOCK:
                if self.path in _ACTIVE:
                    raise RuntimeError("This browser profile is already in use")
                _ACTIVE.add(self.path)
        driver = None
        try:
            options = Options()
            if self.path is not None:
                self.path.mkdir(parents=True, exist_ok=True)
                options.add_argument("--user-data-dir=" + str(self.path))
            factory = self.driver_factory or webdriver.Chrome
            driver = factory(options=options)
            return SessionDriver(driver, self)
        except BaseException:
            if driver is not None:
                driver.quit()
            self.release()
            raise

    def release(self):
        if self.path is not None:
            with _LOCK:
                _ACTIVE.discard(self.path)

    def after_load(self, driver):
        from selenium.webdriver.common.by import By
        from .browser_actions import wait_until
        check_cancel(self.cancel)
        if self.manual:
            self.resume.clear()
            self.progress("Manual authentication: use Chrome to sign in, then click Resume in the application.")
            self.waiting(True)
            try:
                deadline = monotonic() + self.auth_timeout
                while True:
                    check_cancel(self.cancel)
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise TimeoutError("Manual authentication timed out")
                    if self.resume.wait(min(0.2, remaining)):
                        check_cancel(self.cancel)
                        break
            finally:
                self.waiting(False)
            self.progress("Manual authentication resumed")
        if self.authenticated_selector:
            try:
                wait_until(lambda: any(e.is_displayed() for e in driver.find_elements(By.CSS_SELECTOR,self.authenticated_selector)), 10, self.cancel)
            except TimeoutError as exc:
                raise RuntimeError("Authenticated-content marker not found; session may be expired or login incomplete") from exc
            self.progress("Authenticated-content marker found")

class SessionDriver:
    """Wrap the first navigation only; existing navigation engines own cleanup."""
    def __init__(self, driver, session):
        self.driver, self.session = driver, session
        self.first = True
        self.closed = False
    def __getattr__(self, name):
        return getattr(self.driver, name)
    def get(self, url):
        self.driver.get(url)
        if self.first:
            self.first = False
            self.session.after_load(self.driver)
    def quit(self):
        if not self.closed:
            self.closed = True
            try:
                self.driver.quit()
            finally:
                self.session.release()
