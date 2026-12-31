"""Public checks of station matching, clocks, geography and study accounting."""
import csv
import unittest

import drive_stations as d


def counts(table):
    with (d.HERE/"summary"/("drive_stations_"+table+".csv")).open(encoding="utf8",newline="") as f:
        return [{k:int(v) if v.isdecimal() else v for k,v in r.items()} for r in csv.DictReader(f)]


class StationPairs(unittest.TestCase):
    def test_nearest_is_not_a_second_instrument(self):
        def ref(k,km,aligned=True):
            return dict(key=k,km=km,aligned=aligned)
        groups = dict(a=1,b=1,c=2)
        pair = [[ref("a",1)],[ref("a",2),ref("b",3),ref("c",10.0001)]]
        self.assertEqual(d.assignments(pair,groups,10),
                         dict(ends=2,paired=False,aligned=False,possible=False,possible_aligned=False))
        self.assertTrue(d.assignments(pair,groups,25)["possible_aligned"])
        pair[1] = [ref("c",10,False)]
        self.assertTrue(d.assignments(pair,groups,10)["paired"])
        self.assertFalse(d.assignments(pair,groups,10)["aligned"])
        self.assertEqual(d.assignments(pair,groups,9)["ends"],1)

    def test_nearest_before_grid(self):
        xy = {"b":(1,1),"a":(1,1)}
        grid = {"b":(1,1),"a":(1,2)}
        sites = [dict(lat=1,lon=1)]*2
        r = d.geography(sites,[(1,1)]*2,xy,xy,grid,{"a":0,"b":0})
        self.assertEqual(r["nearest"][0],dict(key="a",km=0,aligned=False))

    def test_presets_and_alternate_match(self):
        a = {40:"usable",50:"usable"}
        self.assertEqual(d.coincide(a,{45:"usable",50:"usable"},[40,45]),(True,False,True))
        self.assertEqual(d.coincide(a,{46:"usable"},[40,45]),(False,False,False))
        self.assertEqual(d.coincide(a,{40:"usable"},[40,45]),(True,True,True))
        for reason in ("missing_speed","ambiguous"):
            self.assertEqual(d.coincide(a,{40:"usable",45:reason},[40,45]),(False,False,True))
        self.assertEqual(d.coincide(a,{44:"usable",46:"usable"},[40,45]),(False,False,False))

    def test_shared_hours_and_last_northern_date(self):
        first = d.meter.START
        self.assertEqual(next(d.opportunities((7,8),first)),[first+h*d.HOUR for h in range(17,24)])
        self.assertEqual(list(d.opportunities((8,8),first))[-1][-1],first+5*d.DAY)
        with self.assertRaises(ValueError):
            d.blocks([7,7],["a","a"],{},{})

    def test_need_six_each_day(self):
        groups = {"a":"SMN","b":"SEMAR"}
        days = list(d.opportunities([7,7],d.meter.START))
        reports = {(k,t):{m:"usable"} for k,m in (("a",40),("b",45)) for day in days for t in day}
        for n in range(3):
            del reports["a",days[0][n]]
        first,second,_ = d.blocks([7,7],["a","b"],groups,reports)
        self.assertEqual(first["within_five"]["hours"],37)
        self.assertFalse(first["within_five"]["passes"])
        self.assertEqual(second["within_five"]["hours"],0)
        reports["a",days[0][0]] = {40:"usable"}
        self.assertTrue(d.blocks([7,7],["a","b"],groups,reports)[0]["within_five"]["passes"])
        self.assertEqual(d.single_clock("a",7,groups,reports),[6,8,8,8,8]+[0]*10)

    def test_inclusive_water_cutoffs_and_missing(self):
        water = {"rays":["3"*30+"0"*10,"3"*29+"0"*11]}
        land = {"rays":["3"*10+"0"*30]*2}
        self.assertEqual(d.exposure(water,land,[0]*8+[1]*31+[None]),dict(missing=1,opposed=8))
        self.assertEqual(d.exposure(land,water,[0]*40)["opposed"],40)
        with self.assertRaises(ValueError):
            d.exposure(water,land,[None]*39)

    def test_public_denominators(self):
        summaries = {(r["sample"],r["inventory"]):r for r in counts("moves")}
        for row in summaries.values():
            self.assertLessEqual(row["windows"],row["proposals"])
            self.assertEqual(row["hours"],80*row["proposals"])
            self.assertLessEqual(row["repeated"],row["flagged"])
            self.assertLessEqual(row["flagged"],row["routes"])
            self.assertLessEqual(row["opposed"]+row["skipped"],row["hours"])
        fit = summaries["fit","catalog"]
        self.assertEqual((fit["proposals"],fit["windows"],fit["routes"]),(139,86,13))
        self.assertEqual(fit["wind_losses"]+fit["road_losses"],summaries["sensitive","catalog"]["proposals"])
        self.assertEqual(fit["before_cutoff"],0)
        self.assertEqual(fit["proposals"]+summaries["other","catalog"]["proposals"],181)

    def test_assignment_and_clock_denominators(self):
        coverage = {(r["sample"],r["inventory"],r["radius"]):r for r in counts("distance")}
        for row in coverage.values():
            self.assertEqual(row["routes"],row["neither"]+row["one"]+row["both"])
            for a,b in (("aligned","paired"),("aligned","possible_aligned"),("paired","possible"),
                        ("possible_aligned","possible"),("possible","both")):
                self.assertLessEqual(row[a],row[b])
        self.assertEqual(coverage["fit","catalog",10]["possible"],0)
        timing = {(r["sample"],r["radius"],r["method"]):r for r in counts("timing")}
        for (sample,radius,method),r in timing.items():
            self.assertEqual(r["routes"],coverage[sample,"timed",radius]["paired"])
            self.assertEqual(r["blocks"],3*r["routes"])
            self.assertLessEqual(r["coincident"],r["possible"])
            self.assertLessEqual(30*r["sufficient"],r["coincident"])
            self.assertGreaterEqual(r["sufficient"],3*r["all_three"])
            self.assertGreaterEqual(r["coincident"],timing[sample,radius,"exact"]["coincident"])

    def test_single_reference_counts_once(self):
        first,enrolled,daily,shared,last = counts("field")
        self.assertEqual(first["routes"],first["near_destination"])
        self.assertEqual((enrolled["matching_routes"],enrolled["matching_stations"]),(3,1))
        self.assertEqual(enrolled["matching_hours"],120)
        self.assertEqual(enrolled["matching_reports"]+8*enrolled["matching_empty_days"],120)
        self.assertEqual((daily["routes"],shared["routes"],last["routes"]),(4,0,0))
        self.assertLessEqual(enrolled["sensitive"],enrolled["windows"])


if __name__=="__main__":
    unittest.main()
