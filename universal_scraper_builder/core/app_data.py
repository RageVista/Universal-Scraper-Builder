"""Stable application data paths and non-destructive local snapshots."""
from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone
import os
import shutil
import sqlite3
import tempfile
import uuid

DATA_NAME = "Universal Scraper Builder"
DATABASES = ("sites.sqlite3", "history.sqlite3")
LEGACY_NAMES = ("python", "pythonw", "python3", "main", "main.py", "UniversalScraperBuilder")

def default_data_directory(base):
    if not base or not Path(base).is_absolute():
        raise ValueError("Application data base must be an absolute path.")
    return Path(base).resolve() / DATA_NAME

def explicit_directory(value):
    path=Path(value)
    if not path.is_absolute():
        raise ValueError("Data directory must be an absolute path.")
    return path.resolve()

def has_data(path):
    path=Path(path)
    return any((path/name).is_file() for name in (*DATABASES,"preferences.json")) or any((path/"workflow_templates").glob("*.json"))

def legacy_candidates(target, current):
    target=Path(target).resolve()
    current=Path(current).resolve()
    candidates=[current]+[base/name for base in dict.fromkeys((target.parent,current.parent)) for name in LEGACY_NAMES]
    return list(dict.fromkeys(p.resolve() for p in candidates if p.resolve()!=target and has_data(p)))

def snapshot_data(source,destination):
    """Copy known user data into a previously nonexistent directory; never merge."""
    source=Path(source).resolve()
    destination=Path(destination).resolve()
    if destination==source or source in destination.parents:
        raise ValueError("Choose a destination outside the source data directory.")
    if destination.exists():
        raise FileExistsError("Destination already exists; existing data will not be overwritten.")
    if not has_data(source):
        raise ValueError("No application data found in the selected directory.")
    destination.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix=".usb-data-",dir=destination.parent))
    try:
        for name in DATABASES:
            path=source/name
            if path.is_file() and not path.is_symlink():
                with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)) as src:
                    with closing(sqlite3.connect(temp/name)) as dst:
                        src.backup(dst)
                        if dst.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                            raise ValueError("Database integrity check failed: "+name)
        path=source/"preferences.json"
        if path.is_file() and not path.is_symlink():
            shutil.copy2(path,temp/path.name)
        templates=source/"workflow_templates"
        if templates.is_dir() and not templates.is_symlink():
            for path in templates.glob("*.json"):
                if path.is_file() and not path.is_symlink():
                    (temp/templates.name).mkdir(exist_ok=True)
                    shutil.copy2(path,temp/templates.name/path.name)
        if not has_data(temp):
            raise ValueError("No supported regular data files to copy.")
        # Claim the destination exclusively; move contents only into our new directory.
        destination.mkdir(exist_ok=False)
        try:
            for child in temp.iterdir():
                child.rename(destination/child.name)
        except Exception:
            shutil.rmtree(destination)
            raise
        return destination
    finally:
        shutil.rmtree(temp,ignore_errors=True)

def backup_data(source,parent):
    stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return snapshot_data(source,Path(parent)/("USB-backup-"+stamp+"-"+uuid.uuid4().hex[:8]))
