"""Departure replay checks using public results and synthetic data only."""
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import unittest

import departure_study as d


class Departure(unittest.TestCase):
    def test_local_clocks_and_whole_hours(self):
        north = dict(id="s", state="BC")
        south = dict(id="s", state="BCS")
        for site, expected in [(north, (1, 1)), (south, (1, 2))]:
            self.assertEqual(tuple(d.local(d.CHANGE + timedelta(hours=i), site).hour
                                   for i in (-1, 0)), expected)
        start = datetime(2026, 11, 6, tzinfo=timezone.utc)
        run = dict(init=start.isoformat(), data={"s": dict(speed=[0]*216, gust=[0]*216)})
        dates = [start.date() + timedelta(days=i) for i in range(3)]
        check = start + timedelta(hours=17, minutes=30)
        for site, first in [(north, 10), (south, 11)]:
            h, totals = d.count_hours(site, run, dates, check)
            self.assertEqual(h, first)
            self.assertEqual(totals, {i: 33-i for i in range(first, 18)})
        run["data"]["s"]["gust"][20] = 50*1.609344  # Noon in the north.
        _, totals = d.count_hours(north, run, dates, check)
        self.assertEqual([totals[h] for h in d.SETUP], [20, 18, 16])

    def test_warnings_and_different_causes_of_loss(self):
        def drive(saved, latest, flag=None):
            times = [dict(hour=h, saved=saved, latest=v) for h, v in zip(d.SETUP, latest, strict=True)]
            return dict(week="w", kind="move", origin="x", target="y",
                        alarm={"site": flag} if flag else None, setups=None if flag else times,
                        before=dict(review=False, outcome="conditional", noon="enough"),
                        original=dict(stay=5), current=dict(stay=6))
        summary = d.summary([drive(8, [8, 7, 6]), drive(7, [9, 8, 7]),
                             drive(9, [9, 9, 7]), drive(9, [9]*3, "x"), drive(9, [9]*3, "y")])
        self.assertEqual([summary[k] for k in ("pairs", "home_review", "away_review", "checked")],
                         [1, 1, 1, 3])
        self.assertEqual([summary[k] for k in ("lost_update", "gained_update", "noon", "lost_at_15",
                                               "lost_at_17", "prior_only")], [1, 1, 2, 1, 2, 1])

    def test_design_and_public_accounting(self):
        design = (d.HERE/"departure_design.md").read_text(encoding="utf8")
        self.assertEqual(sha256(design.encode()).hexdigest(), d.DESIGN)
        with d.REPORT.open(encoding="utf8") as stream:
            rows = list(csv.DictReader(stream))
        table = {(r.pop("week"), r.pop("opening")): {k: int(v) for k, v in r.items()}
                 for r in rows}
        self.assertEqual(len(rows), 36)
        self.assertEqual(len(table), 36)
        for (week, day), r in table.items():
            parts = [(w, s) for (w, k), s in table.items() if "all" not in (w, k)
                     and week in (w, "all") and day in (k, "all")]
            self.assertEqual(r["starts"], 23*len(parts))
            self.assertEqual(r["starts"], r["stay"]+r["watch"]+r["moves"])
            self.assertEqual(r["moves"], r["checked"]+r["home_review"]+r["away_review"])
            self.assertEqual(r["checked"], r["prior_full"]+r["prior_conditional"]+r["prior_short"])
            self.assertEqual(r["noon"], r["saved_noon"]-r["lost_update"]+r["gained_update"])
            self.assertEqual(r["prior_noon"], r["prior_and_noon"]+r["prior_only"])
            self.assertEqual(r["noon"], r["prior_and_noon"]+r["noon_only"])
            self.assertEqual(r["checked"], r["prior_noon"]+r["noon_only"]+r["neither"])
            self.assertLessEqual(r["kept_at_17"], r["kept_at_15"])
            for h in ("15", "17"):
                self.assertEqual(r["noon"], r["lost_at_"+h]+r["kept_at_"+h])
            self.assertEqual(r["weeks"], len({w for w, s in parts if s["moves"]}))
            self.assertLessEqual(r["pairs"], r["moves"])
            for field in r.keys()-{"pairs", "weeks"}:
                self.assertEqual(r[field], sum(s[field] for _, s in parts))
        primary = table["all", "tue"]
        self.assertEqual([primary[k] for k in ("starts", "moves", "checked", "prior_noon",
                                               "noon", "kept_at_15")], [184, 10, 9, 5, 9, 7])


if __name__ == "__main__":
    unittest.main()
