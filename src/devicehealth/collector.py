import json
import os
import subprocess
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime

from .config import HOME, ROOT
from .ingestion import insert
from .schemas import BAT, CORE, DISK, SYSTEM
from .validation import capacity, number, stamp, validate


@contextmanager
def lock(home):
    import msvcrt

    home.mkdir(parents=True, exist_ok=True)
    with (home / "collect.lock").open("a+b") as f:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def normalize(r):
    q = r["quality"]

    def clean(row, keys, prefix=""):
        for k in keys:
            if row.get(k) is None:
                continue
            try:
                number(k, row[k])
                if k in ("design_mwh", "full_mwh", "cycles") and row[k] == 4294967295:
                    raise ValueError
            except ValueError:
                row[k] = None
                q[prefix + k] = "invalid"

    clean(r, set(SYSTEM) - set(CORE))
    for d in r["disks"]:
        clean(d, DISK, d["component"] + ".")
    b = r["battery"]
    clean(b, BAT)
    b["health_pct"], b["degradation_pct"] = capacity(b)
    if b["full_mwh"] and b["design_mwh"] and b["health_pct"] is None:
        q["health_pct"] = "invalid"
    return r


def probe(since):
    cmd = [
        os.path.join(
            os.environ["SystemRoot"], "System32/WindowsPowerShell/v1.0/powershell.exe"
        ),
        "-NoProfile",
        "-NonInteractive",
        "-File",
        str(ROOT / "scripts/probe.ps1"),
    ]
    if since:
        cmd.extend(["-Since", since])
    p = subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        timeout=240,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if p.returncode:
        raise RuntimeError("Windows probe failed")
    return json.loads(p.stdout)


def collect(c, home=HOME, folder=None):
    folder = folder or home / "inbox"
    try:
        with lock(home):
            identity = home / "device.id"
            if not identity.exists():
                identity.write_text(uuid.uuid4().hex, encoding="ascii")
            device = identity.read_text(encoding="ascii").strip()
            since = c.execute(
                """select max(utc) from snapshots where device=? and json_extract(payload,'$.event_start') is not null""",
                (device,),
            ).fetchone()[0]
            r = normalize(probe(since))
            r.update(schema="device.v2", device_id=device)
            now = datetime.now(UTC)
            r = validate(r, now)
            folder.mkdir(exist_ok=True, parents=True)
            path = folder / (
                device + "-" + r["observed_utc"].replace(":", "") + ".json"
            )
            with c:
                c.execute("begin immediate")
                sid = insert(c, r, now)
                if sid:
                    tmp = path.with_suffix(".tmp")
                    with tmp.open("x", encoding="utf8") as f:
                        json.dump(r, f)
                    tmp.rename(path)
                c.execute(
                    "insert into runs(utc,success,detail,snapshot) values(?,1,'collected',?)",
                    (stamp(now), sid),
                )
            return r
    except Exception as exc:
        with c:
            c.execute(
                "insert into runs(utc,success,detail) values(?,0,?)",
                (stamp(datetime.now(UTC)), type(exc).__name__),
            )
        raise
