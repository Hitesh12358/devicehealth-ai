import itertools
from datetime import timedelta
from statistics import fmean, pstdev

from .config import DEFAULT
from .schemas import BAT, DISK
from .validation import timestamp


def series(points, counter=False):
    if len(points) < 2:
        return {"status": "insufficient_history"}
    values = [v for t, v in points]
    hours = (points[-1][0] - points[0][0]).total_seconds() / 3600
    if hours <= 0:
        return {"status": "insufficient_history"}
    reset = counter and any(b < a for a, b in itertools.pairwise(values))
    delta = None if reset else values[-1] - values[0]
    return {
        "status": "counter_reset" if reset else "ok",
        "samples": len(values),
        "mean": fmean(values),
        "maximum": max(values),
        "std": pstdev(values),
        "delta": delta,
        "per_hour": None if reset else delta / hours,
    }


def features(rows, end, hours=24, policy=DEFAULT):
    start = end - timedelta(hours=hours)
    samples = sorted(
        [
            (timestamp(r["observed_utc"]), r)
            for r in rows
            if start < timestamp(r["observed_utc"]) <= end
        ],
        key=lambda x: x[0],
    )
    if len({r["device_id"] for _, r in samples}) > 1:
        raise ValueError("Mixed devices")
    if not samples:
        return {"status": "insufficient_history"}
    result = {"uptime_sec": samples[-1][1].get("uptime_sec")}
    events = {}
    for _, r in samples:
        for e in r.get("events", []):
            t = timestamp(e["utc"])
            if start < t <= end:
                k = t, e["category"], e["id"], e["level"]
                events[k] = max(events.get(k, 0), e["count"])
    critical = [k[0] for k in events if k[3] == 1]
    result["seconds_since_critical"] = (
        (end - max(critical)).total_seconds() if critical else None
    )
    # Only publish exposure-normalised rates for covered event intervals.
    cursor = samples[-1][0]
    for t, r in reversed(samples):
        if r.get("event_start") and t >= cursor:
            cursor = min(cursor, timestamp(r["event_start"]))
    covered = cursor <= start and samples[-1][0] == end
    result["events_per_hour"] = sum(events.values()) / hours if covered else None
    result["unexpected_shutdowns"] = (
        sum(v for k, v in events.items() if k[1] == "shutdown") if covered else None
    )
    errors = [(k, v) for k, v in events.items() if k[3] in (1, 2)]
    midpoint = start + (end - start) / 2
    result["error_count_change"] = (
        sum(v if k[0] > midpoint else -v for k, v in errors) if covered else None
    )
    result["observed_restarts"] = (
        sum(
            bool(
                a.get("boot_utc")
                and b.get("boot_utc")
                and a["boot_utc"] != b["boot_utc"]
            )
            for (_, a), (_, b) in itertools.pairwise(samples)
        )
        if sum(bool(r.get("boot_utc")) for _, r in samples) > 1
        else None
    )
    elapsed = (samples[-1][0] - samples[0][0]).total_seconds() / 3600
    result["restarts_per_hour"] = (
        result["observed_restarts"] / elapsed
        if elapsed and result["observed_restarts"] is not None
        else None
    )
    # Use the newest contiguous segment only. No interpolation across sleep or boot.
    segment = []
    for t, r in reversed(samples):
        if segment and (
            segment[-1][0] - t > timedelta(minutes=20)
            or segment[-1][1].get("boot_utc") != r.get("boot_utc")
        ):
            break
        segment.append((t, r))
    segment.reverse()
    result["status"] = "ok" if len(segment) > 1 else "insufficient_history"

    def metric(k, get, counter=False):
        points = []
        for t, r in segment:
            v = get(r)
            if v is None:
                points = []
            else:
                points.append((t, v))
        result[k] = series(points, counter)

    for k in (
        "cpu_pct",
        "memory_pct",
        "available_bytes",
        "used_bytes",
        "free_disk_bytes",
        "used_disk_bytes",
        "network_errors",
    ):
        metric(k, lambda r, k=k: r.get(k), k == "network_errors")
    for k in ("cpu_pct", "memory_pct"):
        tail = segment[-policy.consecutive :]
        result["sustained_" + k] = (
            all(r[k] >= getattr(policy, k) for t, r in tail)
            if len(tail) == policy.consecutive
            and all(
                (b[0] - a[0]) >= timedelta(minutes=10)
                for a, b in itertools.pairwise(tail)
            )
            else None
        )
    for k in BAT:
        metric(k, lambda r, k=k: r.get("battery", {}).get(k), k == "cycles")
    for d in segment[-1][1].get("disks", []):
        component = d["component"]
        for k in DISK:
            metric(
                component + "." + k,
                lambda r, k=k, component=component: next(
                    (x[k] for x in r.get("disks", []) if x["component"] == component),
                    None,
                ),
                k.endswith(("errors", "uncorrected", "hours")),
            )
    return result
