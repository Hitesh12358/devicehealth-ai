from html import escape

from .features import features
from .ingestion import event_windows, save_alerts
from .readiness import readiness
from .rules import assess
from .storage import history, summary
from .validation import issues, timestamp

STYLE = """body{background:#061322;color:#eff7ff;font:16px/1.55 system-ui;margin:3% auto;padding:0 4%;max-width:1480px}
header,b,summary,h2{color:#64e5ef}header{letter-spacing:.16em;font-weight:700}
h1{font-size:clamp(26px,3vw,44px);margin:12px 0}article,details{background:#10253b;border:1px solid #24405b;border-radius:14px;padding:18px;margin:10px 0}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(215px,100%),1fr));gap:12px}
strong{display:block;font-size:24px;color:#7df0cf}small,p{color:#bfd2e5}time{white-space:nowrap}
progress{width:100%;accent-color:#56ddd2}summary{cursor:pointer}div{overflow:auto}table{border-collapse:collapse;width:100%}td,th{text-align:left;border-bottom:1px solid #23425b;padding:9px;overflow-wrap:anywhere}"""


def display(v):
    if v is None:
        return "Unavailable"
    if isinstance(v, str) and v.endswith("Z"):
        return "<time>" + timestamp(v).strftime("%Y-%m-%d %H:%M UTC") + "</time>"
    return escape(str(round(v, 2) if isinstance(v, float) else v))


def table(values):
    return (
        "<div><table>"
        + "".join(
            f"<tr><th>{escape(k.replace('_', ' '))}</th><td>{display(v)}</td></tr>"
            for k, v in values.items()
        )
        + "</table></div>"
    )


def render(c, now, scheduler):
    s = summary(c)
    n = s["devices"]
    page = f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
 <title>DeviceHealth AI | Local history</title><style>{STYLE}</style>
 <header>DEVICEHEALTH AI &nbsp; / &nbsp; LOCAL HISTORY</header><h1>Engineering review</h1>
 <p>{n} device{"s" if n != 1 else ""} &middot; {s["observations"]} observation{"s" if s["observations"] != 1 else ""} &middot; Database {"healthy" if s["integrity"] else "check failed"} &middot; Scheduler {escape(scheduler)}<br>
 Last successful collection {display(s["last_success"])} &middot; Report updated {display(now.isoformat().replace("+00:00", "Z"))}</p>"""
    for i, (device,) in enumerate(
        c.execute("select device from devices order by device"), 1
    ):
        rows = history(c, device)
        last = rows[-1]
        end = timestamp(last["observed_utc"])
        status, alerts = assess(rows, now)
        sid = c.execute(
            "select id from snapshots where device=? order by utc desc limit 1",
            (device,),
        ).fetchone()[0]
        save_alerts(c, sid, alerts)
        q = issues(last)
        ready = readiness(rows)
        pct = ready["progress"]
        page += f"<h2>Device {i} &middot; {status}</h2>Last seen {display(last['observed_utc'])}<section>"
        for label, key in (
            ("CPU", "cpu_pct"),
            ("Memory", "memory_pct"),
            ("System free", "system_free_pct"),
        ):
            page += f"<article>{label}<strong>{display(last[key])}%</strong></article>"
        page += f"<article>Quality flags<strong>{len(q)}</strong></article></section>"
        if q:
            page += (
                "<p>Unavailable or flagged &middot; "
                + escape(", ".join(sorted(set(q.values()))).replace("_", " "))
                + "</p>"
            )
        for a in alerts:
            page += f"<article><b>{a['rule']}</b> {a['values']} · threshold {a['threshold']} · {a['minutes']} min · {display(a['utc'])}<br>{a['recommendation']}</article>"
        page += f"""<article><b>Baseline readiness &nbsp; {pct}%</b> &middot; {"Eligible" if ready["eligible"] else "Learning"} &middot; {ready["eligible_slots"]} / 200 slots &middot; {ready["eligible_days"]} / 7 days
  <progress max=100 value={pct}></progress><small>Latest 24 hours excluded. Charge and capacity health are separate.</small></article>"""
        trend = features(rows, end)
        stats = {
            k: f"Mean {v['mean']:.2f} · change {v['delta']}"
            for k, v in trend.items()
            if isinstance(v, dict) and v["status"] == "ok"
        }
        page += (
            "<details open><summary>Recent trends · 24 h</summary>"
            + (table(stats) if stats else "<p>Insufficient continuous history</p>")
            + "</details>"
        )
        fields = {
            k: v
            for k, v in last.items()
            if k not in ("device_id", "events", "quality", "disks", "battery")
        }
        fields.update(last.get("battery", {}))
        for disk in last.get("disks", []):
            fields.update(
                {
                    disk["component"] + "." + k: v
                    for k, v in disk.items()
                    if k != "component"
                }
            )
        for name, reason in q.items():
            if name in fields and fields[name] is None:
                fields[name] = "Unavailable ? " + reason.replace("_", " ")
        for title, data in (
            ("Measurements", fields),
            ("Availability and quality", q),
            ("Baseline details", ready),
            (
                "System events · overlapping windows, available records only",
                {
                    f"{h} hours": v or "No recorded matches"
                    for h, v in event_windows(c, device, end).items()
                },
            ),
        ):
            page += f"<details><summary>{title}</summary>{table(data)}</details>"
    if not n:
        page += "<p>INSUFFICIENT_DATA ? No observations available.</p>"
    return (
        page
        + "<p>Confirm findings with IT. Event counts alone cannot establish hardware failure.</p></html>"
    )
