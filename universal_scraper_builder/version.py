"""Single source of application release identity; no GUI dependencies."""
APP_NAME = "Universal Scraper Builder"
VERSION = "1.0.0"
RELEASE_STAGE = "rc.1"
MILESTONE = "P10.5"

def version_string():
    return VERSION + ("-"+RELEASE_STAGE if RELEASE_STAGE else "")

def window_title():
    return f"{APP_NAME} — {version_string()} ({MILESTONE})"

def version_line():
    return f"{APP_NAME} {version_string()} ({MILESTONE})"
