from datetime import timedelta

from .schemas import CORE
from .validation import timestamp


def readiness(rows):
    if len({r["device_id"] for r in rows}) > 1:
        raise ValueError("Mixed devices")
    rows = sorted(rows, key=lambda r: timestamp(r["observed_utc"]))
    times = [timestamp(r["observed_utc"]) for r in rows]
    cutoff = times[-1] - timedelta(days=1) if rows else None
    slots = {
        int(t.timestamp()) // 900: t
        for t, r in zip(times, rows)
        if cutoff - timedelta(days=28) <= t < cutoff
        and all(r.get(k) is not None for k in CORE)
    }
    n = len(slots)
    span = (
        (max(slots.values()) - min(slots.values())).total_seconds() / 86400 if n else 0
    )
    complete = round(
        100
        * sum(r.get(k) is not None for r in rows for k in CORE)
        / (3 * max(len(rows), 1)),
        2,
    )
    return {
        "observations": len(rows),
        "eligible_slots": n,
        "minimum_slots": 200,
        "minimum_days": 7,
        "eligible_days": round(span, 5),
        "history_days": round((times[-1] - times[0]).total_seconds() / 86400, 5)
        if times
        else 0,
        "remaining_slots": max(0, 200 - n),
        "remaining_days": max(0, 7 - span),
        "core_complete_pct": complete,
        "missing_pct": 100 - complete,
        "progress": int(100 * min(1, n / 200, span / 7)),
        "eligible": n >= 200 and span >= 7,
    }
