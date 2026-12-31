"""Public checks for wind and drive distance. No private records needed."""
import csv
from itertools import product
from math import nextafter
import unittest

import wind_distance as w


def read(label):
    with (w.HERE/"summary"/("wind_distance_"+label+".csv")).open(encoding="utf8",newline="") as f:
        return [{k:v if k in ("scope","example") else int(v) for k,v in r.items()} for r in csv.DictReader(f)]


class TestDistance(unittest.TestCase):
    def test_whole_input_and_backtracking(self):
        self.assertEqual(w.ceiling(20,33.3),100)
        self.assertEqual(w.ceiling(nextafter(20,0),33.3),99)
        self.assertEqual(w.ceiling(25,33.3,True),100)
        self.assertIsNone(w.ceiling(20,33.3,True))
        self.assertIsNone(w.ceiling(16.66,33.3))
        self.assertEqual(w.ceiling(16.67,33.3),33)
        self.assertEqual(w.ceiling(16.68,33.5),0)
        self.assertEqual(w.ceiling(100,20),1700)
        for a,b in ((101,0),(20,-1),(float("nan"),5),(10,float("inf"))):
            with self.assertRaises(ValueError):
                w.ceiling(a,b)

    def test_first_failure_and_joint_failure(self):
        p = dict(cap=100,by=12,before=None,after=None,gain=20)
        for km,hour,label in ((100,12,"pass_road"),(101,12,"shorter"),(100,13,"late"),(101,13,"both")):
            self.assertEqual(w.classify(p,km,hour),label)
        for changed,label in ((dict(cap=None,gain=14.99),"floor"),(dict(cap=None,gain=15),"distance"),
                              (dict(cap=0),"no_entry"),(dict(after="hours",by=None),"other"),
                              (dict(before="destination",cap=None),"other")):
            self.assertEqual(w.classify({**p,**changed},101,12),label)

    def test_count_ordered_routes_once(self):
        f = dict(cap=100,by=12,before=None,after=None,gain=20)
        rows = [dict(origin=a,target=b,index=i,km=33.1,
                     profiles=dict(forecast=f,split=dict(f,cap=58)))
                for a,b,i in (("a","b",1),("a","b",1),("b","a",1),("a","b",2))]
        t = w.totals(rows,"split",25,12)
        self.assertEqual((t["shorter"],t["shorter_routes"],t["shorter_issues"]),(4,2,2))
        self.assertEqual(w.totals(rows,"split",25,13)["proposed"],0)

    def test_direct_and_detour_partitions(self):
        base,road = map(read,w.TABLES)
        self.assertEqual(len(base),9)
        self.assertEqual(len(road),81)
        self.assertEqual({(r["scope"],r["example"],r["extra"],r["setup"]) for r in road},
                         set(product(w.SCOPES,w.SHIFTS,w.EXTRAS,w.SETUPS)))
        counts = ("floor","distance","other","no_entry")
        for r in base:
            self.assertEqual(sum(r[k] for k in counts)+r["pass_direct"],r["starts"])
            self.assertEqual(r["starts"],dict(both=181,free=71,beach_all=110)[r["scope"]])
        for r in road:
            self.assertEqual(sum(r[k] for k in (*counts,"shorter","late","both","pass_road")),r["proposed"])
            self.assertLessEqual(max(r["shorter_routes"],r["shorter_issues"]),r["shorter"])
            self.assertLessEqual(r["proposed"],r["starts"])
            if r["scope"]=="both":
                parts = [p for p in road if p["scope"]!="both" and all(
                         p[k]==r[k] for k in ("extra","example","setup"))]
                for k in (*counts,"proposed","pass_road","shorter","both","late"):
                    self.assertEqual(sum(p[k] for p in parts),r[k])

    def test_common_forecast_denominator(self):
        road = read("detours")
        for scope,hour in product(w.SCOPES,w.SETUPS):
            groups = [{r["proposed"] for r in road if r["scope"]==scope and r["extra"]==extra and
                       r["setup"]==hour} for extra in sorted(w.EXTRAS)]
            self.assertTrue(all(len(g)==1 for g in groups))
            a,b,c = (g.pop() for g in groups)
            self.assertTrue(a>=b>=c)


if __name__=="__main__":
    unittest.main()
