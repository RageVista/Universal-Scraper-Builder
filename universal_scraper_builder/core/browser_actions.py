"""Ordered, bounded browser actions. No arbitrary JavaScript or Python input."""
from time import monotonic, sleep
import re
from .fetch import validate_url, FetchedPage
from .navigation import check_cancel, signature

# (selector required, value required)
ACTIONS = {
    "wait_present": (True, False),
    "wait_visible": (True, False),
    "wait_clickable": (True, False),
    "wait_disappears": (True, False),
    "wait_text_contains": (True, True),
    "remember_content": (False, False),
    "wait_content_changed": (False, False),
    "remember_url": (False, False),
    "wait_url_changed": (False, False),
    "delay": (False, True),
    "clear_input": (True, False),
    "enter_text": (True, True),
    "press_enter": (True, False),
    "click": (True, False),
    "capture": (False, False),
}
VARIABLE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")

def resolve_value(value, variables):
    def substitute(match):
        name = match.group(1)
        if name not in variables:
            raise ValueError("Missing variable: " + name)
        return variables[name]
    return VARIABLE.sub(substitute, value)

def prepare_actions(actions, variables):
    if not 1 <= len(actions) <= 100:
        raise ValueError("Configure 1–100 actions")
    result = []
    remembered = set()
    for index, raw in enumerate(actions, 1):
        op = raw.get("action")
        if op not in ACTIONS:
            raise ValueError(f"Step {index}: unknown action")
        selector = raw.get("selector", "").strip()
        value = resolve_value(raw.get("value", ""), variables)
        timeout = raw.get("timeout", 15)
        if type(timeout) is not int or not 1 <= timeout <= 60:
            raise ValueError(f"Step {index}: timeout must be 1–60 seconds")
        need_selector, need_value = ACTIONS[op]
        if need_selector and not selector:
            raise ValueError(f"Step {index}: CSS selector required")
        if need_value and not value:
            raise ValueError(f"Step {index}: value required")
        if op == "delay":
            try:
                seconds = float(value)
                if not 0 <= seconds <= 60:
                    raise ValueError()
            except ValueError:
                raise ValueError(f"Step {index}: delay must be 0–60 seconds")
        if op == "remember_content":
            remembered.add(("content", selector))
        if op == "wait_content_changed" and ("content", selector) not in remembered:
            raise ValueError(f"Step {index}: remember content using the same selector first")
        if op == "remember_url":
            remembered.add(("url", ""))
        if op == "wait_url_changed" and ("url", "") not in remembered:
            raise ValueError(f"Step {index}: remember URL first")
        result.append(dict(action=op, selector=selector, value=value, timeout=timeout))
    return result

def pause(seconds, cancel):
    check_cancel(cancel)
    if cancel is not None:
        cancel.wait(seconds)
    else:
        sleep(seconds)
    check_cancel(cancel)

def wait_until(predicate, timeout, cancel):
    from selenium.common.exceptions import StaleElementReferenceException
    deadline = monotonic() + timeout
    while True:
        check_cancel(cancel)
        try:
            found = predicate()
            if found:
                return found
        except StaleElementReferenceException:
            pass
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError(f"Condition not met within {timeout} seconds")
        pause(min(0.2, remaining), cancel)

def run_actions(url, actions, variables=None, cancel=None, progress=lambda s: None, driver_factory=None):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    url = validate_url(url)
    steps = prepare_actions(actions, variables or {})
    check_cancel(cancel)
    if driver_factory is None:
        from selenium import webdriver
        driver_factory = webdriver.Chrome
    driver = driver_factory()
    try:
        driver.set_page_load_timeout(25)
        driver.get(url)
        memory = {}
        captured = False
        for i, step in enumerate(steps, 1):
            check_cancel(cancel)
            op, selector, value, timeout = (step[k] for k in ("action","selector","value","timeout"))
            progress(f"Step {i}/{len(steps)}: {op} {selector}")
            def elements():
                return driver.find_elements(By.CSS_SELECTOR, selector)
            def visible():
                return [e for e in elements() if e.is_displayed()]
            def clickable():
                return next((e for e in visible() if e.is_enabled() and e.get_attribute("aria-disabled") != "true"), False)
            try:
                if op == "wait_present":
                    wait_until(elements, timeout, cancel)
                elif op == "wait_visible":
                    wait_until(visible, timeout, cancel)
                elif op == "wait_clickable":
                    wait_until(clickable, timeout, cancel)
                elif op == "wait_disappears":
                    wait_until(lambda: not visible(), timeout, cancel)
                elif op == "wait_text_contains":
                    wait_until(lambda: any(value in e.text for e in visible()), timeout, cancel)
                elif op == "remember_content":
                    memory[("content",selector)] = signature(driver, selector)[1]
                elif op == "wait_content_changed":
                    wait_until(lambda: signature(driver, selector)[1] != memory[("content",selector)], timeout, cancel)
                elif op == "remember_url":
                    memory["url"] = driver.current_url
                elif op == "wait_url_changed":
                    wait_until(lambda: driver.current_url != memory["url"], timeout, cancel)
                elif op == "delay":
                    pause(float(value), cancel)
                elif op == "capture":
                    captured = True
                    yield FetchedPage(driver.current_url, driver.page_source, None, "selenium")
                else:
                    element = wait_until(clickable, timeout, cancel)
                    check_cancel(cancel)
                    if op == "clear_input":
                        element.clear()
                    elif op == "enter_text":
                        element.send_keys(value)
                    elif op == "press_enter":
                        element.send_keys(Keys.ENTER)
                    elif op == "click":
                        element.click()
            except InterruptedError:
                raise
            except Exception as exc:
                raise RuntimeError(f"Step {i} ({op}): {type(exc).__name__}: {exc}") from exc
            progress(f"Step {i} completed")
        check_cancel(cancel)
        if not captured or steps[-1]["action"] != "capture":
            yield FetchedPage(driver.current_url, driver.page_source, None, "selenium")
    finally:
        driver.quit()
