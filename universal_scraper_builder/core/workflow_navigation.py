"""Per-stage navigation configuration shared by GUI and standalone workflow."""
from pathlib import Path
from .navigation import navigate_pages, navigate_growth, check_cancel
from .browser_actions import run_actions, prepare_actions
from .browser_sessions import BrowserSession, profile_path
from .fetch import FetchedPage

NAVIGATION_MODES = ("url", "single", "next", "load_more", "scroll", "actions")

def validate_navigation(stage):
    n = stage.navigation
    if not isinstance(n, dict):
        raise ValueError("Navigation must be a dictionary")
    mode = n.get("mode", "url")
    if mode not in NAVIGATION_MODES:
        raise ValueError("Unknown navigation mode")
    browser = mode in ("next", "load_more", "scroll", "actions")
    if (browser or n.get("persistent") or n.get("manual") or n.get("auth_marker")) and stage.config.fetch_mode != "selenium":
        raise ValueError("Browser navigation and sessions require Selenium fetch mode")
    if mode == "url" and (n.get("persistent") or n.get("manual") or n.get("auth_marker")):
        raise ValueError("Choose Single page or a browser navigation mode to use session settings")
    if mode in ("next", "load_more") and not n.get("selector", "").strip():
        raise ValueError("Click selector required")
    if mode in ("load_more", "scroll") and not n.get("marker", "").strip():
        raise ValueError("Content marker required")
    for key, default, low, high in [("timeout",15,1,60),("max_actions",5,1,100),("idle_limit",2,1,10),("auth_timeout",300,15,1800)]:
        v = n.get(key, default)
        if type(v) is not int or not low <= v <= high:
            raise ValueError(f"{key} must be {low}–{high}")
    if n.get("persistent"):
        profile_path(Path.home()/".universal_scraper_builder"/"browser_profiles", stage.config.start_url, n.get("profile","Default"))
    if mode == "actions":
        prepare_actions(n.get("steps", []), n.get("variables", {}))

def stage_browser_pages(stage, url, cancel, progress, resume=None, waiting=lambda b: None):
    n = stage.navigation
    mode = n.get("mode","url")
    session = BrowserSession(Path.home()/".universal_scraper_builder"/"browser_profiles", url,
        name=n.get("profile","Default"), persistent=n.get("persistent",False),
        manual=n.get("manual",False), resume=resume, cancel=cancel, progress=progress,
        waiting=waiting, auth_timeout=n.get("auth_timeout",300),
        authenticated_selector=n.get("auth_marker",""))
    kwargs = dict(cancel=cancel, progress=progress, driver_factory=session.create)
    timeout = n.get("timeout",15)
    if mode == "next":
        yield from navigate_pages(url,n.get("selector",""),stage.config.max_pages,n.get("marker",""),timeout,**kwargs)
    elif mode in ("load_more","scroll"):
        # Snapshots are cumulative: extract only the last successful snapshot.
        last = None
        for page in navigate_growth(url,mode,n.get("marker",""),n.get("selector",""),n.get("max_actions",5),timeout,n.get("idle_limit",2),**kwargs):
            last = page
        check_cancel(cancel)
        if last is not None:
            yield last
    elif mode == "actions":
        yield from run_actions(url,n.get("steps",[]),n.get("variables",{}),**kwargs)
    elif mode == "single":
        driver = session.create()
        try:
            driver.set_page_load_timeout(timeout)
            driver.get(url)
            check_cancel(cancel)
            yield FetchedPage(driver.current_url,driver.page_source,None,"selenium")
        finally:
            driver.quit()
    else:
        raise ValueError("Not a browser navigation mode")
