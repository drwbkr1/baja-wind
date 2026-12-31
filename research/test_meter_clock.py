"""Offline clock, partial support and public count checks."""
import csv
from datetime import datetime, timedelta
import unittest
import xml.etree.ElementTree as ET

import airport_turns as pilot
import meter_clock as study
import meter_clock_chart as chart


def read(key):
    with (study.HERE / "summary" / ("meter_"+key+".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


class ClockTests(unittest.TestCase):
    def test_same_hour_only(self):
        when = datetime(2026, 11, 15)
        reports = [(when+timedelta(minutes=i), 0, None, None) for i in (-1, 5, 5, 40)]
        times = study.within_hour(reports)
        self.assertEqual(study.nearest(times[when], 0), 5)
        self.assertIsNone(study.nearest(times[when], 46))
        self.assertEqual(study.tap(times[when], 45), dict(minute=40, stable=False))
        self.assertEqual(study.tap(times[when], 43), dict(minute=40, stable=True))
        self.assertEqual(study.nearest(times[when-timedelta(hours=1)], 55), 59)
        with self.assertRaises(ValueError):
            study.within_hour([(when.replace(second=1), 0, None, None)])

    def test_do_not_skip_ambiguous_or_invalid_minutes(self):
        valid = {(0, None, None)}
        for other in ({46: valid}, {45: {(None, None, None)}},
                      {45: valid | {(1.852, None, None)}}):
            self.assertIsNone(study.nearest({44: valid, **other}, 45))
        row = study.tap({44: valid, 47: valid}, 45)
        self.assertEqual(row, dict(minute=44, stable=False))

    def test_selection_ignores_later_data_and_uses_earlier_tie(self):
        rows = [dict(phase="fit", station=k, mark=m, matched=n)
                for k, m, n in [("A", 15, 6), ("B", 25, 6), ("B", 55, 10)]]
        rows.append(dict(phase="check", station="A", mark=30, matched=40))
        self.assertEqual(study.choose(rows), 15)
        self.assertEqual(study.choose(rows, "A"), 25)

    def test_an_alternate_pair_does_not_replace_wind(self):
        t = datetime(2026, 11, 15)
        def index(*minutes):
            return pilot.index([(t+timedelta(minutes=i), 0, 0, None) for i in minutes])
        def check(a, b, home="A"):
            places = dict(a=a, b=b)
            x, y = [pilot.observed(dict(station=k, utc=t.isoformat()), places[k]) for k in places]
            return study.audit_hour(x, y, places, home)
        self.assertEqual(check(index(-5, -17), index(-18)),
                         dict(kind="apart", alternatives=1, low=-1, high=1))
        self.assertEqual(check(index(0), index()), dict(kind="a_only", alternatives=0, low=-1, high=0))
        self.assertEqual(check(index(0), index(), "B"), dict(kind="a_only", alternatives=0, low=0, high=1))
        self.assertEqual(check(index(), index())["kind"], "neither")
        self.assertEqual(check(index(-4), index(1))["kind"], "paired")

    def test_minimum_additional_pairs(self):
        calm = dict(kind="paired", low=1, high=1, alternatives=0)
        equal = dict(kind="paired", low=0, high=0, alternatives=0)
        unknown = dict(kind="apart", low=-1, high=1, alternatives=0)
        result = study.gap_summary([calm]*10 + [equal]*19 + [unknown]*11)
        self.assertEqual((result["low"], result["high"]), (-1, 21))
        self.assertEqual((result["min_for"], result["min_against"]), (3, 9))
        for n in range(41):
            group = [calm]*n + [equal]*(40-n)
            r = study.gap_summary(group)
            self.assertEqual(r["min_for"], 0 if n >= 5 else "")
            self.assertEqual(r["min_against"], "" if n >= 5 else 0)
        with self.assertRaises(ValueError):
            study.gap_summary([unknown]*39)

    def test_one_sided_result_does_not_change_primary(self):
        rows = [dict(kind="paired", low=-1, high=-1, alternatives=0)]*5
        rows += [dict(kind="paired", low=0, high=0, alternatives=0)]*25
        rows += [dict(kind="apart", low=-1, high=1, alternatives=0)]*9
        rows += [dict(kind="a_only", low=-1, high=0, alternatives=0)]
        result = study.gap_summary(rows)
        self.assertEqual(result["result"], "unresolved")
        self.assertEqual(result["one_result"], "below")
        self.assertEqual((result["min_for"], result["min_against"]), (10, 1))


class PublicResults(unittest.TestCase):
    def test_lost_support(self):
        gaps = [r for r in read("gaps") if r["phase"] == "check"]
        self.assertEqual(len(gaps), 12)
        self.assertEqual([sum(int(r[k]) for r in gaps) for k in
                          ("paired", "apart", "a_only", "b_only", "neither", "recoverable")],
                         [299, 169, 5, 7, 0, 0])
        self.assertEqual(sum(r["one_result"] != r["result"] for r in gaps), 1)
        pairs = [r for r in read("pairs") if r["phase"] == "check"]
        for r in pairs:
            self.assertEqual(int(r["near_tap"]), int(r["paired"])+int(r["apart"]))
        self.assertEqual(sum(int(r["apart"]) for r in pairs), 97)

    def test_clock_and_deviations(self):
        rows = read("minutes")
        self.assertEqual(len(rows), 504)
        counts = [dict(r, mark=int(r["mark"]), matched=int(r["matched"])) for r in rows]
        for omit in [None, *study.REGIONS]:
            self.assertEqual(study.choose(counts, omit), 45)
        for row in rows:
            self.assertEqual(row["chosen"], row["without_site"])
            self.assertEqual(row["chosen"] == "1", row["mark"] == "45")
        taps = read("taps")
        self.assertEqual(len(taps), 210)
        for r in taps:
            old, = [v for v in rows if v["chosen"] == "1" and v["issue"] == r["issue"]
                    and v["station"] == r["station"]]
            self.assertEqual(int(old["matched"])-int(r["lost"])+int(r["new"]), int(r["matched"]))
            self.assertTrue(int(old["stable"]) <= int(r["same"]) <= int(r["matched"]))
        chart.data(rows, taps)
        with self.assertRaises(ValueError):
            chart.data(rows, taps[:-1])
        self.assertEqual(chart.render(), chart.OUTPUT.read_text(encoding="utf8"))
        ET.fromstring(chart.render())
