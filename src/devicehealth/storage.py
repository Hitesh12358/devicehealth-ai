import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .config import DB

DDL = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS migrations(version INTEGER PRIMARY KEY, applied TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS devices(device TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY,device TEXT REFERENCES devices NOT NULL,utc TEXT NOT NULL,payload TEXT NOT NULL CHECK(json_valid(payload)), UNIQUE(device,utc));
CREATE TABLE IF NOT EXISTS disks(snapshot INTEGER REFERENCES snapshots,component TEXT,measurement TEXT NOT NULL,PRIMARY KEY(snapshot,component));
CREATE TABLE IF NOT EXISTS batteries(snapshot INTEGER PRIMARY KEY REFERENCES snapshots,measurement TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(snapshot INTEGER REFERENCES snapshots,utc TEXT,category TEXT,event_id INTEGER,level INTEGER,n INTEGER,PRIMARY KEY(snapshot,utc,category,event_id,level));
CREATE INDEX IF NOT EXISTS event_time ON events(utc);
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY,utc TEXT NOT NULL,success INTEGER CHECK(success IN (0,1)),detail TEXT,snapshot INTEGER REFERENCES snapshots);
CREATE TABLE IF NOT EXISTS issues(snapshot INTEGER REFERENCES snapshots,field TEXT,state TEXT,PRIMARY KEY(snapshot,field));
CREATE TABLE IF NOT EXISTS alerts(snapshot INTEGER REFERENCES snapshots,rule TEXT,evidence TEXT,PRIMARY KEY(snapshot,rule));
INSERT OR IGNORE INTO migrations(version) VALUES(1);
PRAGMA user_version=1;
COMMIT;
"""


def connect(path=DB):
    path.parent.mkdir(exist_ok=True, parents=True)
    c = sqlite3.connect(path, timeout=15)
    c.execute("PRAGMA foreign_keys=ON")
    version = c.execute("pragma user_version").fetchone()[0]
    if version not in (0, 1):
        c.close()
        raise ValueError("Unknown schema")
    c.execute("pragma journal_mode=WAL")
    if not version:
        c.executescript(DDL)
    return c


def integrity(c):
    return (
        c.execute("pragma integrity_check").fetchall() == [("ok",)]
        and not c.execute("pragma foreign_key_check").fetchall()
    )


def copy_database(source, target):
    source, target = Path(source), Path(target)
    with closing(
        sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
    ) as src:
        if not integrity(src) or src.execute(
            "select max(version) from migrations"
        ).fetchone() != (1,):
            raise ValueError("Invalid backup")
        target.parent.mkdir(exist_ok=True, parents=True)
        target.touch(exist_ok=False)
        with closing(sqlite3.connect(target)) as dest:
            src.backup(dest)
            if not integrity(dest):
                raise ValueError("Copy failed integrity check")


def history(c, device):
    return [
        json.loads(r)
        for (r,) in c.execute(
            "select payload from snapshots where device=? order by utc", (device,)
        )
    ]


def missing_rates(c):
    # Schema-specific denominators keep legacy records out of new metrics.
    from collections import Counter

    from .schemas import BAT, DISK, OLD, SYSTEM

    total, absent = Counter(), Counter()

    def add(row, keys, prefix=""):
        for key in keys:
            total[prefix + key] += 1
            if row[key] is None:
                absent[prefix + key] += 1

    for (payload,) in c.execute("select payload from snapshots"):
        row = json.loads(payload)
        if row["schema"] == "device.v1":
            add(row, OLD)
        else:
            add(row, SYSTEM + ["boot_utc"])
            add(row["battery"], BAT)
            for d in row["disks"]:
                add(d, DISK + ["media", "health", "operational"], d["component"] + ".")
    return {key: round(100 * n / total[key], 2) for key, n in absent.items()}


def summary(c):
    n, first, last, days = c.execute(
        "select count(*),min(utc),max(utc),julianday(max(utc))-julianday(min(utc)) from snapshots"
    ).fetchone()
    runs, rate, latest = c.execute(
        "select count(*),avg(success)*100,max(case when success then utc end) from runs"
    ).fetchone()
    return {
        "devices": c.execute("select count(*) from devices").fetchone()[0],
        "observations": n,
        "earliest": first,
        "latest": last,
        "coverage_days": days,
        "bytes": c.execute(
            "select page_count*page_size from pragma_page_count,pragma_page_size"
        ).fetchone()[0],
        "integrity": integrity(c),
        "runs": runs,
        "success_pct": rate,
        "last_success": latest,
        "issues": dict(c.execute("select state,count(*) from issues group by state")),
        "missing_pct": missing_rates(c),
    }
