"""Synthetic contracts only. No live probe or persistent tasks."""

import json
import sqlite3
import subprocess
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.devicehealth.cli import retention
from src.devicehealth.collector import collect, lock, normalize
from src.devicehealth.config import ROOT, Policy
from src.devicehealth.features import features
from src.devicehealth.ingestion import event_windows, import_folder, insert
from src.devicehealth.readiness import readiness
from src.devicehealth.reporting import render
from src.devicehealth.rules import assess
from src.devicehealth.schemas import BAT, DISK, SYSTEM
from src.devicehealth.storage import connect, copy_database, integrity, summary
from src.devicehealth.validation import issues, stamp, validate

NOW = datetime(2025, 1, 1, tzinfo=UTC)


def sample(minutes=0, **kw):
    r = dict.fromkeys(SYSTEM)
    r.update(
        schema="device.v2",
        device_id="ab" * 16,
        observed_utc=stamp(NOW - timedelta(minutes=minutes)),
        cpu_pct=25,
        memory_pct=60,
        system_free_pct=40,
        boot_utc=None,
        version="10.0",
        build="1",
        adapters=[],
        events=[],
        event_start=None,
        quality={},
        battery=dict.fromkeys(BAT),
        disks=[
            dict(
                dict.fromkeys(DISK),
                component="disk0",
                health=None,
                media=None,
                operational=None,
            )
        ],
    )
    r.update(kw)
    return r


class Contract(unittest.TestCase):
    def test_optional(self):
        r = sample(quality={"cycles": "permission_denied"})
        r["disks"][0]["wear_pct"] = 0
        q = issues(validate(r, NOW))
        self.assertEqual(q["cycles"], "permission_denied")
        self.assertEqual(q["disk0.wear_pct"], "reported_zero")
        self.assertIsNone(r["battery"]["charge_pct"])

    def test_invalid_optional(self):
        r = normalize(sample(thermal_zone_c=10000))
        self.assertIsNone(r["thermal_zone_c"])
        self.assertEqual(r["quality"]["thermal_zone_c"], "invalid")

    def test_capacity(self):
        r = sample()
        r["battery"].update(charge_pct=20, design_mwh=500, full_mwh=400)
        self.assertEqual(normalize(r)["battery"]["health_pct"], 80)
        r["battery"]["design_mwh"] = None
        self.assertIsNone(normalize(r)["battery"]["health_pct"])

    def test_sensitive(self):
        r = sample()
        r["disks"][0]["serial"] = "fake"
        for row in (
            r,
            sample(ip="x"),
            sample(quality={"account": "missing"}),
            sample(events=[{"message": "x"}]),
        ):
            with self.assertRaises(ValueError):
                validate(row, NOW)

    def test_invalid(self):
        for v in (None, True, float("inf"), -1, 101):
            with self.assertRaises(ValueError):
                validate(sample(cpu_pct=v), NOW)

    def test_time(self):
        for row in (
            sample(-1),
            sample(observed_utc="2024-01-01"),
            sample(schema="device.v9"),
        ):
            with self.assertRaises(ValueError):
                validate(row, NOW)

    def test_demo_isolation(self):
        from health import demo

        with self.assertRaises(ValueError):
            validate(next(demo(NOW)), NOW)


class Analytics(unittest.TestCase):
    def test_threshold(self):
        rows = [sample(m, cpu_pct=90, memory_pct=90) for m in (30, 15, 0)]
        self.assertEqual(len(assess(rows, NOW)[1]), 2)
        self.assertEqual(assess(rows[1:], NOW)[0], "MONITOR")
        self.assertEqual(assess([sample(46)], NOW)[0], "STALE")
        self.assertEqual(assess([sample(system_free_pct=9)], NOW)[0], "REVIEW")
        self.assertEqual(
            assess(rows, NOW, Policy(cpu_pct=95, memory_pct=96))[0], "LEARNING"
        )

    def test_span(self):
        rows = [sample(1500 + i * 15) for i in range(200)] + [sample()]
        self.assertLess(readiness(rows)["progress"], 100)
        rows.append(sample(1500 + 7 * 1440))
        self.assertTrue(readiness(rows)["eligible"])

    def test_slots(self):
        self.assertEqual(
            readiness([sample(1440), sample(1500), sample(1500), sample()])[
                "eligible_slots"
            ],
            1,
        )

    def test_rolling(self):
        rows = [sample(15, cpu_pct=20), sample(cpu_pct=30), sample(-1, cpu_pct=100)]
        v = features(rows, NOW)["cpu_pct"]
        self.assertEqual(
            (v["mean"], v["std"], v["maximum"], v["per_hour"]), (25, 5, 30, 40)
        )

    def test_gap_and_boot(self):
        for r in (sample(45), sample(15, boot_utc=stamp(NOW - timedelta(days=1)))):
            self.assertEqual(
                features([r, sample()], NOW)["status"], "insufficient_history"
            )

    def test_reset(self):
        v = features([sample(15, network_errors=15), sample(network_errors=2)], NOW)
        self.assertEqual(v["network_errors"]["status"], "counter_reset")
        self.assertIsNone(v["events_per_hour"])


class Local(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.path = self.home / "temporary.db"
        self.c = connect(self.path)
        self.addCleanup(self.c.close)

    def test_migration(self):
        self.assertEqual(self.c.execute("pragma user_version").fetchone()[0], 1)
        self.assertTrue(integrity(self.c))
        self.c.execute("pragma user_version=99")
        with self.assertRaises(ValueError):
            connect(self.path)

    def test_duplicate_alert(self):
        r = sample(system_free_pct=3)
        with self.c:
            insert(self.c, r, NOW)
            self.assertIsNone(insert(self.c, r, NOW))
        self.assertEqual(self.c.execute("select count(*) from alerts").fetchone()[0], 1)
        with self.assertRaises(ValueError):
            insert(self.c, sample(), NOW)
        self.assertEqual(summary(self.c)["observations"], 1)

    def test_import(self):
        file = self.home / "sample.json"
        file.write_text(json.dumps(sample()))
        for n in (1, 0):
            self.assertEqual(import_folder(self.c, self.home, NOW), n)
        self.assertTrue(file.exists())

    def test_rollback(self):
        for i in (1, 2):
            (self.home / f"{i}.json").write_text(json.dumps(sample(cpu_pct=i)))
        with self.assertRaises(ValueError):
            import_folder(self.c, self.home, NOW)
        self.assertEqual(summary(self.c)["observations"], 0)

    def test_event_overlap(self):
        e = {
            "category": "disk",
            "count": 2,
            "level": 1,
            "id": 1,
            "utc": stamp(NOW - timedelta(hours=2)),
        }
        for m in (15, 0):
            insert(
                self.c,
                sample(m, events=[e], event_start=stamp(NOW - timedelta(days=1))),
                NOW,
            )
        counts = event_windows(self.c, "ab" * 16, NOW)
        self.assertEqual(counts[1], {})
        self.assertEqual(counts[24], {"disk": 2})

    def test_backup_restore(self):
        with self.c:
            insert(self.c, sample(), NOW)
        backup = self.home / "backup"
        restored = self.home / "restored"
        copy_database(self.path, backup)
        copy_database(backup, restored)
        with self.assertRaises(FileExistsError):
            copy_database(backup, restored)
        db = sqlite3.connect(restored)
        self.addCleanup(db.close)
        self.assertEqual(summary(db)["observations"], 1)

    def test_retention(self):
        insert(self.c, sample(181 * 1440), NOW)
        self.assertEqual(retention(self.c, self.home, NOW)["snapshots"], 1)
        self.assertEqual(summary(self.c)["observations"], 1)

    def test_lock(self):
        with lock(self.home), self.assertRaises(OSError), lock(self.home):
            self.fail()

    def test_permission(self):
        with (
            patch("src.devicehealth.collector.probe", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            collect(self.c, self.home)
        self.assertEqual(summary(self.c)["success_pct"], 0)

    def test_mock_collection(self):
        with patch("src.devicehealth.collector.probe", return_value=sample()):
            collect(self.c, self.home)
        self.assertEqual(import_folder(self.c, self.home / "inbox", NOW), 0)

    def test_report(self):
        insert(self.c, sample(), NOW)
        page = render(self.c, NOW, "Not installed")
        self.assertIn("1 device ", page)
        self.assertIn("Unavailable", page)
        self.assertNotIn("https:", page)
        self.assertNotIn("ab" * 16, page)

    def test_scheduler_preview(self):
        output = subprocess.check_output(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                f"& '{ROOT}/scripts/scheduler.ps1' Preview | ConvertTo-Json",
            ],
            text=True,
        )
        preview = json.loads(output)
        self.assertEqual(preview["Interval"], "PT15M")
        self.assertEqual(preview["Overlap"], "IgnoreNew")
        self.assertTrue(preview["Arguments"].endswith('dh.py" collect'))
        self.assertTrue(preview["CatchUp"])

    def test_duplicate_json_keys(self):
        (self.home / "broken.json").write_text('{"cpu_pct":0,"cpu_pct":1}')
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            import_folder(self.c, self.home, NOW)

    def test_policy(self):
        from src.devicehealth.config import load_policy, private_target

        cfg = self.home / "policy.json"
        cfg.write_text('{"json_days":14,"memory_pct":95}')
        self.assertEqual(load_policy(cfg).json_days, 14)
        with self.assertRaises(ValueError):
            private_target(ROOT / "backup.db")

    def test_empty_report(self):
        self.assertIn("INSUFFICIENT_DATA", render(self.c, NOW, "Unknown"))

    def test_event_exposure(self):
        e = {
            "utc": stamp(NOW),
            "category": "shutdown",
            "id": 6008,
            "level": 2,
            "count": 1,
        }
        r = sample(events=[e], event_start=stamp(NOW - timedelta(days=2)))
        v = features([r], NOW, 1)
        self.assertEqual(v["unexpected_shutdowns"], 1)
        self.assertEqual(v["error_count_change"], 1)

    def test_mixed_devices(self):
        with self.assertRaises(ValueError):
            readiness([sample(), sample(device_id="cd" * 16)])

    def test_invalid_capacity_sum(self):
        with self.assertRaises(ValueError):
            validate(sample(visible_bytes=1, available_bytes=1, used_bytes=1), NOW)
