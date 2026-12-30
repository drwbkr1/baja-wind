"""Synthetic weather and public aggregates. No private archive required."""
import csv
from datetime import timedelta
import itertools
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import drive_update as study
import drive_update_chart as chart


def trip(origin, destination, old=5, new=5, issue=1):
    return dict(init=issue, origin=origin, target=destination,
                decisions={"prob":{"raw":study.policies(old,new)}})


def hour(station, passed, count=6, clock=12, issue=1):
    return dict(station=station, passed=passed, n=count, hour=clock, day=1, init=issue)


def score(cases, group):
    return study.travel(cases, group, "prob", "raw")


class PairedDrive(unittest.TestCase):
    def test_strict_local_receipt_check(self):
        t = study.wm.LAST + study.DAY
        for region, cutoff in (("north",16),("south",15)):
            self.assertFalse(study.on_time(t,t+5*study.HOUR,region))
            self.assertTrue(study.on_time(t,t+6*study.HOUR,region))
            last = t + cutoff*study.HOUR
            self.assertTrue(study.on_time(t,last-timedelta(seconds=1),region))
            self.assertFalse(study.on_time(t,last,region))
        self.assertTrue(study.on_time(t,t+15*study.HOUR,"north"))
        self.assertFalse(study.on_time(t,t+17*study.HOUR,"north"))

    def test_only_weather_changes_on_the_new_issue(self):
        mon = study.two.TEST[0]
        t = mon + study.DAY + 17*study.HOUR
        grid = {"time":[""]*168, "wind_speed_10m":[0]*168, "wind_direction_10m":[0]*168}
        grid["time"][17] = t.isoformat(timespec="minutes")
        grid["wind_speed_10m"][17] = 10*study.lh.KMH
        grid["wind_direction_10m"][17] = 90
        features = dict(day=1,speed=0,east=0,hill=0,sea=0,**{f"local{h}":int(h==9) for h in range(9,17)})
        r = dict(init=mon, valid=t, day=1, hour=9, x=features)
        with patch.object(study.lh.study.exposure, "anomalies", return_value=(.5,.2)):
            out = study.replace_wind(r,grid,None)
        self.assertEqual((out["wind_init"],out["valid"]),(mon+study.DAY,t))
        self.assertEqual((out["angle"],out["speed"],out["x"]["east"],out["x"]["hill"]),(90,10,-10,5))
        self.assertEqual((out["x"]["day"],out["x"]["local9"],r["x"]["speed"]),(1,1,0))
        for wrong in (dict(r,passed=0),dict(r,valid=t+study.HOUR),dict(r,init=study.archive.LOCK)):
            with self.assertRaises(ValueError):
                study.replace_wind(wrong,grid,None)

    def test_four_transitions_and_exact_threshold(self):
        for a,b in itertools.product([4.99,5], repeat=2):
            self.assertEqual(study.policies(a,b),
                             {"keep":a==5,"replan":b==5,"confirm":min(a,b)==5})

    def test_travel_loses_destination_morning_but_staying_keeps_it(self):
        rows = [hour("A",6,clock=9),hour("A",0),hour("B",6,clock=11),hour("B",4)]
        r = score([trip("A","B",4,5)],rows)
        self.assertEqual((r["keep_calls"],r["confirm_calls"],r["replan_calls"]),(0,0,1))
        self.assertAlmostEqual(r["add_low"],-2/6)
        self.assertAlmostEqual(r["change_cost_high"],-2/6-5)
        self.assertEqual(r["replan_short"],1)

    def test_six_reports_count_as_one_hour_and_missing_is_unknown(self):
        rows = [hour(k,0,clock=9) for k in "AB"] + [hour("A",0)]
        rows += [hour("B",6,clock=h) for h in range(12,17)]
        r = score([trip("A","B",5,4)],rows)
        self.assertEqual((r["keep_met"],r["confirm_missed"],r["cancel_low"],r["change_cost_high"]),
                         (1,1,-5,0))
        rows[-1] = hour("B",5,5,16)
        r = score([trip("A","B",5,4)],rows)
        self.assertEqual((r["keep_unresolved"],r["replan_missed"]),(1,0))
        self.assertAlmostEqual(r["change_high"],-29/6)
        self.assertAlmostEqual(r["cancel_cost_high"],1/6)

    def test_unknown_shared_reports_match_exhaustive_completions(self):
        # B is both a destination and an origin. Each unknown reading has one state.
        rows = [hour(k,0,clock=10) for k in "ABC"]+[hour(k,3,5) for k in "ABC"]
        trips = [trip("A","B",4,5),trip("B","C",4,5),trip("A","C",5,4)]
        result = score(trips,rows)
        possible = []
        for a,b,c in itertools.product([3,4],repeat=3):
            new = b-a+c-b
            old = c-a
            possible.append((new-old)/18)
        self.assertEqual((min(possible),max(possible)),(result["change_low"],result["change_high"]))
        self.assertLess(result["replan_low"],0)
        self.assertGreater(result["keep_high"],0)
        self.assertAlmostEqual(result["change_cost_low"],-5/3)

    def test_missing_readings_in_distinct_weeks_cannot_cancel(self):
        rows = [hour(k,0,clock=h,issue=i) for i in (1,2) for k in "AB" for h in (9,12)]
        for r in rows:
            if r["station"]=="B" and r["hour"]==12:
                r["n"] = 0
        result = score([trip("A","B",5,4,1),trip("A","B",4,5,2)],rows)
        self.assertEqual((result["change_low"],result["change_high"]),(-.5,.5))

    def test_complete_hours_only_for_brier(self):
        partial = hour("A",0,0)
        current = dict(hour("A",3),prob={"raw":1},update={"prob":{"raw":0}})
        r = study.accuracy([partial,current],"prob","raw")
        self.assertEqual((r["complete"],r["missing_reports"],r["monday_brier"],r["tuesday_brier"]),(1,6,.5,.5))


class PublicTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (chart.SUMMARY/"drive_update.csv").open(encoding="utf8") as stream:
            cls.rows = list(csv.DictReader(stream))

    def test_accounting_and_unchanged_references(self):
        self.assertEqual(len(self.rows),216)
        for r in self.rows:
            n = int(r["starts"])
            for name in study.POLICIES:
                called = int(r[name+"_calls"])
                self.assertEqual(called,sum(int(r[name+"_"+k]) for k in ("met","short","unresolved")))
                self.assertLessEqual(called+int(r[name+"_missed"]),n)
                self.assertLessEqual(int(r["confirm_calls"]),called)
            for a,b,name in study.CHANGES:
                self.assertLessEqual(float(r[name+"_low"]),float(r[name+"_high"]))
                cost = (int(r[a+"_calls"])-int(r[b+"_calls"]))*5/n
                for bound in ("_low","_high"):
                    self.assertAlmostEqual(float(r[name+bound])-cost,float(r[name+"_cost"+bound]),5)
            if r["method"] in ("donor_rate","local_rate"):
                self.assertEqual(r["monday_brier"],r["tuesday_brier"])
                self.assertEqual((float(r["change_low"]),float(r["change_high"])),(0,0))

    def test_svg_and_missing_or_duplicate_methods(self):
        self.assertEqual(ElementTree.fromstring(chart.draw(self.rows)).get("role"),"img")
        for rows in (self.rows[1:],self.rows+self.rows[:1]):
            with self.assertRaises(ValueError):
                chart.draw(rows)


if __name__ == "__main__":
    unittest.main()
