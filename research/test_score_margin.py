"""Synthetic cutoff arithmetic and checks on the public forecast tables."""
import csv
from math import isclose
import unittest
import score_margin as study


def row(index,gains,updated,km=5,key="a"):
    return dict(index=index, gain=gains[1], gains=gains, updated=updated,
                state="full" if updated is not None else "late", km=km, pair=(key,"b"),
                cells=(key,"c"), start=index, passed=False, first=True)


class TestScoreMargin(unittest.TestCase):
    def test_counts_unrounded_and_loses_first_morning_only_at_destination(self):
        gains = study.gains([79.99]*40,[80]*40)
        self.assertEqual(gains[0],[0,40,0])
        self.assertEqual(gains[3],[-3,37,0])
        self.assertEqual(gains[-1],[-8,32,0])
        scores = study.gains([74.99]*40,[75]*20+[85]*20)
        self.assertEqual(scores[3],[37,20,20])
        for home in ([],[0]*39,[float("nan")]*40):
            with self.assertRaises(ValueError):
                study.gains(home,[80]*40)

    def test_only_qualifying_openings(self):
        r = row(0,[6,4,5],1)
        with self.assertRaises(ValueError):
            study.classify([r])
        r["gain"] = 5
        with self.assertRaises(ValueError):
            study.classify([r])

    def test_overlap_and_equal_quota_before_missing_updates(self):
        rows = [row(0,[5,5,5],None,1),row(0,[0,5,2],6,2),row(0,[8,8,9],2,3),
                row(1,[9,5,7],4,2),row(1,[3,9,5],None,3),row(1,[5,8,3],2,4)]
        study.classify(rows)
        self.assertEqual([r["flag"] for r in rows],[False,True,False,False,True,True])
        self.assertEqual([r["smallest"] for r in rows],[True,False,False,True,False,True])
        s = study.describe(rows)
        self.assertEqual((s["lower"],s["higher"],s["both"],s["gone"]),(2,2,1,1))
        self.assertEqual((s["measured"],s["lost"],s["retained"],s["late"]),(4,3,1,2))
        self.assertEqual(study.describe([])["omit_loss_low"],"")

    def test_same_opening_gain_and_issue(self):
        rows = [row(0,[4,5,5],8),row(0,[5,5,5],4),row(0,[7,5,5],6),
                row(0,[3,6,7],2),row(1,[4,5,4],2),row(1,[5,5,7],None)]
        study.classify(rows)
        self.assertEqual(study.support(rows),dict(strata=1,weight=1,flag_loss=0,other_loss=0.5))
        self.assertEqual(study.support(rows[3:])["other_loss"],"")

    def test_published_partitions(self):
        with (study.HERE/"summary/score_margin.csv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        data = {(r["group"],int(r["first"]),r["view"]):r for r in rows}
        self.assertEqual(len(data),len(rows))
        self.assertEqual(len(data),31)
        for (group,first,view),r in data.items():
            n = int(r["n"])
            self.assertEqual(n,sum(int(r[k]) for k in ("end","missing","late","grid","measured")))
            self.assertEqual(int(r["measured"]),int(r["lost"])+int(r["retained"]))
            self.assertEqual(int(r["flag"]),int(r["lower"])+int(r["higher"])-int(r["both"]))
            if view=="all":
                for k in ("n","flag","lower","higher","both","gone","measured","lost","retained"):
                    self.assertEqual(int(r[k]),sum(int(data[group,first,v][k]) for v in ("flag","clear")))
        for group,exclusive in (("flag","flag_only"),("smallest","smallest_only")):
            for k in ("n","lost","measured"):
                self.assertEqual(int(data["all",0,group][k]),
                                 sum(int(data["all",0,v][k]) for v in ("both",exclusive)))
        self.assertEqual(data["passed",0,"flag"]["n"],"0")
        self.assertEqual(data["all",0,"all"]["n"],"168")
        with (study.HERE/"summary/score_support.csv").open(encoding="utf8") as f:
            shared, = csv.DictReader(f)
        self.assertEqual(int(shared["weight"]),11)
        self.assertTrue(isclose(float(shared["flag_loss"]),7/22,abs_tol=1e-6))
