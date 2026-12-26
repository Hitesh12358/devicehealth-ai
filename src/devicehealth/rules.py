import itertools

from .config import DEFAULT
from .readiness import readiness
from .validation import stamp, timestamp


def assess(rows, now, p=DEFAULT):
    if not rows:
        return "INSUFFICIENT_DATA", []
    last = rows[-1]
    age = (now - timestamp(last["observed_utc"])).total_seconds() / 60
    alerts = []

    def add(rule, values, threshold, duration, action):
        alerts.append(
            {
                "rule": rule,
                "values": values,
                "threshold": threshold,
                "minutes": round(duration, 2),
                "utc": stamp(now),
                "recommendation": action,
            }
        )

    if age > p.stale_minutes:
        add(
            "stale",
            round(age, 1),
            p.stale_minutes,
            age,
            "Check power and task history.",
        )
        return "STALE", alerts
    if last["system_free_pct"] < p.free_pct:
        add(
            "system_free_pct",
            last["system_free_pct"],
            p.free_pct,
            0,
            "Review disk capacity with IT.",
        )
    tail = rows[-p.consecutive :]
    gaps = [
        (timestamp(b["observed_utc"]) - timestamp(a["observed_utc"])).total_seconds()
        / 60
        for a, b in itertools.pairwise(tail)
    ]
    high = False
    for key in ("cpu_pct", "memory_pct"):
        limit = getattr(p, key)
        high |= last[key] >= limit
        if (
            len(tail) == p.consecutive
            and all(10 <= g <= 20 for g in gaps)
            and len({r.get("boot_utc") for r in tail}) == 1
            and min(r[key] for r in tail) >= limit
        ):
            add(
                key,
                [r[key] for r in tail],
                limit,
                sum(gaps),
                "Check sustained workload and resource demand.",
            )
    if alerts:
        return "REVIEW", alerts
    if high:
        return "MONITOR", []
    return ("NORMAL" if readiness(rows)["eligible"] else "LEARNING"), []
