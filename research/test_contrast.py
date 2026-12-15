"""Synthetic cases and public table checks only. No weather observations."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import contrast as c
import contrast_chart as chart


def uniform():
    return {(i,a,b,f):dict(gap=-2.0,supported=True,raw=0,direction=0,outside=[])
            for i in range(16) for a in c.SHIFTS for b in c.SHIFTS for f in c.FITS}


def panels(names):
    return {s:{"land":s in names} for s in c.SHIFTS}


class Simulated(unittest.TestCase):
    def test_no_tie_or_one_weak_fit_can_pass(self):
        def decide(*gaps):
            return c.agreement([dict(gap=g,supported=True) for g in gaps])
        self.assertEqual(decide(-2,-3),dict(side=-1,large=True,supported=True))
        self.assertEqual(decide(2,1.999),dict(side=1,large=False,supported=True))
        for value in (0,1e-9,-1):
            self.assertEqual(decide(2,value)["side"],0)
        with self.assertRaises(ValueError):
            decide()
        with self.assertRaises(ValueError):
            decide(float("nan"))

    def test_both_controls_must_tie_and_calmer_port_has_negative_gap(self):
        port = dict(raw=10,direction=8,corrected=6,inside={"hill":True,"sea":False})
        dam = dict(port,corrected=9,inside={"hill":True,"sea":True})
        row = c.contrast(port,dam)
        self.assertEqual(row["gap"],-3)
        self.assertEqual(row["outside"],["port_sea"])
        self.assertFalse(row["supported"])
        for key in ("raw","direction"):
            with self.assertRaises(ValueError):
                c.contrast(port,dict(dam,**{key:11}))

    def test_actual_feature_transform_and_floor_with_synthetic_coefficients(self):
        features = {"horizon":[0.0]*15+[16.0],"ocean":[0.0]*16}
        simple = dict(intercept=0,coef={"lead":0.1,"utc20":1.0})
        trained = dict(intercept=0,coef={"hill":-1},
                       minimum=dict(hill=-10,sea=0),maximum=dict(hill=10,sea=0))
        fits = {"one":dict(direction=simple,both=trained)}
        a,b = [c.evaluate(features,fits,10,i)["one"] for i in [0,15]]
        self.assertEqual(a["direction"],13)
        self.assertEqual(a["corrected"],20)
        self.assertTrue(a["inside"]["hill"])
        self.assertEqual(b["corrected"],0)
        self.assertFalse(b["inside"]["hill"])

    def test_adjacent_wrap_and_one_fit_flip(self):
        rows = uniform()
        rows[0,"center","center",c.FITS[1]]["gap"] = 3.
        s = c.summarize(rows,10)
        self.assertEqual((s["port_calmer"],s["dam_calmer"]),(15,0))
        self.assertEqual((s["positions"],s["directions"],s["joint"]),(15,13,13))
        self.assertEqual(s["joint_2mph_in_range"],13)

    def test_crossed_placements_and_range_checks_do_not_change_the_denominator(self):
        rows = uniform()
        rows[1,"north","south",c.FITS[0]]["gap"] = 0.
        rows[9,"east","west",c.FITS[1]]["supported"] = False
        s = c.summarize(rows,5)
        self.assertEqual([s[k] for k in ("sectors","same_sign","positions","directions",
                                         "joint","joint_in_range")],[16,16,15,16,13,10])
        rows.popitem()
        with self.assertRaises(ValueError):
            c.summarize(rows,5)

    def test_water_center_does_not_get_relocated_in_the_primary_counts(self):
        rows = uniform()
        rows[0,"center","center",c.FITS[1]].update(gap=2.,supported=False,outside=["dam_hill","dam_sea"])
        out, result = c.diagnostics(rows,10,panels(["east"]),panels(c.SHIFTS))
        self.assertEqual((result["pairs"],result["same_sign"]),(5,16))
        self.assertEqual(c.summarize(rows,10)["joint"],13)
        self.assertEqual(out[-1]["either_outside"],1)
        self.assertIsNone(c.diagnostics(rows,10,panels([]),panels(c.SHIFTS))[1])

    def test_design_and_publish_once(self):
        self.assertEqual(c.text_hash(Path(c.__file__).with_name("contrast_design.md")),c.DESIGN)
        with TemporaryDirectory() as tmp, patch.object(c,"ROOT",Path(tmp)):
            report = {"scope":"test"}
            path = c.save(report)
            self.assertEqual(path,c.save(report))
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                c.save(report)
            self.assertEqual(path.read_bytes(),b"changed")

    def test_public_figure_and_follow_up_tables(self):
        svg = chart.build()
        self.assertEqual(ET.fromstring(svg).get("role"),"img")
        self.assertEqual(svg,(chart.ROOT/"contrast.svg").read_text(encoding="utf-8"))
        def read(name):
            with (chart.ROOT/("contrast_"+name+".csv")).open(encoding="utf-8") as f:
                return list(csv.DictReader(f))
        rows = [{k:int(v) for k,v in row.items()} for row in read("summary")]
        rows[1]["joint_in_range"]=17
        with self.assertRaises(ValueError):
            chart.validate(rows)
        misses = read("outside")
        self.assertEqual(sorted((int(r["speed_mph"]),r["fit"],r["site"]) for r in misses),
                         sorted((v,f,s) for v in c.SPEEDS for f in c.FITS for s in ("port","dam")))
        for r in misses:
            a,b,n = (int(r[k]) for k in ("horizon_outside","ocean_outside","either_outside"))
            self.assertTrue(max(a,b)<=n<=min(a+b,16))
        for r in read("land_only"):
            self.assertTrue(0<=int(r["large_in_range"])<=int(r["in_range"])<=int(r["same_sign"])<=16)


if __name__ == "__main__":
    unittest.main()
