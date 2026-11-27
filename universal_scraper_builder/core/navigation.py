"""Persistent browser session for bounded click pagination."""
from hashlib import sha256
from time import monotonic
from .fetch import validate_url, FetchedPage

def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise InterruptedError("Cancelled")

def signature(driver, marker):
    if marker:
        from selenium.webdriver.common.by import By
        content = "\n".join(e.get_attribute("outerHTML") or "" for e in driver.find_elements(By.CSS_SELECTOR, marker))
    else:
        content = driver.page_source
    return driver.current_url, sha256(content.encode("utf-8")).hexdigest()

def click_element(driver, selector, marker="", timeout=15, cancel=None):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.common.exceptions import StaleElementReferenceException
    check_cancel(cancel)
    before = signature(driver, marker)
    def find(d):
        check_cancel(cancel)
        for element in d.find_elements(By.CSS_SELECTOR, selector):
            if element.is_displayed() and element.is_enabled() and element.get_attribute("aria-disabled") != "true":
                return element
        return False
    from selenium.common.exceptions import TimeoutException
    try:
        element = WebDriverWait(driver, timeout, poll_frequency=0.2, ignored_exceptions=(StaleElementReferenceException,)).until(find)
    except TimeoutException:
        return False
    check_cancel(cancel)
    element.click()
    def changed(d):
        check_cancel(cancel)
        return signature(d, marker) != before and d.execute_script("return document.readyState") == "complete"
    WebDriverWait(driver, timeout, poll_frequency=0.2, ignored_exceptions=(StaleElementReferenceException,)).until(changed)
    return True

def navigate_pages(url, selector, max_pages=3, marker="", timeout=15, cancel=None, progress=lambda s: None, driver_factory=None):
    """Yield snapshots, including initial page; never click beyond page limit."""
    url = validate_url(url)
    if not selector.strip() or not 1 <= max_pages <= 100 or not 1 <= timeout <= 60:
        raise ValueError("Enter a CSS selector, page limit 1–100 and timeout 1–60")
    check_cancel(cancel)
    if driver_factory is None:
        from selenium import webdriver
        driver_factory = webdriver.Chrome
    driver = driver_factory()
    try:
        driver.set_page_load_timeout(timeout)
        driver.get(url)
        seen = set()
        for index in range(max_pages):
            check_cancel(cancel)
            key = signature(driver, marker)
            if key in seen:
                progress("Repeated page detected; stopping")
                break
            seen.add(key)
            progress(f"Page {index+1}/{max_pages}: {driver.current_url}")
            yield FetchedPage(driver.current_url, driver.page_source, None, "selenium")
            if index+1 == max_pages:
                progress("Page limit reached")
                break
            if not click_element(driver, selector, marker, timeout, cancel):
                progress("No visible enabled matching button; stopping")
                break
    finally:
        driver.quit()
