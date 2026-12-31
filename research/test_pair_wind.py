"""Offline checks with synthetic observations and aggregate public counts."""
import csv
from datetime import datetime
import unittest
import xml.etree.ElementTree as ET

import pair_pins as pins
import pair_wind as study
import pair_wind_chart as chart


class Wind(unittest.TestCase):
    def test_sides_angles_and_weather_without_labels(self):
        w = dict(speed=10,angle=360,init=datetime(2026,11,9),valid=datetime(2026,11,9,16))
        a = dict(land=True,ocean=[1]+[0]*15,horizon=[0]*8+[2]+[0]*7)
        b = dict(land=True,ocean=[0]*16,horizon=[0]*16)
        x,y = [study.features(w,{study.base.A:first,study.base.B:second}) for first,second in ((a,b),(b,a))]
        self.assertTrue(all(x[k]==y[k] for k in study.CLOCK))
        self.assertEqual(x["lead"],16)
        self.assertEqual(x["utc16"],1)
        self.assertEqual(x["sea"],10*15/16)
        self.assertEqual(x["reverse_hill"],20*15/16)
        self.assertAlmostEqual(x["mean_sea"],10*(1/3-1/16))
        for key in ("sea","hill","mean_sea","mean_hill","reverse_hill","reverse_sea"):
            self.assertEqual(x[key],-y[key])
        self.assertEqual(study.signed_gap(dict(intercept=1,coef={"lead":-.5}),x),-7)
        with self.assertRaises(ValueError):
            study.fit({}, {}, {})

    def test_three_readings_and_intervals(self):
        # SMN reports in 0.36 km/h increments, airport in whole knots.
        marks = {i:dict(mph=3.6/study.base.KMH) for i in (-10,0,10)}
        self.assertEqual(study.persistent(dict(knots=6,marks=marks)),1)
        self.assertEqual(study.persistent(dict(knots=0,marks=marks)),0)
        marks[10]["mph"] = 10.8/study.base.KMH
        self.assertEqual(study.persistent(dict(knots=6,marks=marks)),0)
        del marks[10]
        self.assertIsNone(study.persistent(dict(knots=6,marks=marks)))

    def test_signed_threshold_inclusive_and_missing_sensitivity(self):
        rows = [dict(actual=a,pred={"test":p},kept=k)
                for a,p,k in [(2,2,1),(2,-2,0),(-3,-2,None),(0,-3,0),(-2,1.99,-1)]]
        r = study.score(rows,"test")
        self.assertEqual([r[k] for k in ("large","called","hit","opposite","common","persistent","captured")],
                         [4,4,2,1,4,2,1])


class Pins(unittest.TestCase):
    def test_wrap_direction_and_second_map_disagreement(self):
        rays = [["3"*40]*16,["0"*40]*16]
        counts = [[90]*16,[30]*16]
        self.assertTrue(pins.holds(pins.detail((rays,counts),0,10)))
        counts[0][15] = 89
        case = pins.detail((rays,counts),0,10)
        self.assertEqual([t["from_sector"] for t in case["turns"]],[15,1])
        self.assertIsNone(case["turns"][0]["side"])
        self.assertFalse(pins.holds(case))
        self.assertTrue(pins.holds(pins.detail((rays,counts),0,1)))

    def test_reverse_is_separate_and_unusable_hours_excluded(self):
        def hours(sides):
            return [[{"utc":i,1:dict(side=s)} if s is not None else {"utc":i} for i,s in enumerate(sides)]]
        left = hours([1,0,1,-1,0,1,None])
        right = hours([1,-1,0,1,0,None,1])
        self.assertEqual(pins.transitions(left,right,1),dict(common=5,retained=1,new=1,lost=1,reversed=1,absent=1))
        left[0][0]["utc"] = 9
        with self.assertRaises(ValueError):
            pins.transitions(left,right,1)


class Public(unittest.TestCase):
    def read(self,path):
        with path.open(encoding="utf8",newline="") as f:
            return list(csv.DictReader(f))

    def test_ledger(self):
        study.check_design()
        rows = self.read(study.SUMMARY)
        self.assertEqual(len(rows),54)
        original = self.read(study.SUMMARY.with_name("shared_scores.csv"))
        code = {"shared":"shared","constant":"constant","hour":"hour","transfer":"both"}
        for k in study.METHODS:
            group = {r["group"]:r for r in rows if r["method"]==k}
            self.assertEqual(len(group),6)
            total = group["all"]
            weeks = [r for name,r in group.items() if name.startswith("2026-")]
            for field in ("n","large","called","hit","opposite","common","persistent","captured"):
                self.assertEqual(int(total[field]),sum(int(r[field]) for r in weeks))
            self.assertAlmostEqual(float(total["mae"]),sum(int(r["n"])*float(r["mae"]) for r in weeks)/151,places=5)
            if k in code:
                ref, = [r for r in original if r["method"]==code[k] and r["week"]=="all"
                        and r["targets"]=="1" and r["clock"]=="scheduled"]
                self.assertAlmostEqual(float(total["mae"]),float(ref["mae"]),places=4)
        for row in rows:
            self.assertLessEqual(int(row["hit"])+int(row["opposite"]),int(row["called"]))
            self.assertLessEqual(int(row["captured"]),min(int(row["persistent"]),int(row["hit"])))

    def test_figure(self):
        svg = chart.render()
        ET.fromstring(svg)
        self.assertEqual(svg,study.SUMMARY.with_suffix(".svg").read_text(encoding="utf8"))
        sides = self.read(study.SIDES)
        sides[-1]["called"] = "1"
        with self.assertRaises(ValueError):
            chart.series(self.read(study.SUMMARY),sides)

    def test_forecast_accounting(self):
        rows = self.read(pins.SUMMARY)
        self.assertEqual(len(rows),6)
        for km in ("1","10"):
            first,second,sectors = [r for r in rows if r["km"]==km]
            self.assertEqual(int(sectors["possible"]),48)
            for r in (first,second,sectors):
                self.assertLessEqual(int(r["holds"]),int(r["strong"]))
            retained = int(second["retained"])+int(second["reversed"])
            self.assertEqual(int(first["strong"]),retained+int(second["lost"]))
            self.assertEqual(int(second["strong"]),retained+int(second["new"]))
            self.assertEqual(int(second["common"]),retained+sum(int(second[k]) for k in ("new","lost","absent")))
