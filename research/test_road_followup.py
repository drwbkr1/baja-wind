"""Public checks for grouped road changes and paired prediction errors."""
import csv
import unittest
from copy import deepcopy

import road_followup as f


def row(index,opening="within",example="direct",result="over",scope="free"):
    return dict(index=index,pair="a|b",scope=scope,wait=False,opening=opening,example=example,result=result)


class Followup(unittest.TestCase):
    def test_duplicate_filter_is_not_another_forecast(self):
        case = row(1)
        both = [case,dict(case,scope="beach_all")]
        self.assertEqual(f.count(both),dict(cases=2,combinations=1,routes=1,issues=1))
        sample = both+[dict(case,pair="b|a"),dict(case,index=2),dict(case,wait=True)]
        self.assertEqual(f.count(sample),dict(cases=5,combinations=4,routes=2,issues=2))
        for change in (dict(result="mixed"),dict(example="within"),dict(opening="over")):
            with self.assertRaises(ValueError):
                f.combine([case,dict(both[1],**change)])

    def test_prediction_preserves_all_four_cells_and_exclusions(self):
        rows = [row(1),row(1,scope="beach_all"),row(2,result="mixed"),
                row(3,example="within",result="direct"),row(4,example="mixed",result="within"),
                row(5,result="incomplete"),row(6,example="incomplete"),
                row(7,opening="over"),row(8,opening="incomplete")]
        rows += [row(i+9,result=status) for i,status in enumerate(f.SET_ASIDE)]
        original = deepcopy(rows)
        persist,split,collapsed,other = f.prediction(rows)
        self.assertEqual([persist["errors"],split["errors"],collapsed["errors"],other["errors"]],[3,2,2,2])
        self.assertEqual(split,dict(unit="cases",method="split",eligible=7,unresolved=2,
            retained=1,false_warning=1,missed_loss=1,detected_loss=2,errors=2))
        self.assertEqual(other["detected_loss"],1)
        self.assertEqual(original,rows)

    def test_followup_status_cannot_turn_into_a_road_loss(self):
        move = dict(index=0,origin="a",target="b",scope="free",wait=False,dates=["Jan 01, 2027"])
        old = dict(kind="move",dates=move["dates"],target="b")
        prior = dict(index=0,pair="a|b",scope="free",wait=False,
                     outcomes=dict(forecast="radius",split="both"))
        for status in f.SET_ASIDE:
            item,screen = f.analyse(move,dict(old,status=status),prior,{},[],{}, {})
            self.assertEqual(item["result"],status)
            self.assertEqual(item["opening"],"mixed")
            self.assertEqual(screen,dict(status=status))
        for bad in (dict(dates=[]),dict(target="c"),dict(kind="stay")):
            with self.assertRaises(ValueError):
                f.analyse(move,dict(old,status="late",**bad),prior,{},[],{}, {})

    def test_each_test_uses_its_own_original_measurement(self):
        a = dict(row(1,opening="mixed",result="within"),
                 before=["within","over","within","gap"],after=["within"]*4)
        b = dict(row(2),before=["within"]*4,after=["gap","over","rounded","over"])
        t = f.tables([a,b,row(3,result="direct"),row(4,result="missing")])
        tests = t["tests"][:4]
        self.assertEqual([r["measured"] for r in tests],[2]*4)
        self.assertEqual([r["lost"] for r in tests],[1]*4)
        self.assertEqual([r["gained"] for r in tests],[0,1,0,1])

    def test_published_categories_reconcile_to_both_earlier_studies(self):
        def read(name):
            with (f.HERE/"summary"/(name+".csv")).open(encoding="utf8",newline="") as src:
                return list(csv.DictReader(src))
        counts = {(r["opening"],r["outcome"]):int(r["cases"])
                  for r in read("road_followup_changes")}
        coverage = read("gain_coverage")
        for status in (*f.SET_ASIDE,"full"):
            self.assertEqual(counts["all",status],sum(int(r[status]) for r in coverage))
        prior = {r["category"]:int(r["cases"]) for r in read("road_gaps_trips")
                 if r["sample"]=="opening" and r["example"]=="forecast"}
        for name in ("all","mixed","within","over","incomplete"):
            self.assertEqual(counts[name,"all"],prior["missing" if name=="incomplete" else name])
            self.assertEqual(counts[name,"all"],sum(counts[name,k] for k in (*f.SET_ASIDE,"full")))
            self.assertEqual(counts[name,"full"],sum(counts[name,k] for k in f.RESULTS))
        for r in read("road_followup_prediction"):
            total = sum(int(r[k]) for k in ("retained","missed_loss","false_warning","detected_loss","unresolved"))
            self.assertEqual(total,int(r["eligible"]))
            self.assertEqual(int(r["errors"]),int(r["missed_loss"])+int(r["false_warning"]))
            if r["unit"]=="cases":
                self.assertEqual(total,sum(counts[n,"full"] for n in f.FIT))
        for r in read("road_followup_tests"):
            self.assertEqual(int(r["measured"]),sum(int(r[k]) for k in ("kept","gained","lost","still_over")))


if __name__=="__main__":
    unittest.main()
