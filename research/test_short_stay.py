"""Portable checks for the fixed-drive forecast experiment."""
import csv
from pathlib import Path
import unittest

import short_stay as study
import short_stay_chart as chart


def sample(gains):
    # No calm time at home, with all destination hours available after setup.
    home = [(50,50,[])]*len(gains)
    away = [(50+gain,50+gain,list(range(12,17))) for gain in gains]
    return study.recount(home,away,80,True)


class ShortStay(unittest.TestCase):
    def test_strict_majority(self):
        values = [45,45,0,0,45]
        trials = [sample(values[:i]) for i in study.DAYS]
        self.assertEqual([t["reason"] for t in trials],[None,None,"consistency",None])
        self.assertEqual([t["gains"][3] for t in trials],[10,15,20,25])

    def test_setup_removes_only_initial_slots(self):
        r = study.recount([(50,50,[])]*2,[(90,90,[9,10,11]),(70,70,[])],30,False)
        self.assertEqual(r["gains"],[3,2,1,0,0,0,0,0,0])
        self.assertEqual(r["passes"],[True,True]+[False]*7)
        self.assertEqual(r["reason"],"travel")
        self.assertFalse(r["first"])

    def test_road_cost_is_constant(self):
        self.assertEqual(sample([19,19])["reason"],None)
        self.assertEqual(sample([18.99]*5)["reason"],"daytime")

    def test_distinct_starts_and_rank_changes(self):
        def row(day,first,lead,shift):
            cases = [sample([40]*n) for n in study.DAYS]
            cases[0]["first"] = not shift
            cases[-1]["first"] = lead
            return dict(start=day,first=first,trials=cases,index=day,cells=1,pair=1)
        result = study.summarize([row(1,True,True,True),row(1,False,True,False),row(2,True,False,True)])
        self.assertEqual(result["short_stay"][0]["replaced"],1)
        self.assertEqual(result["short_stay"][4]["n"],2)
        self.assertEqual(result["short_stay"][4]["original_first"],1)
        self.assertEqual(result["short_patterns"][0]["n"],3)
        self.assertEqual(result["short_patterns"][1]["n"],2)

    def test_public_counts_and_figure(self):
        def read(name):
            with (Path(__file__).parent/"summary"/(name+".csv")).open(encoding="utf8",newline="") as f:
                return list(csv.DictReader(f))
        rows,patterns = read("short_stay"),read("short_patterns")
        for first in ("0","1"):
            group = [r for r in patterns if r["first"]==first]
            summary = [r for r in rows if r["first"]==first]
            self.assertEqual([int(r["days"]) for r in summary],list(study.DAYS))
            for r,key in zip(summary,("two","three","four","five")):
                self.assertEqual(sum(int(x["n"]) for x in group),int(r["n"]))
                self.assertEqual(sum(int(x["n"])*int(x[key]) for x in group),int(r["passed"]))
                self.assertEqual(int(r["n"])-int(r["passed"]),
                                 sum(int(r[k.replace("-","_")]) for k in study.FAIL))
                self.assertLessEqual(int(r["passed"]),int(r["minimum"]))
                self.assertLessEqual(int(r["minimum"]),int(r["positive"]))
        self.assertEqual(chart.chart(),chart.OUTPUT.read_text(encoding="utf8"))


if __name__=="__main__":
    unittest.main()
