"""Local device health pilot. No network calls and no FD001 dependencies."""

import argparse
import csv
import html
import json
import math
import os
import random
import re
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

CORE = ["cpu_pct", "memory_pct", "system_free_pct"]
OPTIONAL = ["battery_charge_pct", "disk_temp_c", "disk_wear_pct"]
FIELDS = ["schema", "device_id", "observed_utc"] + CORE + OPTIONAL


def parse_time(s):
    if not isinstance(s, str) or not s.endswith("Z"):
        raise ValueError("UTC timestamp required")
    return datetime.fromisoformat(s)


def validate(r, now):
    if not isinstance(r, dict) or set(r) != set(FIELDS) or r["schema"] != "device.v1":
        raise ValueError("Unexpected fields or version")
    if not re.fullmatch("[a-f0-9]{32}", str(r["device_id"])) or not isinstance(
        r["device_id"], str
    ):
        raise ValueError("Invalid ID")
    t = parse_time(r["observed_utc"])
    if t > now + timedelta(minutes=5):
        raise ValueError("Future timestamp")
    r["observed_utc"] = t.isoformat().replace("+00:00", "Z")
    for k in CORE + OPTIONAL:
        v = r[k]
        if k in OPTIONAL and v is None:
            continue
        if (
            type(v) not in (float, int)
            or not math.isfinite(v)
            or not 0 <= v <= (150 if k == "disk_temp_c" else 100)
        ):
            raise ValueError("Invalid " + k)
    return r


def demo(now):
    rng = random.Random(7)
    for i in range(3):
        for n in range(801):
            t = now - timedelta(minutes=15 * (800 - n))
            cpu, ram, free = (
                rng.uniform(8, 56),
                rng.uniform(35, 67),
                46 + math.sin(n / 36),
            )
            if i == 0 and n == 800:
                cpu, ram, free = 32, 51, 46
            if i == 1 and n >= 798:
                cpu, ram, free = 97, 96, 4
            if i == 2 and n >= 790:
                continue
            yield dict(
                zip(
                    FIELDS,
                    [
                        "device.v1",
                        str(i + 1) * 32,
                        t.isoformat().replace("+00:00", "Z"),
                        round(cpu, 2),
                        round(ram, 2),
                        round(free, 2),
                        None if i == 0 else 75,
                        39,
                        11,
                    ],
                )
            )


def group(records, now):
    grouped = defaultdict(dict)
    for raw in records:
        r = validate(raw, now)
        t = parse_time(r["observed_utc"])
        d = grouped[r["device_id"]]
        if t in d and d[t] != r:
            raise ValueError("Conflicting duplicate observation")
        d[t] = r
    return [[d[t] for t in sorted(d)] for _, d in sorted(grouped.items())]


def vector(r):
    return [r[k] for k in CORE]


def assess(rows, now):
    last = rows[-1]

    def time(r):
        return parse_time(r["observed_utc"])

    reasons = []
    score = None
    model = "Learning baseline"
    if now - time(last) > timedelta(minutes=45):
        return "Stale", "Check reporting interval", None, "Skipped"
    if last["system_free_pct"] < 10:
        reasons.append("Low system drive space")
    if len(rows) >= 3 and all(
        timedelta(minutes=10) <= time(b) - time(a) <= timedelta(minutes=20)
        for a, b in zip(rows[-3:-1], rows[-2:])
    ):
        for k, label in [("memory_pct", "Memory"), ("cpu_pct", "CPU")]:
            if min(r[k] for r in rows[-3:]) >= 90:
                reasons.append(label + " high at three samples")
    # One observation per quarter hour. Keep the last 24 hours out of training.
    cutoff = time(last) - timedelta(days=1)
    slots = {
        int(time(r).timestamp()) // 900: r
        for r in rows[:-1]
        if cutoff - timedelta(days=28) <= time(r) < cutoff
    }
    baseline = list(slots.values())
    if len(baseline) >= 200 and time(baseline[-1]) - time(baseline[0]) >= timedelta(
        days=7
    ):
        from sklearn.ensemble import IsolationForest

        fit = IsolationForest(n_estimators=100, random_state=42, contamination="auto")
        fit.fit([vector(r) for r in baseline])
        score = round(float(-fit.score_samples([vector(last)])[0]), 6)
        model = f"{len(baseline)} prior samples"
        if fit.predict([vector(last)])[0] == -1:
            reasons.append("Unusual resource profile")
    return (
        "Review" if reasons else ("Learning" if score is None else "Observed"),
        ", ".join(reasons) or "No pilot rule triggered",
        score,
        model,
    )


def load(folder):
    for f in sorted(folder.glob("*.json")):
        if f.is_symlink() or f.stat().st_size > 64000000:
            raise ValueError("Unsafe or oversized sample")
        row = json.loads(f.read_text(encoding="utf-8-sig"))
        if isinstance(row, dict) and row.get("schema") == "device.v2":
            from src.devicehealth.validation import validate as validate_v2

            row = legacy(validate_v2(row, datetime.now(UTC)))
        yield row


def legacy(row):
    if row["schema"] == "device.v1":
        return row
    disks = row["disks"]
    disk = disks[0] if len(disks) == 1 else {}
    return dict(
        schema="device.v1",
        device_id=row["device_id"],
        observed_utc=row["observed_utc"],
        battery_charge_pct=row["battery"]["charge_pct"],
        disk_temp_c=disk.get("temperature_c"),
        disk_wear_pct=disk.get("wear_pct"),
        **{k: row[k] for k in CORE},
    )


def write_csv(path, keys, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DeviceHealthAI"


def run(folder, synthetic=False):
    now = datetime.now(UTC).replace(microsecond=0)
    local = not synthetic and folder == DATA / "inbox"
    if local:
        from contextlib import closing

        from src.devicehealth.cli import report
        from src.devicehealth.ingestion import import_folder
        from src.devicehealth.storage import connect, history

        now = datetime.now(UTC)
        with closing(connect()) as db:
            import_folder(db, folder, now)
            groups = [
                [legacy(row) for row in history(db, d)]
                for (d,) in db.execute("select device from devices order by device")
            ]
            if groups:
                report(db, now, DATA / "health-output")
    else:
        groups = group(demo(now) if synthetic else load(folder), now)
    if not groups:
        raise SystemExit("No JSON samples. Run Collect.ps1 first or specify --demo.")
    out = DATA / ("demo-output" if synthetic else "health-output")
    out.mkdir(exist_ok=True, parents=True)
    results = []
    for rows in groups:
        status, why, score, baseline = assess(rows, now)
        results.append(
            dict(
                rows[-1],
                status=status,
                reason=why,
                anomaly_score=score,
                baseline=baseline,
            )
        )
    write_csv(out / "history.csv", FIELDS, (r for rows in groups for r in rows))
    write_csv(out / "latest.csv", list(results[0]), results)
    (out / "latest.json").write_text(json.dumps(results, indent=2), encoding="utf8")
    if local:
        print(out / "report.html")
        return
    title = "SYNTHETIC DEMO" if synthetic else "LOCAL SNAPSHOT"
    table = ""
    for r in results:
        cells = [
            r["device_id"][:10],
            r["status"],
            r["reason"],
            *vector(r),
            *[r[k] for k in OPTIONAL],
            r["anomaly_score"],
            r["baseline"],
            r["observed_utc"],
        ]
        table += (
            "<tr>"
            + "".join(
                "<td>" + html.escape(str(x) if x is not None else "—") + "</td>"
                for x in cells
            )
            + "</tr>"
        )
    count = sum(r["status"] == "Review" for r in results)
    cards = ""
    for r in results:
        metrics = zip(
            [
                "CPU usage",
                "Memory used",
                "System free",
                "Battery charge",
                "Disk temp.",
                "Reported wear",
            ],
            CORE + OPTIONAL,
        )
        cards += (
            "<section>"
            + "".join(
                "<div>"
                + label
                + "<br><b>"
                + (
                    "Unavailable"
                    if r[key] is None
                    else str(r[key]) + (" °C" if key == "disk_temp_c" else "%")
                )
                + "</b></div>"
                for label, key in metrics
            )
            + "</section>"
        )
    page = f"""<!doctype html><meta charset=utf-8><title>Device health</title>
<style>body{{background:#071321;color:#eff6ff;font:16px system-ui;margin:5%}}b{{color:#45d1ff}}
h1{{font-size:36px}}table{{width:100%;background:#10243b;border-collapse:collapse}}
th,td{{text-align:left;padding:15px;border-bottom:1px solid #25445a}}th{{color:#5de4bf}}
p{{color:#b5cadd;max-width:85ch;line-height:1.6}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:24px 0}}div{{background:#142941;padding:18px;border-radius:12px}}div b{{font-size:22px;color:#6ce4d5}}</style>
<b>DEVICEHEALTH AI &nbsp; / &nbsp; {title}</b><h1>Device health</h1>
<p>{now.isoformat()} · {len(results)} device{"s" if len(results) != 1 else ""} · {count} for review</p>
{cards if len(results) == 1 else ""}<div style="overflow:auto"><table><tr><th>Device</th><th>Status</th><th>Reason</th><th>CPU %</th><th>RAM %</th><th>Free %</th>
<th>Charge %</th><th>Disk °C</th><th>Wear %</th><th>Anomaly score</th><th>Baseline</th><th>Last seen UTC</th></tr>{table}</table></div><p>Point-in-time readings. Battery charge differs from capacity health. Disk values depend on driver support. Learning requires at least 200 historical time slots spanning seven days, excluding the most recent 24 hours.</p>
<p>Higher scores mean more unusual resource usage relative to this device's own history.
Scores do not measure failure probability. Heavy workloads can trigger review.
A stale device may be offline or asleep. Confirm findings with IT before action.</p>"""
    (out / "report.html").write_text(page, encoding="utf8")
    print(out / "report.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--inbox", type=Path, default=DATA / "inbox")
    args = parser.parse_args()
    run(args.inbox, args.demo)
