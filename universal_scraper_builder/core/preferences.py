"""Local application preferences, separate from saved site and workflow data."""
from dataclasses import dataclass, asdict, field, replace
from .appearance import PRESETS, validate_appearance
from .table_layouts import validate_layouts
from pathlib import Path
import json
import os
import tempfile
import math

TABS = ("HTML Inspector", "Selector Builder", "Extraction Preview", "Activity / Errors",
        "Visual Inspector", "Workflow Builder", "Workflow Results", "Browser Navigation",
        "Automatic Website Analysis", "Diagnostics", "Integration / Export", "Settings", "History", "Website Following Process")

@dataclass(frozen=True)
class Preferences:
    remember_window: bool = True
    startup_tab: str = "HTML Inspector"
    fetch_mode: str = "requests"
    max_pages: int = 1
    workers: int = 5
    request_delay: float = 0.5
    export_directory: str = ""
    geometry: str = ""
    appearance_mode: str = "System"
    appearance_colors: dict = field(default_factory=lambda: dict(PRESETS["Dark"]))
    font_size: int = 10
    table_layouts: dict = field(default_factory=dict)

def validate_preferences(data):
    if not isinstance(data, dict) or set(data) - set(asdict(Preferences())):
        raise ValueError("Unknown preference fields")
    p = Preferences(**data)
    if type(p.remember_window) is not bool or p.startup_tab not in TABS:
        raise ValueError("Invalid general preferences")
    if p.fetch_mode not in ("requests", "selenium"):
        raise ValueError("Invalid fetch mode")
    if type(p.max_pages) is not int or not 1 <= p.max_pages <= 100:
        raise ValueError("Page limit must be 1–100")
    if type(p.workers) is not int or not 1 <= p.workers <= 10:
        raise ValueError("Workers must be 1–10")
    if type(p.request_delay) not in (float,int) or not math.isfinite(p.request_delay) or not 0 <= p.request_delay <= 60:
        raise ValueError("Delay must be 0–60 seconds")
    if not isinstance(p.export_directory,str) or len(p.export_directory)>4096 or any(ord(c)<32 for c in p.export_directory):
        raise ValueError("Invalid export directory")
    if p.export_directory and not Path(p.export_directory).is_absolute():
        raise ValueError("Export directory must be absolute")
    if not isinstance(p.geometry,str) or len(p.geometry)>4096 or any(c not in "0123456789abcdef" for c in p.geometry) or len(p.geometry)%2:
        raise ValueError("Invalid window geometry")
    return replace(p, appearance_colors=validate_appearance(p.appearance_mode,p.appearance_colors,p.font_size), table_layouts=validate_layouts(p.table_layouts))

def load_preferences(path):
    """Return (preferences, warning); never silently overwrite a corrupt file."""
    try:
        with Path(path).open("rb") as stream:
            raw=stream.read(65537)
        if len(raw)>65536:
            raise ValueError("Preferences file too large")
        return validate_preferences(json.loads(raw.decode("utf-8"))), ""
    except FileNotFoundError:
        return Preferences(), ""
    except (OSError, ValueError, TypeError, RecursionError, OverflowError) as exc:
        return Preferences(), "Preferences not loaded: " + str(exc)

def save_preferences(path, prefs):
    data=asdict(validate_preferences(asdict(prefs)))
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as stream:
            temporary=Path(stream.name)
            json.dump(data,stream,indent=2,ensure_ascii=False,allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary,path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def export_path(prefs, filename):
    directory=Path(prefs.export_directory) if prefs.export_directory else None
    return str(directory / Path(filename).name) if directory and directory.is_dir() else filename
