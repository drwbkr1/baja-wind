"""Portable checks for daily station ordering and the public comparisons."""
import csv
from datetime import datetime, timedelta
from hashlib import sha256
import unittest
from xml.etree import ElementTree

import daily_order as d
import daily_order_chart as chart


def data(name):
    with (d.HERE/"summary"/(name+".csv")).open(encoding="utf8",newline="") as f:
        return [{k:int(v) if v.isdecimal() else v for k,v in row.items()} for row in csv.DictReader(f)]


class DailyOrder(unittest.TestCase):
    def test_simultaneous_minutes_only_and_equal_hours(self):
        complete = ([6]*6,[0]*6)
        partial = ([0]*5+[None],[None]+[0]*5)
        unmatched = ([2]*3+[None]*3,[None]*3+[3]*3)
        blocks = [complete]*3+[partial]*3+[unmatched]*2
        self.assertEqual(d.observed(blocks,"main"),dict(gap=3,hours=6,matched=30))
        self.assertIsNone(d.observed(blocks,"complete")["gap"])
        self.assertIsNone(d.observed(blocks,"nominal")["gap"])
        self.assertEqual(d.observed([complete]*8,"complete"),dict(gap=6,hours=8,matched=48))
        self.assertEqual(d.observed([complete]*6+[partial]*2,"nominal"),dict(gap=6,hours=6,matched=6))
        with self.assertRaises(ValueError):
            d.observed(blocks[:-1],"main")
        with self.assertRaises(ValueError):
            d.observed(blocks[:7]+[([0]*5,[0]*5)],"main")

    def test_decreases_switches_and_ties(self):
        self.assertEqual(d.labels(-4,-2),("agree","smaller","large"))
        self.assertEqual(d.labels(1,1.99),("agree","larger","small"))
        self.assertEqual(d.labels(1,-2),("switch",None,"large"))
        self.assertEqual(d.labels(0,1),("tie",None,"small"))
        self.assertEqual(d.grade(1e-10,-6)["excess"],3)
        self.assertEqual(d.grade(1,0)["tie"],1)
        self.assertEqual(d.grade(1,-2)["adverse"],1)
        self.assertEqual(d.grade(-4,-1)["smaller"],1)
        self.assertEqual(d.grade(-1,-4)["smaller"],0)
        with self.assertRaises(ValueError):
            d.sign(float("nan"))

    def test_previous_day_support_and_time_boundary(self):
        targets = set()
        for week in d.two.TEST:
            for region in d.lh.CLOCKS:
                targets.update(t for _,_,t in d.lh.targets(week,region))
        for week in d.two.TEST:
            for region in d.lh.CLOCKS:
                ref = d.reference_times(week,region)
                self.assertLess(max(ref)+timedelta(hours=1),week+timedelta(days=1))
                self.assertFalse(targets.intersection(ref))
                self.assertEqual(ref[0].weekday(),6)
        with self.assertRaises(ValueError):
            d.reference_times(datetime(2027,1,25),"north")

    def test_missing_history_kept_separate(self):
        row = dict(group="agree",scores={k:2 for k in d.METHODS},observations={"main":{"gap":1}})
        extra = dict(row,scores={**row["scores"],"sunday":None})
        methods = {r["method"]:r for r in d.methods([row,extra]) if r["group"]=="all"}
        self.assertEqual(methods["sunday"]["n"],1)
        self.assertEqual(methods["tuesday_missing"]["n"],1)
        self.assertEqual(methods["monday"]["n"],1)
        self.assertEqual(d.balance([dict(row,pair=1,band="large")],True)["used"],0)

    def test_tables_preserve_coverage_and_paired_changes(self):
        order = {(r["rule"],r["slice"],r["group"]):r for r in data("daily_order")}
        for rule in d.RULES:
            base = order[rule,"all","all"]
            self.assertEqual(base["scheduled"],100)
            for key in ("scheduled","minutes","matched","hours","n","hit","wrong","tie","adverse"):
                self.assertEqual(sum(order[rule,"all",g][key] for g in d.GROUPS),base[key])
        for r in order.values():
            self.assertEqual(r["n"],r["hit"]+r["wrong"]+r["tie"])
            self.assertLessEqual(r["matched"],r["minutes"])
            self.assertLessEqual(r["adverse"],r["wrong"])
            self.assertLessEqual(r["smaller"],r["hit"])
        main = order["main","all","all"]
        self.assertEqual((main["n"],main["hit"],main["matched"]),(96,58,4608))
        for r in data("daily_methods"):
            if r["eligible"]:
                self.assertEqual(r["hit"]+r["fixed"]-r["lost"],order["main","all",r["group"]]["hit"])
        correct = {(r["slice"],r["method"]):r for r in data("daily_correction")}
        for (name,method),r in correct.items():
            self.assertEqual(r["hit"]+r["fixes"]-r["losses"],correct[name,"corrected"]["hit"])
            if name.startswith("omit_pair_"):
                self.assertEqual(r["n"]+correct[name[5:],method]["n"],main["n"])
        self.assertEqual(len(correct),63)
        for r in data("daily_shifts"):
            base = correct[r["slice"],r["method"]]
            self.assertEqual(r["hit"],base["hit"])
            self.assertEqual(r["excess"],base["excess"])
            self.assertEqual(r["swaps"],9 if r["slice"].startswith("omit_week") else 44)
            if r["method"]=="october":
                self.assertEqual(float(r["swapped_hit"]),r["hit"])
                self.assertEqual(r["swapped_excess"],r["excess"])
        for r in data("daily_balance"):
            self.assertLessEqual(r["used"],r["possible"])
            self.assertAlmostEqual(float(r["agree_rate"])-float(r["switch_rate"]),float(r["difference"]),5)

    def test_design_and_figure_match(self):
        for key,value in (("design",d.DESIGN),("followup",d.FOLLOWUP)):
            plan = (d.HERE/f"daily_order_{key}.md").read_text(encoding="utf8")
            self.assertEqual(sha256(plan.encode()).hexdigest(),value)
        art = chart.render()
        self.assertEqual(art,chart.OUTPUT.read_text(encoding="utf8"))
        ElementTree.fromstring(art)
        self.assertNotIn("<script",art)
        self.assertIn("64.6%",art)
        self.assertIn("41.2%",art)


if __name__=="__main__":
    unittest.main()
