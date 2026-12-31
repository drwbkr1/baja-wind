"""Synthetic and public-only direction replay checks."""
import csv
from datetime import datetime, timedelta
from hashlib import sha256
from io import StringIO
import unittest
import xml.etree.ElementTree as ET

import direction_chart as chart
import direction_study as d


class Bearings(unittest.TestCase):
    def test_minute_and_fields(self):
        t = datetime(2026,10,6,17)
        csv_text = ("\n"*9+"Fecha UTC,Dirección de ráfaga (grados),Dirección del Viento,Rapidez de viento (km/h)\n"
                    "2026-10-06 17:00:59,300,0,16.09344\n2026-10-06 17:01,7,180,8\n"
                    "2026-10-06 18:00,200,14,10\n")
        repeated = "2026-10-06 18:00:01,200,11,10\n"*2
        body = (csv_text+repeated+"2026-10-06 19:00,201,361,10\n2026-10-06 20:00,202,90,-3\n"
                "2026-10-06 21:00,200,360,10\n")
        targets = [t+timedelta(hours=i) for i in range(6)]
        label,matched = d.read_reports(StringIO(body),targets)
        self.assertEqual(label,"unspecified")
        self.assertEqual(matched[t],("ok",10,0))
        self.assertEqual([matched[h][0] for h in targets[:-1]],["ok","duplicate","bearing","speed","ok"])
        self.assertEqual(matched[targets[4]][2],360)
        self.assertNotIn(targets[5],matched)
        field = "Dirección del Viento"
        degrees = body.replace(field,field+" (grados)")
        self.assertEqual(d.read_reports(StringIO(degrees),targets),("degrees",matched))
        for wrong in ("",field+","+field,field+" (rad)"):
            with self.assertRaises(ValueError):
                d.read_reports(StringIO(body.replace(field,wrong)),targets)

    def test_moving(self):
        row = dict(speed=5,observed=5,status="ok",bearing=0)
        self.assertTrue(d.usable(row,"both5"))
        self.assertFalse(d.usable(row,"omit_north_codes"))
        self.assertFalse(d.usable(dict(row,observed=4.999),"both5"))
        self.assertTrue(d.usable(dict(row,observed=2),"both2"))
        self.assertTrue(d.usable(dict(row,observed=.1),"forecast5"))
        for screen in d.SCREENS:
            for edit in (dict(speed=0),dict(observed=0),dict(status="bearing")):
                self.assertFalse(d.usable(dict(row,**edit),screen))

    def test_wrap_and_sector_boundary(self):
        water = [0,29/120,30/120]+[0]*13
        self.assertEqual(d.score(1,359,water),dict(error=2,exact=True,near=True,within=True,large=False,water=False))
        self.assertTrue(d.score(337.5,360,water)["near"])
        self.assertTrue(d.score(337.5,360,water)["within"])
        self.assertFalse(d.score(0,11.25,water)["exact"])
        self.assertFalse(d.score(0,11.25,water)["water"])
        self.assertTrue(d.score(0,33.75,water)["water"])
        self.assertFalse(d.score(11.24,33.75,water)["near"])
        self.assertTrue(d.score(348.75,11.26,water)["near"])
        self.assertFalse(d.score(348.75,11.26,water)["within"])
        self.assertTrue(d.score(0,270,water)["large"])
        self.assertEqual(d.score(180,0,water)["error"],180)

    def test_frozen_fit_and_support(self):
        self.assertIsNone(d.circular([1]*4)["angle"])
        self.assertIsNone(d.circular([0,180]*3)["angle"])
        self.assertAlmostEqual(d.circular([359,3]*3)["angle"],1)
        init = d.base.TRAIN[0]
        r = dict(init=init,valid=init+timedelta(days=1),station=next(iter(d.base.SECTORS)),hour=10,
                 status="ok",observed=3,speed=4,angle=356,bearing=6)
        models = d.fit([dict(r,valid=r["valid"]+timedelta(days=n)) for n in range(5)])
        test = dict(station=r["station"],hour=9,init=d.TEST[0],angle=353)
        pred = d.predict(test,models)
        self.assertIsNone(pred["typical"])
        self.assertAlmostEqual(pred["rotate"],3)
        self.assertAlmostEqual(d.predict(dict(test,hour=10),models)["typical"],6)
        with self.assertRaises(ValueError):
            d.predict(dict(test,bearing=1),models)
        with self.assertRaises(ValueError):
            d.fit([dict(r,init=d.TEST[0])])
        with self.assertRaises(ValueError):
            d.fit([dict(r,valid=d.TEST[0])])

    def test_one_common_denominator(self):
        r = dict(status="ok",speed=5,observed=5,bearing=45,scores={"ifs":d.score(45,45,[0]*16)})
        row = dict(r,station="s",init=d.TEST[0],day=1,label="degrees")
        raw,*matched = list(d.summarize([row]))[:4]
        self.assertEqual(raw["n"],1)
        for result in matched:
            self.assertEqual((result["n"],result["unsupported"],result["mae"]),(0,1,None))


class Public(unittest.TestCase):
    def setUp(self):
        with d.SUMMARY.open(encoding="utf8",newline="") as f:
            self.rows = list(csv.DictReader(f))

    def test_totals(self):
        self.assertEqual(sha256((d.HERE/"direction_design.md").read_text(encoding="utf8").encode()).hexdigest(),d.DESIGN)
        self.assertEqual(len(self.rows),112)
        self.assertEqual(len({tuple(r[k] for k in ("group","name","screen","method")) for r in self.rows}),112)
        flow = ("missing","duplicate","speed","bearing","screened","unsupported","n")
        counts = ("exact","near","within","large","water")
        for row in self.rows:
            self.assertEqual(sum(int(row[k]) for k in flow),int(row["scheduled"]))
            self.assertLessEqual(int(row["exact"]),int(row["near"]))
            self.assertTrue(all(0<=int(row[k])<=int(row["n"]) for k in counts))
        for method in ("raw",*d.METHODS):
            subset = [r for r in self.rows if r["method"]==method and r["screen"]=="both5"]
            total, = [r for r in subset if r["group"]=="all"]
            for group in ("station","label","day","init","omit_issue"):
                weight = 4 if group=="omit_issue" else 1
                parts = [r for r in subset if r["group"]==group]
                for k in flow+counts:
                    self.assertEqual(sum(int(r[k]) for r in parts),weight*int(total[k]))
                error = sum(int(r["n"])*float(r["mae"]) for r in parts)
                self.assertAlmostEqual(error/weight/int(total["n"]),float(total["mae"]),places=5)
        raw = self.rows[0]
        self.assertEqual([int(raw[k]) for k in ("scheduled","n","exact","near","water")],[1200,596,223,457,104])

    def test_figure(self):
        body = chart.render()
        ET.fromstring(body)
        self.assertEqual(body,(chart.SUMMARY/"direction.svg").read_text(encoding="utf8"))
        first = next(r for r in self.rows if r["group"]=="station")
        for bad in (self.rows+[first],[r for r in self.rows if r!=first],
                    [dict(r,water=201) if r==first else r for r in self.rows]):
            with self.assertRaises(ValueError):
                chart.series(bad)
