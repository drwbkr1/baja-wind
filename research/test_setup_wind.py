"""Tests for the public wind and setup comparisons. No private inputs required."""
import csv
from itertools import product
import unittest

import setup_wind as s


def read(label):
    path = s.HERE/"summary"/("setup_wind_"+label+".csv")
    with path.open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


class TestSetupWind(unittest.TestCase):
    def test_distinguish_failures(self):
        for a,b,expected in ((None,None,"not_proposed"),(11,10,"not_proposed"),(12,12,"delay"),
                             (14,None,"either"),(15,None,"wind"),(16,11,"wind"),
                             (17,12,"combined"),(15,14,"combined"),(15,15,"retained")):
            self.assertEqual(s.classify(a,b,12,15),expected)
        with self.assertRaises(ValueError):
            s.classify(14,10,16,16)

    def test_threshold_equality_and_nonconsecutive_slots(self):
        window = list(product(range(1,6),range(9,17)))
        here = dict.fromkeys(window,15)
        away = dict.fromkeys(window,14)
        for slot in ((1,9),(1,11),(1,14),(2,9),(3,10),(4,11),(5,11)):
            away[slot] = 7
        self.assertEqual(set(s.station_limits(here,away).values()),{14})
        away[1,14] = 9
        self.assertEqual(s.station_limits(here,away),dict(forecast=14,calmer=14,windier=11,split=11))
        del away[3,13]
        with self.assertRaises(ValueError):
            s.station_limits(here,away)

    def test_same_report_has_one_weight(self):
        # First move gains B's one unknown afternoon report. The next gives it up.
        records = [dict(init=1,station=k,day=d,hour=h,n=6-int((k,d,h)==("B",1,15)),passed=0)
                   for k,d,h in product("ABC",range(1,6),range(9,17))]
        trips = [dict(index=1,origin="A",target="B"),dict(index=1,origin="B",target="C")]
        one = s.staying(trips[:1],records,15,2)
        self.assertEqual((one["stay_low"],one["stay_high"]),(-1/12,0))
        both = s.staying(trips,records,15,2)
        self.assertEqual((both["stay_low"],both["stay_high"]),(0,0))
        self.assertEqual((both["small"],both["uncertain"]),(1,1))

    def test_late_drive_outcomes_are_scored_after_setup(self):
        records = [dict(init=1,station=k,day=d,hour=h,n=6,passed=6*int(k=="B" and
                   (d==1 and h<15 or d==2 and h<14)))
                   for k,d,h in product("AB",range(1,6),range(9,17))]
        one = s.staying([dict(index=1,origin="A",target="B")],records,15,40)
        self.assertEqual(one["gain"],1)
        self.assertEqual(one["stay_low"],-5/40)
        self.assertEqual(one["stay_high"],-5/40)

    def test_summaries_partition_early_calls(self):
        for name,n in (("atlas",36),("stations",18)):
            rows = read(name)
            self.assertEqual(len(rows),n)
            for r in rows:
                self.assertEqual(sum(int(r[k]) for k in ("wind","delay","either","combined","retained")),
                                 int(r["proposed"]))
                self.assertLessEqual(int(r["timed"])+int(r["never"]),int(r["starts"]))
                self.assertLessEqual(int(r["combined"]),int(r["timed"]))
                for key in ("issues","routes"):
                    self.assertLessEqual(int(r[key]),int(r["combined"]))
                if name=="stations":
                    self.assertEqual(sum(int(r[k]) for k in ("loss","gain","small","uncertain")),
                                     int(r["combined"]))
                    self.assertLessEqual(float(r["stay_low"]),float(r["stay_high"]))
                    self.assertEqual(int(r["starts"]),40)
                    if r["early"]=="12":
                        self.assertEqual(int(r["proposed"]),14)

    def test_published_cases_and_direction_of_effect(self):
        f = [r for r in read("atlas") if r["late"]=="15" and r["example"]=="windier"]
        self.assertEqual(sum(int(r["starts"]) for r in f),181)
        self.assertEqual(sum(int(r["combined"]) for r in f),2)
        self.assertEqual(sum(int(r["combined"]) for r in f if r["scope"]=="free"),0)
        g = {int(r["late"]):r for r in read("stations") if r["issue"]=="tuesday" and
             r["example"]=="split" and r["early"]=="12"}
        self.assertLess(float(g[15]["stay_high"]),0)
        self.assertGreater(float(g[13]["stay_low"]),0)


if __name__=="__main__":
    unittest.main()
