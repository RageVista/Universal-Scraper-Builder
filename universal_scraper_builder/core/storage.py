"""SQLite site configuration storage; user data kept outside the source tree."""
from contextlib import contextmanager
from pathlib import Path
import json
import sqlite3
from .models import SiteConfig, resolve_preset

class ConfigStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS sites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                start_url TEXT NOT NULL,
                fetch_mode TEXT NOT NULL,
                selectors_json TEXT NOT NULL,
                max_pages INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("CREATE TABLE IF NOT EXISTS workflows (name TEXT PRIMARY KEY, stages_json TEXT NOT NULL)")
            columns = {row[1] for row in db.execute("PRAGMA table_info(sites)")}
            if "record_container" not in columns:
                db.execute("ALTER TABLE sites ADD COLUMN record_container TEXT NOT NULL DEFAULT ''")
            if "preset" not in columns:
                db.execute("ALTER TABLE sites ADD COLUMN preset TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    def save(self, site: SiteConfig) -> int:
        payload = (site.name.strip(), site.start_url, site.fetch_mode,
                   json.dumps(site.selectors), site.max_pages, site.record_container, resolve_preset(site.preset, site.selectors))
        if not payload[0]:
            raise ValueError("Site name is required")
        with self._connect() as db:
            db.execute("""INSERT INTO sites(name,start_url,fetch_mode,selectors_json,max_pages,record_container,preset)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET
                start_url=excluded.start_url, fetch_mode=excluded.fetch_mode,
                selectors_json=excluded.selectors_json, max_pages=excluded.max_pages,
                record_container=excluded.record_container, preset=excluded.preset, updated_at=CURRENT_TIMESTAMP""", payload)
            row = db.execute("SELECT id FROM sites WHERE name=?", (payload[0],)).fetchone()
            return row[0]

    def list_sites(self) -> list[tuple[int, str]]:
        with self._connect() as db:
            return db.execute("SELECT id,name FROM sites ORDER BY name COLLATE NOCASE").fetchall()

    def load(self, site_id: int) -> SiteConfig:
        with self._connect() as db:
            row = db.execute("SELECT id,name,start_url,fetch_mode,selectors_json,max_pages,record_container,preset FROM sites WHERE id=?", (site_id,)).fetchone()
        if row is None:
            raise KeyError(site_id)
        return SiteConfig(name=row[1], start_url=row[2], fetch_mode=row[3], selectors=json.loads(row[4]), max_pages=row[5], id=row[0], record_container=row[6], preset=resolve_preset(row[7], json.loads(row[4])))

    def save_workflow(self, name, stages):
        from dataclasses import asdict
        if not name.strip():
            raise ValueError("Workflow name is required")
        with self._connect() as db:
            db.execute("INSERT INTO workflows VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET stages_json=excluded.stages_json",
                       (name.strip(), json.dumps([asdict(stage) for stage in stages], ensure_ascii=False)))

    def list_workflows(self):
        with self._connect() as db:
            return [row[0] for row in db.execute("SELECT name FROM workflows ORDER BY name COLLATE NOCASE")]

    def load_workflow(self, name):
        from .workflow import Stage
        with self._connect() as db:
            row = db.execute("SELECT stages_json FROM workflows WHERE name=?", (name,)).fetchone()
        if row is None:
            raise KeyError(name)
        stages = []
        for item in json.loads(row[0]):
            item["config"] = SiteConfig(**item["config"])
            stages.append(Stage(**item))
        return stages
