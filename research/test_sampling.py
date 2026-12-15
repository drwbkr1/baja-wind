"""Sampling clocks, missingness, ties and published accounting. No private data."""
import csv
from datetime import timedelta
from fractions import Fraction
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import sampling as s
import sampling_chart as chart

HERE = Path(__file__).parent
T = s.ISSUES[0] + timedelta(hours=16)
K = "SAN_FELIPE"


def published(name):
    with (HERE / "summary" / f"sampling_{name}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Clocks(unittest.TestCase):
    def test_name_units_seconds_duplicates_and_invalid(self):
        f = StringIO("metadata\n" * 9 + "Rapidez de viento (km/h),other,Fecha UTC\n" +
                     "".join(f"{v},25,{T + timedelta(minutes=m, seconds=sec)}\n"
                             for m, sec, v in [(0, 6, 0), (10, 0, 20), (10, 5, 20), (10, 7, 10),
                                               (20, 0, "NA"), (30, 0, 151), (40, 1, -1),
                                               (50, 3, 150), (60, 0, 10)]))
        times = [T + timedelta(minutes=m) for m in range(0, 60, 10)]
        values = s.read_minutes(f, times)
        self.assertEqual(list(values.values()), [0, None, None, None, None, 150 / 1.609344])
        for bad in ["Fecha Local,Rapidez de viento (km/h)", "Fecha UTC,Rapidez de viento (mph)",
                    "Fecha UTC,Fecha UTC,Rapidez de viento (km/h)"]:
            with self.assertRaises(ValueError):
                s.read_minutes(StringIO("\n" * 9 + bad + "\n"), times)

    def test_overlap_and_boundary(self):
        values = {T + timedelta(minutes=m): 9 if m <= 0 else 9.01 for m in range(-50, 60, 10)}
        self.assertEqual(s.reference(values, T), dict(nominal=1, forward=Fraction(1, 6), backward=1))
        del values[T - timedelta(minutes=10)]
        self.assertIsNone(s.reference(values, T)["backward"])
        del values[T]
        self.assertEqual(s.reference(values, T), dict.fromkeys(s.CLOCKS))

    def test_pair_support_equal_days_and_timing(self):
        times = [T + timedelta(days=d, hours=h) for d in range(3) for h in range(8)]
        obs = {(k, t): dict.fromkeys(s.CLOCKS, int(k == "a" and t.day == T.day))
               for k in "ab" for t in times}

        def compare(rule):
            return s.compare("a", "b", times, obs, rule)

        obs["a", times[0]]["backward"] = None
        self.assertEqual(compare("complete")["gaps"]["forward"], 8)
        self.assertIsNone(compare("intersection")["gaps"])
        obs["a", times[0]]["forward"] = None
        obs["b", times[1]]["forward"] = None
        self.assertIsNone(compare("complete")["gaps"])
        self.assertEqual(compare("six_per_day"), dict(common=[6, 8, 8], gaps=dict(nominal=8, forward=8)))
        obs["b", times[2]]["forward"] = None
        self.assertIsNone(compare("six_per_day")["gaps"])

    def test_station_hours_unique_and_complete(self):
        obs = {0: dict(nominal=1, forward=Fraction(1, 2)), 1: dict(nominal=0, forward=Fraction(1, 6)),
               2: dict(nominal=1, forward=None)}
        self.assertEqual(s.mixed([0, 1, 2, 2, 0], obs), dict(hours=3, complete=2, nominal_pass=1,
                         later_fail=1, nominal_fail=1, later_pass=1))


class Choices(unittest.TestCase):
    def test_training_filter_and_minimum(self):
        data = [dict(station=k, init=i, valid=i + timedelta(hours=h, days=d),
                     speed=4, observed=9 if i in s.TRAIN and d < 2 else 10)
                for k in s.study.CENTERS for i in (*s.TRAIN, s.TRAIN[-1] + s.study.WEEK, *s.ISSUES)
                for h in range(16, 24) for d in range(5)]
        self.assertEqual(set(s.histories(data).values()), {Fraction(2, 5)})
        data[0]["speed"] = None
        with self.assertRaises(ValueError):
            s.histories(data)

    def test_frozen_join_and_coverage(self):
        row = dict(station=K, valid=T.isoformat(), init=s.ISSUES[0].isoformat(), observed=None,
                   predicted=dict(raw=9, direction=12, both=9.01, station_hour=8, offset=7))
        source = {(K, T): dict(init=s.ISSUES[0], speed=9, observed=None)}

        def predict(rows):
            return s.forecasts(rows, source, {K}, {(K, 16): Fraction(2, 3)})

        self.assertEqual(predict([row])[K, T], dict(raw=1, direction=0, both=0, station_hour=1,
                                                   offset=1, frequency=Fraction(2, 3)))
        for bad in [[], [row, row], [dict(row, observed=1)], [dict(row, init=s.ISSUES[1].isoformat())],
                    [dict(row, predicted=dict(row["predicted"], both=None))]]:
            with self.assertRaises(ValueError):
                predict(bad)

    def test_direction_at_margin_ties_and_signs(self):
        self.assertEqual([s.call(x) for x in (-3, Fraction(-17, 6), 0, Fraction(17, 6), 3)],
                         [-1, 0, 0, 0, 1])
        cases = [(0, 0), (-3, -3), (3, 1), (0, -3), (3, -3), (-2, 0)]
        self.assertEqual(s.scores(cases), dict(gap_mae_h=13/6, correct=2, reversed=1,
                         forecast_tie=1, reference_tie=1, both_tie=1, signals=3, confirmed=1,
                         worse=1, missed=2))
        self.assertEqual(s.changes(cases), dict(first_leads=3, second_leads=3, gained=1, lost=1,
                         flipped=1, rank_reversed=1, tie_broken=1, became_tie=1, both_tie=1,
                         gap_change_h=13/6))
        self.assertIsNone(s.scores([])["gap_mae_h"])

    def test_private_write_once(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            data = dict(gap=Fraction(1, 6))
            path = s.save(data, root)
            self.assertEqual(s.save(data, root), path)
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                s.save(data, root)
            self.assertEqual(path.read_bytes(), b"changed")


class PublicEvidence(unittest.TestCase):
    def test_chart_rebuild_and_tie_guard(self):
        svg = chart.build()
        self.assertEqual((HERE / "summary" / "sampling.svg").read_text(encoding="utf-8"), svg)
        self.assertEqual(ET.fromstring(svg).attrib["role"], "img")
        first = published("methods")[0]
        for bad in [dict(first, both_tie="1"), dict(first, signals="0")]:
            with self.assertRaises(ValueError):
                chart.counts(bad)

    def test_specification_and_aggregate_accounting(self):
        spec = (HERE / "sampling_design.md").read_text(encoding="utf-8")
        self.assertEqual(sha256(spec.encode()).hexdigest(), s.DESIGN)
        within, = published("within")
        self.assertEqual(int(within["nominal_pass"]) + int(within["nominal_fail"]), int(within["complete"]))
        totals = {}
        for row in published("changes"):
            key = row["panel"], row["region"], row["support"]
            self.assertLessEqual(int(row["n"]), int(row["possible"]))
            self.assertEqual(int(row["second_leads"]) - int(row["first_leads"]),
                             int(row["gained"]) - int(row["lost"]))
            for side in ("first", "second"):
                value = int(row["n"]), int(row[side + "_leads"])
                self.assertEqual(totals.setdefault((*key, row[side]), value), value)

        unique, signals = set(), {}
        for row in published("methods"):
            key = row["panel"], row["region"], row["support"], row["clock"]
            n, leads = totals[key]
            self.assertEqual(n, int(row["n"]))
            self.assertEqual(n, sum(int(row[k]) for k in ("correct", "reversed", "forecast_tie",
                                                          "reference_tie", "both_tie")))
            self.assertEqual(leads, int(row["confirmed"]) + int(row["missed"]))
            self.assertLessEqual(int(row["confirmed"]) + int(row["worse"]), int(row["signals"]))
            group = (*key[:3], row["method"])
            self.assertEqual(signals.setdefault(group, row["signals"]), row["signals"])
            self.assertNotIn((*key, row["method"]), unique)
            unique.add((*key, row["method"]))
        self.assertEqual(len(unique), 2 * 3 * 7 * len(s.METHODS))
