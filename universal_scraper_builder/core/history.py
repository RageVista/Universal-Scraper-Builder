"""Bounded local project history: references and counts only."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from urllib.parse import urlsplit
from pathlib import Path
import math

def domain_only(url):
    try:
        parsed=urlsplit(url)
        if parsed.scheme not in ("http","https"):
            return ""
        return (parsed.hostname or "").lower()[:253]
    except (ValueError,TypeError,AttributeError):
        return ""

def summarize(report):
    stages=report.get("stages",[])
    return sum(len(s.get("records",[])) for s in stages),sum(len(s.get("errors",[])) for s in stages)

class HistoryStore:
    LIMIT=200
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS history (
                kind TEXT NOT NULL, ref TEXT NOT NULL, label TEXT NOT NULL,
                domain TEXT NOT NULL, accessed TEXT NOT NULL, status TEXT NOT NULL,
                records INTEGER, errors INTEGER, duration REAL, pinned INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(kind,ref))""")

    def connect(self):
        db=sqlite3.connect(self.path,timeout=0.2)
        db.row_factory=sqlite3.Row
        return db

    def record(self,kind,ref,label,url="",status="Opened",records=None,errors=None,duration=None):
        if kind not in ("Website","Workflow","Site") or not isinstance(ref,str) or not ref or len(ref)>512:
            raise ValueError("Invalid history reference")
        if status not in ("Opened","Saved","Analysed","Completed","Completed with errors","Stopped","Failed"):
            raise ValueError("Invalid history status")
        if any(v is not None and (type(v)is not int or v<0) for v in (records,errors)):
            raise ValueError("Invalid history count")
        if duration is not None and (type(duration) not in (int,float) or not math.isfinite(duration) or duration<0):
            raise ValueError("Invalid duration")
        domain=domain_only(url)
        if kind=="Website":
            if not domain or ref!=domain:
                raise ValueError("Website history stores only domains")
            label=domain
        accessed=datetime.now(timezone.utc).isoformat(timespec="microseconds")
        with closing(self.connect()) as db, db:
            db.execute("""INSERT INTO history(kind,ref,label,domain,accessed,status,records,errors,duration)
                VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(kind,ref) DO UPDATE SET
                label=excluded.label,domain=excluded.domain,accessed=excluded.accessed,
                status=CASE WHEN excluded.status IN ('Opened','Saved') AND history.records IS NOT NULL THEN history.status ELSE excluded.status END,
                records=CASE WHEN excluded.status IN ('Opened','Saved') THEN history.records ELSE excluded.records END,
                errors=CASE WHEN excluded.status IN ('Opened','Saved') THEN history.errors ELSE excluded.errors END,
                duration=CASE WHEN excluded.status IN ('Opened','Saved') THEN history.duration ELSE excluded.duration END""",
                (kind,ref,str(label)[:256],domain,accessed,status,records,errors,duration))
            db.execute("""DELETE FROM history WHERE pinned=0 AND rowid NOT IN
                (SELECT rowid FROM history WHERE pinned=0 ORDER BY accessed DESC LIMIT ?)""",(self.LIMIT,))

    def rows(self):
        with closing(self.connect()) as db:
            return [dict(r) for r in db.execute("SELECT * FROM history ORDER BY pinned DESC,accessed DESC")]

    def pin(self,kind,ref,value):
        with closing(self.connect()) as db, db:
            if value and db.execute("SELECT COUNT(*) FROM history WHERE pinned=1").fetchone()[0]>=self.LIMIT:
                raise ValueError("Favourite limit reached")
            db.execute("UPDATE history SET pinned=? WHERE kind=? AND ref=?",(int(bool(value)),kind,ref))

    def remove(self,kind,ref):
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM history WHERE kind=? AND ref=?",(kind,ref))

    def clear(self):
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM history")
