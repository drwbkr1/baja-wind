"""Synthetic and public-table checks for arrival day. No station inputs needed."""
from hashlib import sha256
from html import unescape
from itertools import product
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import afternoon_view as view
import first_afternoon as study
import sites


def schedule(name):
    return {(d,h):(name,24*d+h) for d in range(1,6) for h in range(9,17)}


class ArrivalDay(unittest.TestCase):
    def setUp(self):
        self.a,self.b = schedule("a"),schedule("b")
        self.w = study.windows(self.a,self.b)

    def test_forecast_freeze_precedes_labels(self):
        design = (study.HERE/"first_afternoon_design.md").read_text(encoding="utf8")
        self.assertEqual(sha256(design.encode()).hexdigest(),study.DESIGN)
        with patch.object(study.prior,"matched_hours") as join:
            with self.assertRaises(ValueError):
                study.observed([],([],[],[],{}))
            join.assert_not_called()

    def test_two_clocks_and_boundary(self):
        self.assertEqual([len(self.w[k]) for k in study.PARTS],[3,10,13,16,64,77])
        self.assertEqual(self.w["first"],self.w["morning"]|self.w["afternoon"])
        self.assertEqual(self.w["trip"],self.w["first"]|self.w["later"])
        for h in range(9,17):
            self.assertEqual(self.w["first"][self.a[1,h]],-1)
            self.assertEqual(self.w["first"].get(self.b[1,h]),1 if h>=12 else None)
            self.assertEqual(self.w["full"][self.b[1,h]],1)
            self.assertEqual(self.w["later"][self.b[2,h]],1)
        for bad in (self.a,dict(list(self.b.items())[1:]),self.b|{(1,9):("b",34)},
                    self.b|{(2,9):("b",33)},self.b|{(1,17):("b",41)}):
            with self.assertRaises(ValueError):
                study.windows(self.a,bad)

    def test_loss_on_arrival_and_exact_five_hour_hit(self):
        # Three calm hours at home before noon, two away after noon and six the next day.
        values = {k:(0,0) for k in [*self.a.values(),*self.b.values()]}
        for h in range(9,12):
            values[self.a[1,h]] = values[self.b[1,h]] = (6,0)
        for h in range(12,14):
            values[self.b[1,h]] = (6,0)
        for h in range(9,15):
            values[self.b[2,h]] = (6,0)
        rows = [dict(weights=self.w)]
        self.assertEqual(study.joint(rows,values),dict(hit=1,open_hit=0,loss=0,
                         calmer_but_behind=1,setup_flip=1,hit_after_loss=1))
        values[self.b[2,14]] = (5,1)
        self.assertEqual(study.combined(rows,"trip",values),(29,30))
        self.assertEqual(study.joint(rows,values)["open_hit"],1)
        self.assertEqual(study.joint(rows,values)["hit_after_loss"],0)

    def test_reverse_drive_shares_missing_readings(self):
        rows = [dict(weights=self.w),dict(weights=study.windows(self.b,self.a))]
        vals = {k:(0,6) for k in self.w["full"]}
        self.assertEqual(study.measurements(rows,"afternoon",vals),
                         dict(low6=0,high6=0,better=0,worse=0,tied=0,unclear=2))
        self.assertEqual(study.combined(rows,"first",vals),(-36,0))

    def test_paired_errors_against_all_missing_report_combinations(self):
        def drive(x,y,a,b):
            return dict(weights={"first":{x:-1,y:1}},
                        forecast={"tuesday":{"raw":{"first":a}},"monday":{"raw":{"first":b}}})
        rows = [drive("a","b",1,-1),drive("b","a",2,0),drive("a","c",-0.5,0.25)]
        vals = {"a":(3,2),"b":(1,3),"c":(3,1)}
        spec = ("first",("tuesday","raw"),("monday","raw"))
        self.assertEqual(study.mse_change([],vals,*spec),("",""))
        self.assertEqual(study.mse_change(rows[:2],vals,*spec),(2,2))
        scores = []
        for u in product((0,1),repeat=6):
            a,b,c = (3+sum(u[:2]))/6,(1+sum(u[2:5]))/6,(3+u[5])/6
            y = (b-a,a-b,c-a)
            def err(pred):
                return sum((p-z)**2 for p,z in zip(pred,y,strict=True))/3
            scores.append(err((1,2,-.5))-err((-1,0,.25)))
        lo,hi = study.mse_change(rows,vals,*spec)
        self.assertAlmostEqual(lo,min(scores))
        self.assertAlmostEqual(hi,max(scores))

    def test_all_public_comparisons(self):
        data = view.build()
        self.assertEqual(set(data),{"_".join(key) for key in
                         product(("all","north","south"),study.RUNS,study.METHODS)})
        sample = data["all_monday_raw"]
        self.assertEqual(sample["original"]["views"]["first"][1:],[-17,-3,6,6,2,0])
        self.assertEqual(sample["original"]["views"]["afternoon"][1:],[94,102,8,4,2,0])
        self.assertEqual(sample["changes"]["trip"],[76,132])
        self.assertEqual(sample["plus_one"]["moves"],10)
        self.assertGreater(sample["revision"][0],0)
        self.assertLess(data["south_monday_geography"]["terrain"][1],0)
        self.assertGreater(data["north_monday_geography"]["terrain"][0],0)
        self.assertNotIn("revision",data["all_monday_planner"])
        blank = data["all_monday_donor_rate"]["original"]
        self.assertEqual(blank["views"]["first"],[None,0,0,0,0,0,0])

    def test_public_validation_and_render(self):
        row = dict(moves="1",low6="0",high6="0",better="0",worse="0",
                   tied="1",unclear="0",predicted="0")
        for bad in (dict(tied="2"),dict(high6="-1"),dict(low6="-31"),dict(predicted="nan")):
            with self.assertRaises(ValueError):
                view.series(row|bad,1,(-5,5))
        self.assertEqual(view.populated(),view.PAGE.read_text(encoding="utf8"))
        self.assertEqual(unescape(sites.research_page(view.PAGE)),view.populated())
        self.assertEqual(view.chart(),view.OUTPUT.read_text(encoding="utf8"))
        self.assertTrue(ElementTree.fromstring(view.chart()).find("{*}desc").text)


if __name__=="__main__":
    unittest.main()
