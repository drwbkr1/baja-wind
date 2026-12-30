"""Public checks for the shared forecast replay. No private atlas required."""
import csv
from datetime import datetime, timedelta
import unittest

import shared_wind as sw


class SharedWind(unittest.TestCase):
    def test_strict_overlap(self):
        def fc(hour,minute):
            return dict(init=f"2026-12-29T{hour:02d}:00:00Z",fetched=minute)
        a = fc(0,"2026-12-29T09:10:00Z")
        self.assertEqual(sw.overlap(a,None),"missing")
        self.assertEqual(sw.overlap(None,None),"missing")
        self.assertEqual(sw.overlap(a,fc(12,"2026-12-29T23:59:59Z")),"overlap")
        self.assertEqual(sw.overlap(a,fc(12,"2026-12-30T00:00:00Z")),"late")
        with self.assertRaises(ValueError):
            sw.overlap(a,a)

    def test_review_crossing_midnight_and_five_pm_cutoff(self):
        a,b = [69]*120,[69]*120
        b[23:25] = [39,39]
        self.assertEqual(sw.warning(a,b),"consecutive")
        b[23:25] = [40,40]
        self.assertEqual(sw.warning(a,b),"")
        b[112:114] = [38,38]
        self.assertEqual(sw.warning(a,b),"")
        b[111] = 39
        self.assertEqual(sw.warning(a,b),"consecutive")

    def test_daily_average_and_first_trigger(self):
        a,b = [80]*120,[80]*120
        b[9:17] = [60]*8
        self.assertEqual(sw.warning(a,b),"")
        b[16] = 59
        b[22:24] = [15,15]
        self.assertEqual(sw.warning(a,b),"daytime")
        b[10:12] = [15,15]
        self.assertEqual(sw.warning(a,b),"consecutive")
        with self.assertRaises(ValueError):
            sw.warning(a,b[:-1])

    def test_window_uses_original_destination_and_counts_every_search(self):
        row = dict(index=1,origin=1,old="move",next="move",first=2,second=3,
                   warning="daytime",before=[2]*5,after=[1]*5)
        other = dict(row,origin=2,old="stay")
        same = {(1,1):"one",(1,2):"one"}
        got = sw.counts([row,other],same)
        self.assertEqual((got["added"],got["redirected"],got["lost_five"]),(1,1,2))
        self.assertEqual((got["warnings"],got["warnings_same_target"]),(2,0))
        self.assertEqual((got["distinct_windows"],got["distinct_warnings"]),(1,1))
        with self.assertRaises(ValueError):
            sw.counts([row,dict(other,warning="")],same)

    def test_all_slots_and_sums_against_archived_receipt_table(self):
        def read(name):
            with (sw.HERE/"summary"/name).open(encoding="utf8",newline="") as f:
                return list(csv.DictReader(f))
        total,*rows = read("shared_wind.csv")
        self.assertEqual(total["later_init_utc"],"all")
        self.assertEqual(len(rows),24)
        received = {r["issue_utc"] for r in read("weather_retry.csv")}
        prior = datetime(2026,12,17,12)
        for r in rows:
            stamp = lambda t:t.isoformat()+"Z"
            next_run = prior+timedelta(hours=12)
            self.assertEqual(r["later_init_utc"],stamp(next_run))
            self.assertIn(r["status"],("missing","late","overlap"))
            self.assertEqual(r["status"]=="missing",not {stamp(prior),stamp(next_run)}<=received)
            prior = next_run
            n = lambda k:int(r[k])
            self.assertEqual(n("searches"),32*int(r["status"]=="overlap"))
            for prefix in ("old","new"):
                self.assertEqual(n("watch")+n(prefix+"_move")+n(prefix+"_stay"),n("searches"))
            self.assertEqual(n("old_move")+n("added")-n("withdrawn"),n("new_move"))
            self.assertEqual(n("warnings"),n("first_daytime")+n("first_consecutive"))
            self.assertLessEqual(n("distinct_warnings"),n("warnings"))
            self.assertLessEqual(n("distinct_warnings"),n("distinct_windows"))
            self.assertLessEqual(n("distinct_windows"),n("searches"))
            self.assertLessEqual(n("lost_five")+n("gained_five"),n("searches"))
        previous = read("daylight_receipts.csv")
        self.assertEqual(sum(int(r["before_received_expiry"]) for r in previous),
                         sum(r["status"]=="overlap" for r in rows))
        for k in list(total)[2:]:
            self.assertEqual(int(total[k]),sum(int(r[k]) for r in rows))


if __name__=="__main__":
    unittest.main()
