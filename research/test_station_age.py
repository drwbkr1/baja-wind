"""No network, private archive or campsite list required."""
from datetime import timedelta
import sqlite3
import unittest

from station_age import DAY, OPEN, counts, snapshot


class AgeTest(unittest.TestCase):
    def test_equal_distance_and_no_switch_to_newer_report(self):
        points = {"b": dict(lat=26, lon=-111), "a": dict(lat=26, lon=-113)}
        sites = [points["a"], points["b"], dict(lat=26, lon=-112)]
        # Midpoint ties break by key. The nearest point stays fixed as reports expire.
        layer = OPEN, {"b": OPEN - DAY + timedelta(hours=6, seconds=1),
                       "a": OPEN - DAY + timedelta(hours=2)}
        result = counts(OPEN, layer, sites, points)
        self.assertEqual(result[2:], [2, 2, 3, 0, 0, 1, 2, 1, 2, 1, 2])

    def test_missing_check_and_empty_layer_are_distinct(self):
        missing = counts(OPEN, None, [], {})
        empty = counts(OPEN, (OPEN, {}), [], {})
        self.assertEqual(missing[1:], [""] * 12)
        self.assertEqual(empty[2:], [0] * 11)

    def test_cutoff_includes_exactly_a_day(self):
        p = dict(lat=26, lon=-111)
        exact = OPEN, {"a": OPEN - DAY}
        self.assertEqual(counts(OPEN, exact, [p], {"a": p})[5:], [1, 1]*4)
        with self.assertRaises(ValueError):
            counts(OPEN, (OPEN, {"a": OPEN + DAY}), [p], {"a": p})

    def test_skip_older_days_and_later_checks(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE collection_runs(id, started_utc, finished_utc, outcome, report)")
        for t in (OPEN-DAY, OPEN+timedelta(seconds=1)):
            db.execute("INSERT INTO collection_runs VALUES(1,?,?,?,?)",
                       (t.isoformat(), t.isoformat(), "ok", "{}"))
        self.assertIsNone(snapshot(db, OPEN, {}, set()))
