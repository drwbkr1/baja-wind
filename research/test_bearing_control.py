"""Public checks for the rotation experiment. No spatial packages or archive required."""
from collections import Counter
import csv
from math import fsum
from statistics import mean
import unittest
import xml.etree.ElementTree as ET

import bearing_control as study
import bearing_control_chart as chart


def read(name):
    with (chart.ROOT/(name+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


class Controls(unittest.TestCase):
    def test_direction_wrap_and_ties(self):
        self.assertEqual([study.compass(d,0) for d in (0,11.24,11.25,348.75,360)],[0,0,1,0,0])
        self.assertEqual(study.compass(270,8),4)
        for angle,step in ((-1,0),(361,0),(0,-1),(0,16),(90,1.5)):
            with self.assertRaises(ValueError):
                study.compass(angle,step)

    def test_rotating_profile_leaves_vector_alone(self):
        profiles = {"a":dict(horizon=list(range(16)),ocean=[0,1]*8)}
        x = dict(speed=2,east=-2,north=0,hill=-7,sea=-1,reverse_hill=9,reverse_sea=-1)
        r = dict(station="a",speed=2,angle=90,x=x)
        shifted, = study.geography([r],profiles)
        self.assertEqual(shifted["hill"],[2*i-15 for i in [*range(4,16),0,1,2,3]])
        self.assertEqual(shifted["sea"],[-1,1]*8)
        self.assertEqual((x["east"],x["hill"]),(-2,-7))
        for patch in (dict(east=2),dict(reverse_hill=-7),dict(speed=1)):
            with self.assertRaises(ValueError):
                study.geography([dict(r,x=dict(x,**patch))],profiles)

    def test_unordered_but_missing_bounds_can_be_asymmetric(self):
        def row(a,b,**kw):
            return dict(valid=10,origin=a,target=b,counts=Counter(kw))
        calendar = {(s,10):(1,2,9) for s in ("a","b")}
        a = row("a","b",gain=2,loss=1,calm=1,open=2)
        b = row("b","a",gain=1,loss=2,calm=1,ruled_out=2)
        r, = study.unique([b,a],calendar)
        self.assertEqual((r["n"],r["signed"],r["unequal"]),(4,1,3))
        for rows in ([a],[a,b,a],[a,dict(b,counts=a["counts"])]):
            with self.assertRaises(ValueError):
                study.unique(rows,calendar)
        calendar["a",10] = (1,2,10)
        with self.assertRaises(ValueError):
            study.unique([a,b],calendar)

    def test_error_parts_equal_direct_minute_calculation(self):
        sample = [("A",1,[1,1,-1],.2),("A",1,[0,1],.7),("A",2,[1],-.3),
                  ("B",1,[-1,0],.1),("B",2,[],0)]
        values = []
        rows = []
        for pair,slot,ys,p in sample:
            rows.append(study.residual(dict(pair=pair,slot=slot,n=len(ys),signed=sum(ys),
                                            unequal=sum(abs(y) for y in ys)),p))
            values.extend(p-y for y in ys)
        got = study.decompose(rows)
        self.assertEqual(got["matched"],8)
        self.assertAlmostEqual(got["mse"],mean(v*v for v in values))
        self.assertAlmostEqual(got["pair_bias"],(6*mean(values[:6])**2+2*mean(values[6:])**2)/8)
        self.assertAlmostEqual(got["week_variation"],
            (3*(mean(values[:3])-mean(values[:5]))**2+2*(mean(values[3:5])-mean(values[:5]))**2)/8)
        self.assertAlmostEqual(got["within_hour"],(8/3+.5+.5)/8)
        self.assertAlmostEqual(got["mse"],sum(got[k] for k in ("pair_bias","slot_variation",
                                                              "week_variation","within_hour")))
        with self.assertRaises(ValueError):
            study.decompose(rows[-1:])

    def test_missing_origin_cancels_when_the_destination_changes(self):
        hours = [dict(init=1,station=k,day=1,hour=h,n=n,passed=n)
                 for k,n in (("A",0),("B",6),("C",5)) for h in (9,12)]
        starts = [dict(origin="A",target=k,init=1) for k in "BC"]
        calls = [dict(reverse=True,geography=False),dict(reverse=False,geography=True)]
        r = study.decisions(starts,calls,hours,"reverse")
        self.assertEqual(r["changed"],2)
        self.assertEqual((r["low"],r["high"]),(-.5,.5))
        self.assertEqual((r["vs_upwind_low"],r["vs_upwind_high"]),(0,1/12))

    def test_reference_errors_and_complete_sweep(self):
        original = {(r["donors"],r["method"]):r for r in read("evidence_models") if r["sample"]=="all"}
        rows = read("bearing_scores")
        expected = {(d,i,m) for d in ("all","omit") for i in study.ISSUES for m in study.METHODS}
        self.assertEqual(len(rows),108)
        for r in rows:
            d,i,m = r["donors"],r["issue"],r["method"]
            expected.remove((d,i,m))
            self.assertEqual(int(r["matched"]),4260)
            self.assertEqual(int(r["full_marks"]),3900)
            if (d,m) in original:
                self.assertEqual(r["mse"],original[d,m][i])
            self.assertAlmostEqual(float(r["mse"]),fsum(float(r[k]) for k in
                ("pair_bias","slot_variation","week_variation","within_hour")),delta=2.6e-6)
            if m in study.TURNS:
                self.assertEqual(float(r["turn_deg"]),22.5*study.TURNS[m][0])
        self.assertFalse(expected)
        self.assertEqual(len({r["within_hour"] for r in rows}),1)

    def test_public_pair_and_week_totals(self):
        groups = read("bearing_groups")
        self.assertEqual(len(groups),90)
        for row in read("bearing_scores"):
            if row["donors"]!="all" or row["method"] not in study.FOCUS:
                continue
            for field,n in (("pair",4),("week",5)):
                subset = [r for r in groups if r["level"]==field and
                          all(row[k]==r[k] for k in ("method","issue"))]
                self.assertEqual(len({r["subset"] for r in subset}),n)
                self.assertEqual(sum(int(r["matched"]) for r in subset),4260)
                for g in subset:
                    fraction = int(g["matched"])/4260
                    self.assertAlmostEqual(float(row["mse"]),fraction*float(g["mse"])+
                                           (1-fraction)*float(g["without_mse"]),delta=1.1e-6)

    def test_public_decisions_match_previous_replay(self):
        refs = {r["method"]:r for r in read("drive_update") if
                r["issue"]==r["sector"]==r["donors"]=="all"}
        rows = read("bearing_drives")
        self.assertEqual(len(rows),108)
        for r in rows:
            self.assertEqual(int(r["starts"]),40)
            self.assertEqual(int(r["calls"]),sum(int(r[k]) for k in ("met","short","unresolved")))
            self.assertLessEqual(float(r["vs_upwind_low"]),float(r["vs_upwind_high"]))
            if r["donors"]=="all" and r["method"] in refs:
                prefix = "keep_" if r["issue"]=="monday" else "replan_"
                for k in ("calls","met","short","unresolved","missed","low","high"):
                    self.assertEqual(r[k],refs[r["method"]][prefix+k])

    def test_figure_reproduces_both_panels(self):
        svg = chart.render()
        self.assertEqual(chart.OUTPUT.read_text(encoding="utf8"),svg)
        self.assertEqual(len(ET.fromstring(svg).findall(".//{*}circle")),16)
        self.assertIn("0.3967",svg)
        self.assertIn("0.3968",svg)


if __name__=="__main__":
    unittest.main()
