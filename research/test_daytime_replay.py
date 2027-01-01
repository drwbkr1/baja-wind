"""Synthetic and aggregate checks for the travel-day replay."""
import csv
from datetime import datetime
from unittest import TestCase

from daytime_replay import OUTPUT, TIMES, on_dates, remaining, summarize, warning


class DaytimeReplay(TestCase):
    def test_warning_uses_whole_remaining_window_with_at_least_three_scores(self):
        prior,now = [90]*120,[90]*120
        now[14:17] = [55]*3
        self.assertTrue(warning(prior,now,14))
        self.assertFalse(warning(prior,now,15))
        now[17:19] = [30,30]
        self.assertTrue(warning(prior,now,15))
        self.assertFalse(warning(prior,now,18))

    def test_later_run_has_no_early_morning_scores(self):
        grid = {"speed":[10]*216,"gust":[None]+[15]*215}
        run = {"init":"2026-12-18T12:00:00Z","hours":216,"data":{"x":grid}}
        scores = on_dates(run,{"id":"x","state":"BCS"},datetime(2026,12,18))
        self.assertEqual(len(scores),120)
        self.assertEqual(scores[:6],[None]*6)
        self.assertTrue(all(v is not None for v in scores[6:]))
        self.assertEqual([remaining(scores,i) for i in (9,10,17,113)],[40,39,32,0])
        scores[9:11] = [79.999,80]
        self.assertEqual(remaining(scores,9),39)

    def test_only_same_issue_shortfalls_count_as_retained(self):
        short = dict(misses=["daytime"])
        plan = dict(update=2,morning=short)
        r = dict(state="available",window="x",i=2,early=5,morning=short)
        rows = [(plan,r),(dict(plan,update=1),r),({},dict(r,window="y",early=4)),
                (plan,dict(state="late")),({},dict(state="outside"))]
        counts = summarize(rows)
        self.assertEqual((counts["moves"],counts["available"],counts["short"]),(5,3,3))
        self.assertEqual((counts["prior_short"],counts["same_short"]),(3,1))
        self.assertEqual((counts["windows"],counts["conflict_windows"],counts["with_hours"]),(2,1,2))

    def test_all_original_moves_accounted_for_at_each_opening(self):
        with OUTPUT.with_name("daybreak.csv").open(encoding="utf8") as f:
            prior = {r["radius"]:r for r in csv.DictReader(f) if r["receipt"]=="all"}
        with OUTPUT.open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([(r["radius_km"],r["origin_time"]) for r in rows],
                         [(km,t) for km in prior for t in TIMES])
        for r in rows:
            p = prior[r["radius_km"]]
            n = {k:int(v) for k,v in r.items() if k!="origin_time"}
            self.assertEqual(n["moves"],int(p["moves"]))
            self.assertEqual(n["moves"],sum(n[k] for k in
                ("outside","expired","same","warning","late","unavailable","available")))
            self.assertEqual(n["prior_short"],int(p["eligible"])-int(p["daytime_pass"]))
            self.assertLessEqual(n["same_short"],min(n["prior_short"],n["short"]))
            self.assertTrue(n["conflict_windows"]<=n["windows"]<=n["available"])
            self.assertTrue(n["conflict_windows"]<=n["with_hours"]<=n["short"]<=n["available"])
