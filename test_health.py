import unittest
from datetime import UTC, datetime, timedelta

from health import assess, demo, group, validate

now = datetime(2026, 12, 26, tzinfo=UTC)
rows = list(demo(now))
one = rows[0]


class Checks(unittest.TestCase):
    def test_unknown_field(self):
        with self.assertRaises(ValueError):
            validate(dict(one, username="x"), now)

    def test_invalid(self):
        for x in [True, 101, float("nan"), None, -1]:
            with self.assertRaises(ValueError):
                validate(dict(one, cpu_pct=x), now)

    def test_duplicate(self):
        self.assertEqual(len(group([one, one], now)[0]), 1)
        with self.assertRaises(ValueError):
            group([one, dict(one, cpu_pct=88)], now)

    def test_no_battery(self):
        self.assertIsNone(validate(one, now)["battery_charge_pct"])

    def test_future(self):
        with self.assertRaises(ValueError):
            validate(one, now - timedelta(days=12))

    def test_fleet(self):
        groups = group(reversed(rows), now)
        self.assertEqual(len(groups), 3)
        a, b, c = [assess(g, now) for g in groups]
        self.assertEqual(b[0], "Review")
        self.assertIn("CPU high", b[1])
        self.assertEqual(c[0], "Stale")
        self.assertIsNone(c[2])
        self.assertEqual(a[3], "704 prior samples")

    def test_cold(self):
        self.assertEqual(assess([rows[800]], now)[0], "Learning")

    def test_no_persistence_across_gap(self):
        self.assertNotIn(
            "CPU high", assess([rows[1598], rows[1600], rows[1601]], now)[1]
        )
