"""Synthetic clock checks and reconciliation of the public airport counts."""
import csv
from datetime import timedelta, timezone
from pathlib import Path
import unittest

import airport_chart
import airport_screen as study

HOUR = study.coast.CLOCK[0]


def report(minutes, speed=5):
    return HOUR + timedelta(minutes=minutes), speed, 90, None


class ClockTests(unittest.TestCase):
    def test_utc_boundaries_and_distinct_targets(self):
        reports = [report(-20), report(30), report(31), report(7*60+20)]
        for shift, limit, first, count in [(0, 15, None, 0), (0, 20, -20, 2),
                                           (0, 29, -20, 3), (-20, 0, 0, 1)]:
            aligned = study.align(study.index_reports(reports, shift), limit)
            self.assertEqual(aligned["hours"], count)
            self.assertEqual(aligned["offsets"][0], first)
        self.assertEqual(study.align(study.index_reports([report(40)], 40), 0)["offsets"][0], 0)
        for t in [HOUR.replace(second=1), HOUR.replace(tzinfo=timezone.utc)]:
            with self.assertRaises(ValueError):
                study.index_reports([(t, 5, 90, None)])

    def test_closest_before_wind(self):
        for samples, reason in [
            ([report(-2), report(2)], "equidistant"),
            ([report(-1), report(-1, 0), report(2)], "conflict"),
            ([report(0, None), report(5)], "missing_speed"),
            ([report(-6)], "outside"),
        ]:
            idx = study.index_reports(samples)
            self.assertEqual(study.closest(idx[HOUR], 5), (None, None, reason))
        idx = study.index_reports([report(-5, 0)] * 2)
        self.assertEqual(study.closest(idx[HOUR], 5), (-5, 0, "matched"))

    def test_latest_available_speed(self):
        late = HOUR + timedelta(hours=3)
        good = (HOUR, late, 0)
        self.assertTrue(study.usable([good, good, (HOUR, HOUR, None)]))
        for x in [(HOUR, late, 3), (HOUR, late + timedelta(hours=1), None),
                  (HOUR, HOUR-timedelta(seconds=1), 3), (HOUR.replace(second=10), late, 0)]:
            self.assertFalse(study.usable([good, x]))
        self.assertFalse(study.usable([]))

    def test_pair_difference_and_days(self):
        # Endpoints within five minutes of the target may be ten minutes apart.
        a, b = [-5]*448, [5]*448
        self.assertEqual(study.overlap(a, b, 5)["hours"], 0)
        b = [0]*448
        for lost, windows, complete in ((0, 16, 16), (2, 16, 15), (3, 15, 15)):
            b[:lost] = [None]*lost
            result = study.overlap(a, b, 5)
            self.assertEqual((result["windows"], result["complete"]), (windows, complete))
        sunday = [None if i//8 % 7 == 6 else 0 for i in range(448)]
        result = study.overlap(a, sunday, 5)
        self.assertEqual((result["days"], result["complete"]), (48, 16))

    def test_scheduled_minute_and_missing_neighbor(self):
        for offset in range(-20, 21):
            tick = study.scheduled(offset, False)
            self.assertLessEqual(abs(tick-offset), 5)
            self.assertEqual(tick % 10, 0)
            if offset % 10 == 5:
                self.assertEqual(tick, offset-5)
                self.assertIsNone(study.scheduled(offset, True))
            else:
                self.assertEqual(study.scheduled(offset, True), tick)
        with self.assertRaises(ValueError):
            study.scheduled(-21, False)
        masks = {m: {"B": [True]*448} for m in study.MARKS}
        masks[-20]["B"][0] = False
        airport = {"A": dict(offsets=[-15, -5, 0] + [None]*445)}
        pairs = [dict(shift_min=0, tolerance_min=20, cap_m=100, a="B", b="A")]
        early, drop = study.match_minutes(pairs, airport, masks)
        # No fallback to -10 at the first target, despite a reading there.
        self.assertEqual((early["requested"], early["hours"], early["same_minute"]), (3, 2, 1))
        self.assertEqual((drop["requested"], drop["hours"], drop["same_minute"]), (1, 1, 1))

    def test_elevation_sensitivity_keeps_other_flags(self):
        t = dict(hours=448, minimum=28, flat=False, zeros=0)
        geo = dict(zone="peninsula", shore_km=7, surface=145, catalog=140)
        self.assertFalse(study.assess(t, geo, 100)["eligible"])
        self.assertTrue(study.assess(t, geo, 175)["eligible"])
        self.assertEqual(study.assess(t, dict(geo, surface=180), 175)["geography"], "mismatch")
        self.assertFalse(study.assess(dict(t, minimum=19), geo, 175)["eligible"])


class PublicCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {}
        for name in study.PUBLIC:
            path = Path(__file__).with_name("summary") / ("airport_" + ("hours" if name=="airports" else name) + ".csv")
            with path.open(encoding="utf-8", newline="") as handle:
                cls.rows[name] = list(csv.DictReader(handle))

    def test_pinned_design_and_public_fields(self):
        study.design()
        for name, rows in self.rows.items():
            self.assertEqual(list(rows[0]), study.PUBLIC[name].split())
            private = dict(rows[0], by_day=[1, 2, 3], source="private", offsets=["private"])
            self.assertEqual(study.table({name:[private]}, name), study.table({name:rows[:1]}, name))
            with self.assertRaises(KeyError):
                study.table({name:[{}]}, name)

    def test_same_cases_across_tolerances(self):
        def settings(r):
            return tuple(int(r[k]) for k in ("shift_min", "tolerance_min", "cap_m"))

        combos = {(s, t, c) for s, limits in study.CLOCKS.items() for t in limits for c in study.CAPS}
        for key in combos:
            hours = {r["airport"]:r for r in self.rows["airports"] if settings(r) == key}
            self.assertEqual(set(hours), set(study.AIRPORTS))
            self.assertEqual(sum(int(r["reports"]) for r in hours.values()), 6142)
            pairs = [p for p in self.rows["pairs"] if settings(p) == key]
            for p in pairs:
                self.assertLessEqual(int(p["complete"]), int(p["windows"]))
                self.assertLessEqual(int(p["windows"]), 16)
                self.assertEqual(int(p["recurring"]), int(p["eligible"]) and int(p["windows"]) >= 12)
            for r in self.rows["totals"]:
                if settings(r) != key:
                    continue
                near = [p for p in pairs if r["radius_km"] == "200" or p["within_100km"] == "1"]
                self.assertEqual(int(r["possible"]), len(near))
                for label in ("eligible", "recurring"):
                    self.assertEqual(int(r[label]), sum(int(p[label]) for p in near))
                self.assertLessEqual(int(r["original_disjoint"]), int(r["combined_disjoint"]))
        self.assertEqual(len(self.rows["totals"]), len(combos)*2)
        self.assertEqual(len(self.rows["airports"]), len(combos)*6)

    def test_halfway_cases(self):
        rows = self.rows["matches"]
        self.assertEqual(len(rows), 4)
        for airport in ("MMLP","MMLT"):
            early, drop = sorted([r for r in rows if r["airport"]==airport],
                                 key=lambda r:r["halfway"], reverse=True)
            self.assertEqual(early["airport_hours"], early["requested"])
            self.assertEqual(early["same_minute"], drop["same_minute"])
            self.assertLessEqual(int(early["max_gap_min"]), 5)
            self.assertLess(int(drop["max_gap_min"]), 5)
            for col in ("requested","hours","days","windows","complete"):
                self.assertLessEqual(int(drop[col]), int(early[col]))

    def test_chart(self):
        rows = self.rows["matches"]
        for bad in (rows[:-1], rows + rows, [dict(rows[0], complete=17), *rows[1:]]):
            with self.assertRaises(ValueError):
                airport_chart.counts(bad)
        saved = (airport_chart.FOLDER / "airport_matches.svg").read_text(encoding="utf-8")
        self.assertEqual(airport_chart.build(), saved)


if __name__ == "__main__":
    unittest.main()
