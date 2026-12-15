"""Synthetic as-of verification cases. No network or archive files."""
from datetime import datetime, timedelta, timezone
import sqlite3
import unittest

from asof import observations
from collect import SCHEMA
from quality import AUDIT_SCHEMA


def hour(n, seconds=0):
    return datetime(2026, 12, 31, 22) + timedelta(hours=n, seconds=seconds)


class AsOf(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA + AUDIT_SCHEMA)

    def snapshot(self, key, fetched, reports, station="A"):
        self.db.execute("INSERT INTO raw VALUES (?, ?, 'offline', '', X'', '{}')",
                        (key, fetched.isoformat()))
        self.db.executemany("INSERT INTO observation VALUES (?, ?, ?, NULL, NULL, ?)",
                            [(station, t.isoformat(), x, key) for t, x in reports])

    def read(self, cutoff, slots=3):
        return observations(self.db, "A", hour(0), hour(slots), cutoff)

    def test_hour_boundaries_sampling_and_units(self):
        self.snapshot("a", hour(5), [
            (hour(-1, 59), 12), (hour(0), 0), (hour(1, 59), 16.09344),
            (hour(1, 60), 25), (hour(2, 2400), 25), (hour(3), 15)])
        self.snapshot("b", hour(5), [(hour(2), 8)], station="B")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA query_only=ON")
        data = self.read(hour(6))
        self.assertTrue(self.db.in_transaction)
        self.assertEqual(list(data), [hour(0), hour(1), hour(2)])
        self.assertEqual(data[hour(0)], (0.0, "ok"))
        self.assertAlmostEqual(data[hour(1)][0], 10.0)
        self.assertEqual(data[hour(2)], (None, "missing"))

    def test_cutoff_prevents_revision_and_duplicate_leakage(self):
        # Deliberately reverse source key ordering relative to receipt time.
        self.snapshot("z", hour(3), [(hour(0), 15), (hour(1), None), (hour(2), 0)])
        frozen = self.read(hour(4))
        self.assertEqual(frozen[hour(1)], (None, "missing_speed"))
        self.snapshot("a", hour(4), [(hour(0), None), (hour(1), 9), (hour(2, 1), 0)])
        self.snapshot("b", hour(5), [(hour(0), 40)])
        self.assertEqual(self.read(hour(4)), frozen)
        revised = self.read(hour(4) + timedelta(microseconds=1))
        self.assertEqual(revised[hour(0)], (None, "missing_speed"))
        self.assertEqual(revised[hour(1)], (9 / 1.609344, "ok"))
        self.assertEqual(revised[hour(2)], (None, "ambiguous"))
        self.assertEqual(self.read(hour(6))[hour(0)], (40 / 1.609344, "ok"))

    def test_early_first_receipt_is_permanent_even_after_revision(self):
        self.snapshot("first", hour(0, 2), [(hour(0, 3), None)])
        self.snapshot("second", hour(1), [(hour(0, 3), 16), (hour(1), 8)])
        self.assertEqual(self.read(hour(0, 2))[hour(0)], (None, "missing"))
        data = self.read(hour(3))
        self.assertEqual(data[hour(0)], (None, "early_receipt"))
        self.assertEqual(data[hour(1)], (8 / 1.609344, "ok"))

    def test_multiple_reports_and_unordered_revisions(self):
        self.snapshot("one", hour(4), [(hour(0, 1), 4), (hour(0, 2), None),
                                      (hour(1), 7), (hour(2), 8)])
        self.snapshot("two", hour(4), [(hour(1), 0), (hour(2), 8)])
        data = self.read(hour(5))
        self.assertEqual(data[hour(0)], (None, "ambiguous"))
        self.assertEqual(data[hour(1)], (None, "ambiguous"))
        self.assertEqual(data[hour(2)], (8 / 1.609344, "ok"))

    def test_hold_supersedes_all_hours_even_before_detection(self):
        self.snapshot("one", hour(3), [(hour(0), 0), (hour(1), None)])
        self.db.execute("INSERT INTO station_holds VALUES ('A', ?, 'identity')",
                        (hour(7).isoformat(),))
        self.assertEqual(self.read(hour(4)), {
            hour(n): (None, "identity_hold") for n in range(3)})
        self.assertEqual(observations(self.db, "B", hour(0), hour(1), hour(4)),
                         {hour(0): (None, "missing")})

    def test_partial_window_and_invalid_inputs(self):
        self.snapshot("one", hour(3), [(hour(1), 0), (hour(2, 9), 15)])
        self.assertEqual(observations(self.db, "A", hour(0, 5), hour(2, 9), hour(4)),
                         {hour(1): (0.0, "ok"), hour(2): (None, "missing")})
        self.assertEqual(self.read(hour(4), slots=0), {})
        with self.assertRaises(ValueError):
            self.read(hour(4), slots=-1)
        with self.assertRaises(ValueError):
            self.read(hour(4).replace(tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
