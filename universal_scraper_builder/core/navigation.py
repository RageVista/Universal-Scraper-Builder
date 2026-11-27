"""Persistent browser session for bounded click pagination."""
from hashlib import sha256
from time import monotonic, sleep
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

def content_count(driver, marker):
    from selenium.webdriver.common.by import By
    return len(driver.find_elements(By.CSS_SELECTOR, marker))

def wait_for_growth(driver, marker, previous, timeout, cancel=None):
    """Wait for appended records; ignore unrelated changes to the page."""
    deadline = monotonic() + timeout
    while True:
        check_cancel(cancel)
        count = content_count(driver, marker)
        if count > previous:
            return count
        remaining = deadline - monotonic()
        if remaining <= 0:
            return previous
        if cancel is not None:
            cancel.wait(min(0.2, remaining))
        else:
            sleep(min(0.2, remaining))

def click_load_more(driver, selector, cancel=None):
    from selenium.webdriver.common.by import By
    check_cancel(cancel)
    for element in driver.find_elements(By.CSS_SELECTOR, selector):
        if element.is_displayed() and element.is_enabled() and element.get_attribute("aria-disabled") != "true":
            element.click()
            return True
    return False

def navigate_growth(url, mode, marker, selector="", max_actions=5, timeout=15,
                    idle_limit=2, cancel=None, progress=lambda s: None, driver_factory=None):
    """Yield cumulative HTML snapshots only when matching element count grows."""
    url = validate_url(url)
    marker, selector = marker.strip(), selector.strip()
    if mode not in ("load_more", "scroll") or not marker or (mode == "load_more" and not selector):
        raise ValueError("Content marker is required; Load More also requires a click selector")
    if not 1 <= max_actions <= 100 or not 1 <= timeout <= 60 or not 1 <= idle_limit <= 10:
        raise ValueError("Invalid navigation limits")
    check_cancel(cancel)
    if driver_factory is None:
        from selenium import webdriver
        driver_factory = webdriver.Chrome
    driver = driver_factory()
    try:
        driver.set_page_load_timeout(timeout)
        driver.get(url)
        count = wait_for_growth(driver, marker, 0, timeout, cancel)
        if not count:
            raise ValueError("No matching content elements on initial page")
        progress(f"Initial content: {count} matching elements")
        yield FetchedPage(driver.current_url, driver.page_source, None, "selenium")
        idle = 0
        for index in range(max_actions):
            check_cancel(cancel)
            progress(f"Action {index+1}/{max_actions}: {mode}")
            if mode == "load_more":
                if not click_load_more(driver, selector, cancel):
                    progress("No visible enabled Load More button; stopping")
                    break
            else:
                driver.execute_script("window.scrollTo(0, Math.max(document.body.scrollHeight, document.documentElement.scrollHeight));")
            updated = wait_for_growth(driver, marker, count, timeout, cancel)
            if updated <= count:
                idle += 1
                progress(f"No new matching elements ({idle}/{idle_limit})")
                if idle >= idle_limit:
                    progress("No new content; stopping")
                    break
                continue
            idle = 0
            progress(f"Content grew: {count} -> {updated} matching elements")
            count = updated
            yield FetchedPage(driver.current_url, driver.page_source, None, "selenium")
        else:
            progress("Action limit reached")
    finally:
        driver.quit()
