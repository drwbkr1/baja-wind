"""Offline examples. No private reports needed."""
import io
from contextlib import redirect_stdout
from copy import deepcopy
import unittest

import checkins


def sample(k=1, minute=30):
    return dict(id=f"{k:032x}", scoreVersion=1, recorded=f"2026-12-20T19:{minute:02d}:00.000Z",
                localHour=11, offset="GMT-8", feel="tolerable", shelter="open", match="previous",
                camp=dict(name="Example", id="a", state="BC", precision="area"),
                prefs=dict(wind=5, gust=15, daytime=75),
                wind=dict(init="2026-12-20T00:00:00Z", fetched="2026-12-20T06:10:00Z",
                          target="2026-12-20T19:00:00Z", speedKmh=9*1.609344, gustKmh=20,
                          fromDeg=0, cellLat=26, cellLon=-113, score=80))


def export(*rows):
    return dict(version=1, rows=list(rows))


class CheckIns(unittest.TestCase):
    def test_moves_renames_and_private_counts(self):
        def pin(k, site, name):
            return dict(sample(k,k),camp=dict(id="spot-"+site*64,name=name,precision="pin",state="BC"))
        a,b,c = pin(1,"a","Example"),pin(2,"a","Renamed"),pin(3,"b","Renamed")
        reports = [export(a,b,c),export(c,sample(4))]
        total,rows = checkins.first_reports(reports)
        self.assertEqual(total,4)
        self.assertEqual([r["id"] for r in rows],[a["id"],c["id"],sample(4)["id"]])
        out = io.StringIO()
        with redirect_stdout(out):
            checkins.report(iter(reports))
        self.assertIn("Private pins · First reports 2",out.getvalue())
        self.assertIn("Listed camps · First reports 1",out.getvalue())
        self.assertNotIn("spot-",out.getvalue())
        self.assertNotIn("Renamed",out.getvalue())
        for field,value in [("id","spot-a"),("id","camp-"+"a"*32),("lat",26),("precision","site"),
                            ("photo","private"),("name","  "),("name","x"*91)]:
            with self.assertRaises(ValueError):
                checkins.validate(dict(a,camp={**a["camp"],field:value}))

    def test_newer_file_leaves_the_report_unmatched(self):
        report = dict(sample(), match="superseded", wind=None)
        _, counts, matches = checkins.summarize([export(report)])
        self.assertEqual(matches, {"superseded": 1})
        self.assertEqual(counts["day", "unmatched", "tolerable"], 1)

    def test_overlapping_exports_and_same_hour(self):
        early = dict(sample(1, 5), match="late", wind=None)
        later = sample(2)
        other = sample(3)
        other["camp"]["id"] = "b"
        data = [export(later, early), export(early, other)]
        n, counts, matches = checkins.summarize(data)
        self.assertEqual(n, 3)
        self.assertEqual(matches, dict(previous=1, late=1))
        self.assertEqual(counts["day", "unmatched", "tolerable"], 1)
        self.assertEqual(counts["day", "80+", "tolerable"], 1)
        self.assertEqual(checkins.summarize(data), checkins.summarize(reversed(data)))
        with self.assertRaises(ValueError):
            checkins.summarize([export(early, dict(early, feel="too_windy"))])

    def test_local_period_and_unrounded_score(self):
        a = sample()
        a["wind"].update(speedKmh=9.01*1.609344, score=79.95)
        b = dict(sample(2), recorded="2026-12-21T01:00:00.000Z", localHour=17, match="old", wind=None)
        _, counts, _ = checkins.summarize([export(a,b)])
        self.assertEqual(counts["day", "below 80", "tolerable"], 1)
        self.assertEqual(counts["other", "unmatched", "tolerable"], 1)

    def test_reject_mismatch(self):
        row = sample()
        for name, value in (("fetched", row["wind"]["target"]), ("fetched", row["recorded"]),
                            ("target", "2026-12-20T18:00:00Z"), ("fromDeg", 361),
                            ("gustKmh", -1), ("speedKmh", 9), ("score", 79.99),
                            ("speedKmh", float("nan"))):
            bad = deepcopy(row)
            bad["wind"][name] = value
            with self.assertRaises(ValueError):
                checkins.validate(bad)
        for name, value in (("offset", "GMT-7"), ("localHour", 12), ("match", "invalid"),
                            ("shelter", "other"), ("id", "a"), ("wind", None)):
            with self.assertRaises(ValueError):
                checkins.validate(dict(row, **{name:value}))

    def test_prints_aggregates(self):
        out = io.StringIO()
        with redirect_stdout(out):
            checkins.report([export(sample())])
        self.assertIn("1 unique check-ins", out.getvalue())
        for value in ("Example", "2026", "GMT", "-113", sample()["id"]):
            self.assertNotIn(value, out.getvalue())
