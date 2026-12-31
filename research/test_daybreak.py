"""Synthetic morning checks and public consistency tests."""
import csv
from unittest import TestCase

from daybreak import HERE, calculate, counts, warning


class Daybreak(TestCase):
    def test_only_daytime_scores_but_destination_starts_at_noon(self):
        a,b = [60]*120,[80]*120
        net,check = calculate(a,b,100)
        self.assertEqual((net,check["wins"],check["misses"],check["limit"]),(37,5,[],100))
        for i in range(120):
            if not 9<=i%24<17:
                a[i],b[i] = 100,0
        self.assertEqual(calculate(a,b,100),(net,check))
        self.assertEqual(calculate(a,b,101)[1]["misses"],["daytime"])

    def test_thresholds_for_distance_and_a_bad_day(self):
        a,b = [55]*120,[82]*120
        b[24:48] = [45]*24
        net,x = calculate(a,b,100)
        self.assertGreater(net,5)
        self.assertEqual((x["misses"],x["worst"],x["index"]),(["daytime"],-10,1))
        b[33] = 44.999
        net,x = calculate(a,b,100)
        self.assertEqual(x["misses"],["daytime","worse-day"])
        self.assertEqual(x["limit"],None)

    def test_alert_hours_include_the_night_and_respect_start_and_review(self):
        before = [85]*120
        after = before.copy()
        after[23:25] = [30,30]
        self.assertTrue(warning(before,after,8))
        self.assertFalse(warning(before,after,24))
        after = before.copy()
        after[112:114] = [30,30]
        self.assertFalse(warning(before,after,9))
        after = before.copy()
        after[9:17] = [59]*8
        self.assertTrue(warning(before,after,8))
        after[9:17] = [60]*8
        self.assertFalse(warning(before,after,8))

    def test_overlapping_choices_count_once_per_forecast_window(self):
        a = dict(origin="a",target="b",index=0,update=1,date="d",points=("x","y"),
                 net=5,previous="late",status="eligible",morning=dict(misses=["daytime","worse-day"]))
        rows = [a,dict(a,origin="c"),dict(a,net=0,points=("z","y")),dict(status="outside")]
        r = counts(rows)
        self.assertEqual((r["moves"],r["eligible"],r["hours"],r["conflict"]),(4,3,2,2))
        self.assertEqual((r["windows"],r["conflict_windows"],r["routes"]),(2,1,2))
        self.assertEqual((r["distance_only"],r["daytime"],r["worse_day"]),(0,3,3))

    def test_public_denominators(self):
        with (HERE/"summary/stay_drives.csv").open(encoding="utf8") as f:
            original = {r["radius"]:int(r["drives"]) for r in csv.DictReader(f)
                        if r["period"]=="all" and r["group"]=="original"}
        with (HERE/"summary/daybreak.csv").open(encoding="utf8") as f:
            data = list(csv.DictReader(f))
        self.assertEqual(len(data),6)
        for radius,n in original.items():
            r,date,earlier = [x for x in data if x["radius"]==radius]
            self.assertEqual(int(r["moves"]),n)
            self.assertEqual(sum(int(r[k]) for k in ("outside","same","expired","warning","eligible")),n)
            for k in ("eligible","hours","daytime_pass","both","conflict","same_late_issue","late_next"):
                self.assertEqual(int(r[k]),int(date[k])+int(earlier[k]))
            self.assertEqual(int(r["hours"]),int(r["both"])+int(r["conflict"]))
            self.assertLessEqual(int(r["conflict_windows"]),int(r["conflict"]))
