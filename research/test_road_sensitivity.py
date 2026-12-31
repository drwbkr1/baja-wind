"""Offline tests with artificial proposals and the public count table."""
import csv
from copy import deepcopy
from itertools import product
import unittest

import road_sensitivity as study


def fixtures():
    passed = dict(before=[],after=[],cap=100)
    missed = dict(before=["destination"],after=[],cap=None)
    move = dict(origin="a",target="b",scope="free",index=2,wait=True,
                profiles=dict(forecast=passed,calmer=missed,windier=missed,split=passed))
    road = dict(index=2,pair="a|b",scope="free",wait=True,km=100,example="forecast",
                result="mixed",states=["within","over","within","gap"])
    shifted = dict(road,example="split",result="over",states=["over"]*4)
    return move,[road,shifted]


class Sensitivity(unittest.TestCase):
    def test_every_pattern_and_each_unavailable_slot(self):
        # Compare a change down each column or across each row directly.
        for a,b,c,d in product((0,1),repeat=4):
            states = ["within" if x else "over" for x in (a,b,c,d)]
            if a<b or c<d or a>c or b>d:
                with self.assertRaises(ValueError):
                    study.classify(states)
            else:
                surface = a!=b or c!=d
                radius = a!=c or b!=d
                expected = ("both" if surface and radius else "surface" if surface else
                            "radius" if radius else "within" if a else "over")
                self.assertEqual(study.classify(states),expected)
            for i,missing in product(range(4),("unmeasured","endpoint","disconnected")):
                partial = states.copy()
                partial[i] = missing
                self.assertEqual(study.classify(partial),"missing")

    def test_changed_wind_and_invalid_joins(self):
        move,rows = fixtures()
        original = deepcopy((move,rows))
        result, = study.join([move],rows[::-1])
        self.assertEqual(result["outcomes"],dict(forecast="surface",calmer="direct",
                                               windier="direct",split="over"))
        self.assertEqual((move,rows),original)
        for changes in (dict(km=99),dict(wait=False),dict(scope="beach_all"),dict(pair="b|a"),
                        dict(index=3),dict(result="within"),dict(example="calmer")):
            with self.assertRaises(ValueError):
                study.join([move],[rows[0],dict(rows[1],**changes)])
        for bad in (rows[:1],rows+rows,rows+[dict(rows[1],pair="c|d")]):
            with self.assertRaises(ValueError):
                study.join([move],bad)
        invalid = deepcopy(move)
        del invalid["profiles"]["split"]
        with self.assertRaises(ValueError):
            study.join([invalid],rows)

    def test_group_counts_keep_issue_direction_delay_and_filter_separate(self):
        move,rows = fixtures()
        row, = study.join([move],rows)
        cases = [row,dict(row,scope="beach_all"),dict(row,wait=False),
                 dict(row,pair="b|a"),dict(row,index=3)]
        t = {(r["group"],r["example"],r["category"]):r for r in study.counts(cases)}
        selected = t["mixed","forecast","any_fit"]
        self.assertEqual([selected[k] for k in ("cases","combinations","routes","issues")],[5,4,2,2])
        self.assertEqual(t["mixed","split","over"]["cases"],5)
        self.assertEqual(t["mixed","split","any_fit"]["cases"],0)
        self.assertEqual(t["within","forecast","all"]["cases"],0)

    def test_public_totals_reconcile_with_the_original_study(self):
        with study.OUTPUT.open(encoding="utf8",newline="") as f:
            rows = list(csv.DictReader(f))
        t = {(r["group"],r["example"],r["category"]):int(r["cases"]) for r in rows}
        self.assertEqual(len(t),len(rows))
        self.assertEqual(len(rows),108)
        with (study.HERE/"summary"/"road_gaps_trips.csv").open(encoding="utf8",newline="") as f:
            prior = {(r["example"],r["category"]):int(r["cases"]) for r in csv.DictReader(f)
                     if r["sample"]=="opening"}
        for example in study.gaps.EXAMPLES:
            for group,n in (("all",181),("mixed",19),("within",139)):
                self.assertEqual(t[group,example,"all"],n)
                self.assertEqual(sum(t[group,example,k] for k in study.CATEGORIES),n)
                self.assertEqual(sum(t[group,example,k] for k in study.FITS),t[group,example,"any_fit"])
            self.assertEqual(t["all",example,"direct"]+prior[example,"all"],181)
            self.assertEqual(sum(t["all",example,k] for k in study.MIXED),prior[example,"mixed"])
            for key in ("missing","within","over"):
                self.assertEqual(t["all",example,key],prior[example,key])


if __name__=="__main__":
    unittest.main()
