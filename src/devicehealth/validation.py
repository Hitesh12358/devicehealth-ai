import math
import re
from datetime import UTC, datetime

from .schemas import BAT, CATEGORIES, CORE, DISK, OLD, STATES, SYSTEM


def require(ok):
    if not ok:
        raise ValueError("Rejected telemetry contract")


def timestamp(s):
    require(
        isinstance(s, str)
        and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", s)
    )
    return datetime.fromisoformat(s)


def stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def number(k, v):
    require(type(v) in (float, int) and abs(v) < 2**63 and math.isfinite(v))
    if k.endswith("_pct"):
        require(0 <= v <= 100)
    elif k.endswith("_c"):
        require(-100 <= v <= 200)
    elif k in ("ac", "charging", "restart_pending"):
        require(v in (0, 1))
    else:
        require(v >= 0)
    if k.endswith(("_bytes", "_errors", "_uncorrected", "_mwh", "_count")) or k in (
        "cores",
        "cycles",
        "power_hours",
    ):
        require(int(v) == v)


def measurements(row, keys, extra=()):
    require(isinstance(row, dict) and set(row) == set(keys) | set(extra))
    for k in keys:
        if row[k] is not None:
            number(k, row[k])


def capacity(b):
    d, f = b["design_mwh"], b["full_mwh"]
    if d and f and 0 < f <= d:
        h = round(100 * f / d, 2)
        return h, round(100 - h, 2)
    return None, None


def validate(r, now):
    require(
        isinstance(r, dict)
        and isinstance(r.get("device_id"), str)
        and re.fullmatch("[0-9a-f]{32}", r["device_id"])
    )
    # DH1 demo uses three reserved repeated-digit IDs.
    require(r["device_id"] not in {digit * 32 for digit in "123"})
    t = timestamp(r.get("observed_utc"))
    require(t <= now)
    r = dict(r, observed_utc=stamp(t))
    base = ["schema", "observed_utc", "device_id"]
    if r.get("schema") == "device.v1":
        measurements(r, CORE + OLD, base)
        require(all(r[k] is not None for k in CORE))
        return r
    require(r.get("schema") == "device.v2")
    measurements(
        r,
        SYSTEM,
        base
        + [
            "boot_utc",
            "version",
            "build",
            "disks",
            "battery",
            "adapters",
            "quality",
            "events",
            "event_start",
        ],
    )
    require(all(r[k] is not None for k in CORE))
    for k in ("boot_utc", "event_start"):
        if r[k] is not None:
            require(timestamp(r[k]) <= t)
    for k in ("version", "build"):
        require(
            isinstance(r[k], str) and re.fullmatch(r"\d{1,6}(?:\.\d{1,6}){0,3}", r[k])
        )
    require(
        isinstance(r["adapters"], list)
        and all(type(i) == int and 0 <= i <= 7 for i in r["adapters"])
    )
    measurements(r["battery"], BAT)
    b = r["battery"]
    require((b["health_pct"], b["degradation_pct"]) == capacity(b))
    require(isinstance(r["disks"], list))
    seen = set()
    allowed = set(
        SYSTEM + BAT + ["battery", "disks", "network", "events", "adapters", "boot_utc"]
    )
    for d in r["disks"]:
        measurements(d, DISK, ["component", "media", "health", "operational"])
        c = d["component"]
        require(
            isinstance(c, str) and re.fullmatch("disk[0-9]{1,5}", c) and c not in seen
        )
        seen.add(c)
        allowed.update(c + "." + k for k in DISK + ["media", "health", "operational"])
        for k in ("media", "health", "operational"):
            require(d[k] is None or type(d[k]) == int and 0 <= d[k] <= 65535)
    require(
        isinstance(r["quality"], dict)
        and set(r["quality"]) <= allowed
        and all(v in STATES for v in r["quality"].values())
    )
    for total, free, used in (
        ("visible_bytes", "available_bytes", "used_bytes"),
        ("total_disk_bytes", "free_disk_bytes", "used_disk_bytes"),
    ):
        if all(r[k] is not None for k in (total, free, used)):
            require(r[total] > 0 and r[free] + r[used] == r[total])
    events = r["events"]
    require(isinstance(events, list) and (r["event_start"] or not events))
    for e in events:
        require(
            isinstance(e, dict)
            and set(e) == {"utc", "category", "id", "level", "count"}
        )
        require(
            e["category"] in CATEGORIES
            and timestamp(r["event_start"]) < timestamp(e["utc"]) <= t
        )
        for k, m in (("id", 65535), ("level", 5), ("count", 2**31)):
            require(type(e[k]) == int and 0 <= e[k] <= m)
        require(e["count"] > 0)
    return r


def issues(r):
    q = r.get("quality", {}).copy()

    def inspect(row, keys, prefix="", group=""):
        for k in keys:
            name = prefix + k
            if row[k] is None:
                q.setdefault(name, q.get(group, "missing"))
            elif row[k] == 0 and k in DISK + ["cycles", "full_mwh", "design_mwh"]:
                q.setdefault(name, "reported_zero")

    if r["schema"] == "device.v1":
        inspect(r, OLD)
    else:
        if r["event_start"] is None:
            q.setdefault("events", "missing")
        if not r["disks"]:
            q.setdefault("disks", "unsupported")
        if not r["adapters"]:
            q.setdefault("adapters", "missing")
        inspect(r, SYSTEM + ["boot_utc"])
        inspect(r["battery"], BAT, group="battery")
        for d in r["disks"]:
            inspect(d, DISK + ["media", "health", "operational"], d["component"] + ".")
    return q
