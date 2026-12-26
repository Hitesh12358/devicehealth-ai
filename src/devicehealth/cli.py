import argparse
import json
import subprocess
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .collector import collect
from .config import DB, DEFAULT, HOME, ROOT, private_target
from .features import features
from .ingestion import event_windows, import_folder
from .readiness import readiness
from .reporting import render
from .storage import connect, copy_database, history, summary
from .validation import stamp, timestamp


def retention(c, home, now, p=DEFAULT):
    def count(folder, pattern, days):
        return sum(
            f.stat().st_mtime < (now - timedelta(days=days)).timestamp()
            for f in (home / folder).glob(pattern)
            if f.is_file() and not f.is_symlink()
        )

    return {
        "json": count("inbox", "*.json", p.json_days),
        "logs": count("logs", "*.log", p.log_days),
        "runs": c.execute(
            "select count(*) from runs where utc<?",
            (stamp(now - timedelta(days=p.log_days)),),
        ).fetchone()[0],
        "snapshots": c.execute(
            "select count(*) from snapshots where utc<?",
            (stamp(now - timedelta(days=p.database_days)),),
        ).fetchone()[0],
    }


def scheduler_status():
    try:
        return subprocess.check_output(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(ROOT / "scripts/scheduler.ps1"),
                "Status",
            ],
            text=True,
            timeout=20,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return "Unknown"


def report(c, now, out):
    out.mkdir(parents=True, exist_ok=True)
    with c:
        page = render(c, now, scheduler_status())
    (out / "report.html").write_text(page, encoding="utf8")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("summary", "report", "retention-preview", "features"):
        sub.add_parser(name)
    for name in ("collect", "import"):
        sub.add_parser(name).add_argument("--folder", type=Path, default=HOME / "inbox")
    sub.add_parser("backup").add_argument("target", type=Path)
    restore = sub.add_parser("restore")
    restore.add_argument("source", type=Path)
    restore.add_argument("target", type=Path)
    a = parser.parse_args()
    now = datetime.now(UTC)
    if a.action in ("backup", "restore"):
        copy_database(getattr(a, "source", DB), private_target(a.target))
        return
    with closing(connect()) as c:
        if a.action == "collect":
            collect(c, folder=private_target(a.folder))
            print("Saved local device.v2 observation")
            return
        if a.action == "import":
            print(import_folder(c, a.folder, now), "added")
        if a.action == "report":
            return report(c, now, HOME / "health-output")
        if a.action == "retention-preview":
            return print(retention(c, HOME, now))
        result = summary(c)
        result["history"] = []
        for (device,) in c.execute("select device from devices"):
            rows = history(c, device)
            end = timestamp(rows[-1]["observed_utc"])
            detail = readiness(rows)
            detail["event_windows"] = event_windows(c, device, end)
            if a.action == "features":
                detail["features"] = {
                    h: features(rows, end, h) for h in (1, 6, 24, 168)
                }
            result["history"].append(detail)
        print(json.dumps(result, indent=2))
