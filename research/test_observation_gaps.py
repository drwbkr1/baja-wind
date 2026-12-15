"""Coverage and hypothetical siting checks using synthetic availability and public tables."""
import csv
from pathlib import Path
import unittest

import observation_gaps as study


def reference(group, x, mask=study.FULL):
    return dict(group=group, xy=(25, x), cell=(25, x), mask=mask)


class ObservationGaps(unittest.TestCase):
    def test_hour_overlap_and_geography_apply_to_both_instruments(self):
        a = reference("a", -110, ([True]*6+[False]*2)*3)
        b = reference("b", -111, ([False]*2+[True]*6)*3)
        self.assertTrue(study.covered(a["mask"]))
        self.assertTrue(study.covered(b["mask"]))
        self.assertEqual(study.overlap([a], [b]), (2, 0))
        self.assertEqual(study.overlap([a], [reference("b", -111)]), (2, 18))
        for other in (reference("a", -111), reference("b", -110.05), dict(b, cell=a["cell"], mask=study.FULL)):
            self.assertEqual(study.overlap([a], [other]), (2, 0))
        self.assertEqual(study.overlap([], [b]), (1, 0))
        self.assertFalse(study.covered([True]*21+[False]*3))

    def test_forecast_dates_and_direct_distance_cutoff(self):
        target = reference("x", -110)
        station = reference("s", -110.1, [False]*8+[True]*24+[False]*416)
        stations = {"a": station}
        km = study.distance(target["xy"], station["xy"])
        self.assertEqual(len(study.potential(target, 0, stations, km, False)), 1)
        self.assertEqual(study.potential(target, 0, stations, km-.001, False), [])
        self.assertEqual(study.potential(target, 0, stations, km, True), [])
        self.assertEqual(study.potential(target, 1, stations, km, False), [])
        station["cell"] = target["cell"]
        self.assertEqual(len(study.potential(target, 0, stations, km, True)), 1)

    def test_optimization_keeps_ties_and_does_not_train_on_later_openings(self):
        camps = {k: dict(lat=25, lon=x) for k, x in zip("abc", [-110, -111, -112])}
        cells = {k: study.xy(v) for k, v in camps.items()}
        rows = [dict(day=day, pair=("a", b), mapped=False) for day in (0, 7) for b in "bc"]
        cases = study.prepare(rows, camps, cells, {}, 10, True)
        self.assertEqual(study.choose(cases, camps, 1), [()])
        self.assertEqual(study.choose(cases, camps, 2), [("a", "b"), ("a", "c")])
        self.assertEqual(study.choose(cases, camps, 3), [("a", "b", "c")])
        report = study.counts(list(study.outcomes(cases, camps)))
        self.assertEqual((report["paired"], report["paired_distinct"], report["multi_openings"]), (4, 2, 2))
        with self.assertRaises(ValueError):
            study.choose([dict(cases[0], day=1)], camps, 2)

    def test_coverage_counts_and_tie_followup(self):
        design = Path(__file__).with_name("observation_design.md").read_text(encoding="utf-8")
        self.assertEqual(study.digest(design.encode()), study.DESIGN)
        def read(name, fields):
            with (study.SUMMARY / name).open(encoding="utf-8", newline="") as f:
                table = csv.DictReader(f)
                self.assertEqual(tuple(table.fieldnames), fields)
                return [{k: v if k == "starts" else int(v) for k, v in row.items()} for row in table]
        rows = read("observation_gaps.csv", study.FIELDS)
        self.assertEqual(len(rows), 16)
        index = {tuple(r[k] for k in study.KEY): r for r in rows}
        self.assertEqual(len(index), 16)
        for r in rows:
            self.assertEqual((r["choices"], r["distinct"]), (22, 11) if r["starts"] == "mon" else (62, 15))
            self.assertEqual(r["choices"], r["neither"]+r["one"]+r["both"])
            self.assertLessEqual(r["complete"], r["paired"])
            self.assertLessEqual(r["paired"], r["both"])
            self.assertLessEqual(r["added"], r["budget"])
            if not r["budget"] and r["same_point"]:
                self.assertEqual(r["neither"], r["choices"])
        follow = read("observation_travel.csv", study.FOLLOW)
        self.assertEqual(len(follow), 6)
        for r in follow:
            main = index[r["starts"], 10, 1, r["budget"]]
            self.assertLessEqual(r["tie"], main["tied_sets"])
            if r["tie"] == 1:
                for k in ("paired", "paired_distinct", "multi_openings"):
                    self.assertEqual(r[k], main[k])
            self.assertLessEqual(r["after_travel"], r["paired"])
            self.assertLessEqual(r["trips_after"], r["paired_distinct"])
            self.assertLessEqual(r["multi_after"], r["multi_openings"])
