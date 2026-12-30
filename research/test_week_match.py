"""No private files. Compare missing-report bounds with exhaustive completions."""
import itertools
import unittest
from datetime import timedelta
from statistics import mean

import week_match as study


class ForecastWeeks(unittest.TestCase):
    def test_week_assignments_preserve_every_location_and_frequency(self):
        for n,count in ((2,1),(3,2),(5,44),(6,265)):
            orders = study.derangements(range(n))
            self.assertEqual(len(set(orders)),count)
            for week in range(n):
                for donor in range(n):
                    self.assertEqual(sum(p[week] == donor for p in orders),
                                     0 if week == donor else count//(n-1))

    def test_complete_better_and_worse(self):
        # Two weeks, both directions. The wind changes ends between weeks.
        calls = {1:[("A","B")],2:[("B","A")]}
        blocks = {1:{("A",0):(0,0),("A",1):(0,0),("B",0):(18,0),("B",1):(42,0)},
                  2:{("B",0):(0,0),("B",1):(0,0),("A",0):(18,0),("A",1):(42,0)}}
        effect = study.effect([1,2],calls,blocks,4)
        self.assertEqual((effect["matched_low"], effect["wrong_high"]), (3.5,-5))
        self.assertEqual((effect["difference_low"], effect["better"]), (8.5,1))
        reverse = study.effect([1,2],{1:calls[2],2:calls[1]},blocks,4)
        self.assertEqual((reverse["difference_high"],reverse["worse"]),(-8.5,1))

    def test_identical_calls_cancel_missing_readings(self):
        weeks = range(3)
        calls = {i:[("A","B")] for i in weeks}
        missing = {i:{("A",0):(0,18),("A",1):(0,222),("B",1):(0,222)} for i in weeks}
        result = study.effect(weeks,calls,missing,6)
        self.assertLess(result["matched_low"],0)
        self.assertGreater(result["matched_high"],0)
        self.assertEqual((result["difference_low"],result["difference_high"],result["equal"]),(0,0,2))

    def test_brute_force_with_shared_stations(self):
        # Directly score trips for all 64 ways the missing readings could turn out.
        weeks = range(3)
        calls = {0:[("A","B"),("B","C")], 1:[("B","A")], 2:[("C","A"),("C","B")]}
        data = {t:{(s,b):(t+i+b, int((s,b) in [("B",1),("C",0)]))
                   for b in [0,1] for i,s in enumerate("ABC")} for t in weeks}
        result = study.effect(weeks,calls,data,18)
        diffs, totals, wrong = [], [], []
        for completion in itertools.product((0,1),repeat=6):
            it = iter(completion)
            values = [{k:a+(next(it) if n else 0) for k,(a,n) in data[t].items()} for t in weeks]
            def actual(order):
                return sum(values[t][b,1]-values[t][a,1]-values[t][a,0]
                           for t,w in enumerate(order) for a,b in calls[w])/(18*6)
            totals.append(actual(weeks))
            wrong.append(mean([actual([1,2,0]),actual([2,0,1])]))
            diffs.append(totals[-1]-wrong[-1])
        for name,values in (("matched",totals),("wrong",wrong),("difference",diffs)):
            self.assertAlmostEqual(result[name+"_low"],min(values))
            self.assertAlmostEqual(result[name+"_high"],max(values))

    def test_count_threshold_and_unresolved(self):
        group = [dict(origin="A",target="B",prob=dict(raw=5))]
        data = {("A",0):(0,0),("A",1):(1,0),("B",1):(30,1)}
        _,score = study.score_calls(group,data,"prob","raw")
        self.assertEqual(score["unresolved"],1)
        data["B",1] = (31,0)
        self.assertEqual(study.score_calls(group,data,"prob","raw")[1]["met"],1)
        self.assertEqual(study.score_calls(group,data,"prob","stay")[1]["missed"],1)
        group[0]["prob"]["raw"] = 4.99
        self.assertEqual(study.score_calls(group,data,"prob","raw")[0],[])

    def test_score_keeps_forecasts_when_their_own_labels_are_missing(self):
        def row(p, n=6):
            return {"prob":{"raw":p}, "passed":n, "n":n}
        idx = {0:{"x":row(1)}, 1:{"x":row(0,4)}, 2:{"x":row(1)}}
        s = study.errors(idx,[0,1,2],"prob","raw")
        self.assertEqual((s["hours"],s["complete"],s["missing_reports"]),(3,2,2))
        self.assertEqual((s["brier"],s["wrong_brier"],s["brier_reduction"]),(0,.5,.5))

    def test_no_holdout_or_outcomes_or_local_donor(self):
        with self.assertRaises(ValueError):
            study.probabilities({"init":study.prospective.FIRST},{})
        with self.assertRaises(ValueError):
            study.probabilities({"init":study.LAST,"passed":0},{})
        with self.assertRaises(ValueError):
            study.probabilities(dict(init=study.LAST,sector="north",station="SAN_FELIPE",hour=10),
                                {"folds":{"north":{"donors":["SANQUINTIN","LA_PAZ"]}}})
        self.assertEqual(study.LAST+timedelta(weeks=1),study.prospective.FIRST)
        self.assertTrue(all(t < study.archive.LOCK for t in study.WEEKS))

    def test_duplicate_or_missing_slots_rejected(self):
        row = dict(init=study.LAST, day=1, hour=9, station="LA_PAZ")
        for sample in ([row],[row,row],[dict(row,passed=2)]):
            with self.assertRaises(ValueError):
                study.drives(sample,[])
        with self.assertRaises(ValueError):
            study.effect([1,1],{}, {},2)


if __name__ == "__main__":
    unittest.main()
