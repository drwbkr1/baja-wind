"""Run with python -S -m unittest discover -s research -p test_lead_study.py."""
import csv
from datetime import date
import unittest

import lead_study as study


class LeadStudy(unittest.TestCase):
    def test_whole_first_slot_and_late_tie(self):
        # One hour of gain, then a tie, then three hours ahead.
        here = [(40,40,[9]),(40,40,[9,10]),(40,40,[])]
        away = [(80,80,[9,10,11]),(80,80,[11]),(80,80,[12,13,14])]
        dates = ["first","second","third"]
        ref = dict(rows=[dict(date=d,stay=s,low=m,high=m)
                         for d,s,m in zip(dates,[1,3,3],[2,3,6])],
                   low=6,high=6,stay=3,earlyLead="third",lateLead="third")
        self.assertTrue(study.check([here,away],10,80,ref,dates))
        self.assertFalse(study.check([here,away],10,600,ref,dates))
        with self.assertRaises(ValueError):
            study.check([here,away],10,80,dict(ref,earlyLead="first"),dates)

    def test_repeat_hour_uses_the_correct_state_and_day(self):
        grid = dict(speed=[0]*216,gust=[0]*216)
        grid["speed"][33] = 20*1.609344  # Nov 1 09 UTC, second 1 AM in BC.
        grid["speed"][40] = 20*1.609344  # 8 AM in BC, 9 AM in BCS.
        run = dict(data={"x":grid},init="2026-10-31T00:00:00Z")
        def values(state):
            return study.days_at_point(run,dict(id="x",state=state),[date(2026,11,1)])[0]
        north,south = values("BC"),values("BCS")
        self.assertAlmostEqual(north[1],100-0.25*150/17)
        self.assertEqual((north[0],north[2][0]),(100,9))
        self.assertEqual((south[0],south[2][0]),(100-75/8,10))

    def test_weekly_counts_and_denominators(self):
        with study.REPORT.open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        keys = {(r["days"],r["setup"],r["road"],r["week"]) for r in rows}
        self.assertEqual((len(keys),len(rows)),(144,144))
        for r in rows:
            n = {k:int(v) for k,v in r.items() if k not in ("days","week","road","setup")}
            self.assertEqual(n["passed"],sum(n[k] for k in
                             ("day_one","day_two","day_three","day_four","day_five")))
            self.assertEqual(n["last_day"],n["day_three" if r["days"]=="3" else "day_five"])
            self.assertLessEqual(n["passed"],n["proposed"])
            self.assertLessEqual(n["repeat"]+n["no_net_gain"],n["passed"])
            self.assertLessEqual(n["repeat_review"],min(n["repeat"],n["review"]))
            self.assertEqual(n["repeat"],n["earlier"]+n["same"]+n["later"])
            self.assertLessEqual(n["cell_pairs"],n["pairs"])
            self.assertLessEqual(n["pairs"],n["passed"])
            if r["week"]!="all":
                continue
            part = [entry for entry in rows if entry["week"]!="all" and
                    all(entry[k]==r[k] for k in ("days","road","setup"))]
            self.assertEqual(len(part),8)
            for k in n:
                total = sum(int(x[k]) for x in part)
                if k in ("pairs","cell_pairs"):
                    self.assertLessEqual(n[k],total)
                else:
                    self.assertEqual(n[k],total)
