"""Public checks for the new-date meter comparison. No archive or private pins required."""
from collections import Counter
import csv
from datetime import datetime, timedelta
import unittest
import xml.etree.ElementTree as ET

import meter_networks as study
import meter_networks_chart as chart


def read(key):
    with (study.HERE / "summary" / ("network_"+key+".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


class Clock(unittest.TestCase):
    def test_first_and_last_local_time(self):
        panel = {"n": {"state": "Baja California"}, "s": {"state": "Baja California Sur"}}
        rows = list(study.targets(panel, {"n": "SMN", "s": "SEMAR"}))
        self.assertEqual(len(rows), 240)
        self.assertEqual(rows[0]["utc"], datetime(2026, 12, 1, 17))
        self.assertEqual(rows[119]["utc"], datetime(2026, 12, 20))
        self.assertEqual(rows[-1]["utc"], datetime(2026, 12, 19, 23))
        self.assertTrue(all(r["utc"] < study.CUTOFF for r in rows))

    def test_conflicts_latest_revision_and_seconds(self):
        first = datetime(2026, 12, 10, 20, 40)
        after = first+timedelta(hours=1)
        zero, none = (0, 0, None), (None, None, None)
        def result(data):
            return study.flag(data, first)
        self.assertEqual(result({first: {first: {zero}}}), "usable")
        self.assertEqual(result({first: {first: {zero}, after: {none}}}), "missing_speed")
        self.assertEqual(result({first: {first: {none}, after: {zero}}}), "usable")
        self.assertEqual(result({first: {after: {zero, none}}}), "ambiguous")
        self.assertEqual(result({first: {first: {zero}}, first.replace(second=30): {after: {zero}}}), "ambiguous")
        self.assertEqual(result({first: {first-timedelta(seconds=1): {none}, after: {zero}}}), "ambiguous")
        with self.assertRaises(ValueError):
            result({first+timedelta(minutes=1): {after: {zero}}})

    def test_five_minute_boundary_and_ties(self):
        times = {40: "usable", 50: "usable"}
        self.assertEqual(study.nearest(times, 45), (None, "equidistant"))
        self.assertEqual(study.nearest(times, 44), (40, "matched"))
        self.assertEqual(study.nearest(times, 46), (50, "matched"))
        self.assertEqual(study.nearest({}, 45), (None, "outside"))
        self.assertEqual(study.trial(times, 40), dict(minute=40, reason="matched", exact=True,
                                                      strict=True, stable=True))
        self.assertEqual(study.trial({45: "usable"}, 40),
                         dict(minute=45, reason="matched", exact=False, strict=False, stable=False))
        for status in ("ambiguous", "missing_speed"):
            self.assertEqual(study.nearest({43: status, 40: "usable"}, 45), (None, status))

    def test_switching_between_reports_is_not_stable(self):
        result = study.trial({44: "usable", 47: "usable"}, 45)
        self.assertTrue(result["strict"])
        self.assertFalse(result["stable"])
        self.assertEqual(result["minute"], 44)


class Tables(unittest.TestCase):
    def test_matching_dispositions_partition_the_denominator(self):
        rows = read("hours")
        counts = Counter()
        for r in rows:
            self.assertEqual(40, sum(int(r[k]) for k in study.REASONS))
            self.assertEqual(r["preset"] == "1", study.PRESET[r["network"]] == int(r["mark"]))
            if r["preset"] == "1":
                counts.update({k: int(r[k]) for k in ("hours", "matched", "exact", "strict", "stable")})
        self.assertEqual(counts, dict(hours=2160, matched=2069, exact=1478, strict=1806, stable=1762))

    def test_two_minutes_compare_the_same_hours(self):
        rows = read("hours")
        def key(r):
            return r["network"], r["station"], r["week"]
        switches = read("switches")
        self.assertEqual(len(switches), 54)
        self.assertEqual(len({key(r) for r in switches}), 54)
        for pair in switches:
            self.assertEqual(sum(int(pair[k]) for k in ("same", "different", "only_40", "only_45", "neither")), 40)
            for mark in ("40", "45"):
                row, = [r for r in rows if key(r) == key(pair) and r["mark"] == mark]
                self.assertEqual(int(row["matched"]), sum(int(pair[k]) for k in ("same", "different", "only_"+mark)))

    def test_figure_and_limits(self):
        rows = read("hours")
        self.assertEqual(chart.totals(rows)["SMN", "40"][:3], (683, 683, 683))
        with self.assertRaises(ValueError):
            chart.totals(rows[:-1])
        with self.assertRaises(ValueError):
            chart.totals([dict(rows[0], stable="41"), *rows[1:]])
        self.assertEqual(chart.OUTPUT.read_text(encoding="utf8"), chart.render())
        ET.fromstring(chart.render())
