import json
from datetime import timedelta

from .config import DEFAULT
from .rules import assess
from .schemas import WINDOWS
from .validation import issues, stamp, timestamp, validate


def save_alerts(c, sid, alerts):
    c.executemany(
        "insert or ignore into alerts values(?,?,?)",
        [(sid, a["rule"], json.dumps(a)) for a in alerts],
    )


def insert(c, r, now):
    r = validate(r, now)
    key = r["device_id"], r["observed_utc"]
    existing = c.execute(
        "select payload from snapshots where device=? and utc=?", key
    ).fetchone()
    if existing:
        if json.loads(existing[0]) != r:
            raise ValueError("Conflicting duplicate")
        return None
    c.execute("insert or ignore into devices values(?)", (key[0],))
    sid = c.execute(
        "insert into snapshots(device,utc,payload) values(?,?,?)",
        (*key, json.dumps(r, sort_keys=True)),
    ).lastrowid
    for d in r.get("disks", []):
        c.execute(
            "insert into disks values(?,?,?)", (sid, d["component"], json.dumps(d))
        )
    c.execute(
        "insert into batteries values(?,?)",
        (
            sid,
            json.dumps(r.get("battery", {"charge_pct": r.get("battery_charge_pct")})),
        ),
    )
    c.executemany(
        "insert into issues values(?,?,?)", [(sid, k, v) for k, v in issues(r).items()]
    )
    for e in r.get("events", []):
        c.execute(
            "insert into events values(?,?,?,?,?,?)",
            (
                sid,
                stamp(timestamp(e["utc"])),
                e["category"],
                e["id"],
                e["level"],
                e["count"],
            ),
        )
    recent = [
        json.loads(x)
        for (x,) in c.execute(
            "select payload from snapshots where device=? and utc<=? order by utc desc limit ?",
            (*key, DEFAULT.consecutive),
        )
    ]
    save_alerts(c, sid, assess(recent[::-1], timestamp(key[1]))[1])
    return sid


def unique_object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return value


def import_folder(c, folder, now):
    added = 0
    with c:
        c.execute("begin immediate")
        for path in sorted(folder.glob("*.json")):
            if path.is_symlink() or path.stat().st_size > 64000000:
                raise ValueError("Unsafe input")
            added += (
                insert(
                    c,
                    json.loads(
                        path.read_text(encoding="utf-8-sig"),
                        object_pairs_hook=unique_object,
                    ),
                    now,
                )
                is not None
            )
    return added


def event_windows(c, device, end):
    # Identical event buckets from overlapping queries contribute only once.
    result = {}
    for hours in WINDOWS:
        start = stamp(end - timedelta(hours=hours))
        result[hours] = dict(
            c.execute(
                """select category,sum(total) from
   (select category,utc_e,event_id,level,max(n) total from
   (select category,e.utc utc_e,event_id,level,n from events e join snapshots s on s.id=e.snapshot
   where s.device=? and e.utc>? and e.utc<=? and s.utc<=?)
   group by category,utc_e,event_id,level) group by category""",
                (device, start, stamp(end), stamp(end)),
            )
        )
    return result
