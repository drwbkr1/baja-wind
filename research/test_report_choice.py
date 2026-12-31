"""Public synthetic checks and aggregate accounting. No operational files."""
from collections import Counter
import csv
from fractions import Fraction
import unittest

import report_choice as study
import report_choice_chart as chart


def station(speed, raw=9, minute=0, day=1, hour=9):
    return dict(observed=speed, pred={k:raw for k in study.METHODS}, minutes=minute,
                interval=(speed,speed), init="sample", utc=(day,hour), day=day, hour=hour)


def public(name):
    with (chart.ROOT / ("choice_"+name+".csv")).open(encoding="utf8", newline="") as src:
        return list(csv.DictReader(src))


class Selection(unittest.TestCase):
    def test_threshold_and_trigger(self):
        for row, expected in [(station(9,10), [10,5,8,2,8]), (station(10,9), [10,5,2,8,2]),
                              (station(None,11), [0]*5)]:
            self.assertEqual([study.weight(k, row) for k in study.RULES],expected)

    def test_signed_error_and_missed_reports(self):
        rows = [station(9,10), station(None,80), station(12,9)]
        tests = {r["rule"]:r for r in study.errors(rows) if r["method"]=="raw"}
        self.assertEqual(tests["uniform"]["expected"], 1)
        self.assertEqual(tests["available"]["mae"], 2)
        self.assertEqual(tests["available"]["bias"], -1)
        self.assertAlmostEqual(tests["calm"]["mae"], 1.4)
        self.assertAlmostEqual(tests["forecast"]["bias"], .2)
        self.assertAlmostEqual(tests["windy"]["mae"], 2.6)
        with self.assertRaises(ValueError):
            list(study.errors([rows[1]]))

    def test_paired_selection_at_home_only(self):
        slots = [(station(12),1), (station(4),-1)] + [(station(15),None)]*38
        ref, results, _ = study.compare(slots)
        self.assertEqual(ref,"below")
        self.assertEqual(results["windy"],(10,24,"above"))
        self.assertEqual(results["calm"],(10,-24,"below"))
        self.assertEqual(results["forecast"],(4,Fraction(0),"below"))
        self.assertEqual(study.classify(8,1),"above")
        self.assertEqual(study.classify(9,1),"below")
        self.assertEqual(study.classify(0,0),"empty")
        with self.assertRaises(ValueError):
            study.compare([(station(None),None)]*40)

    def test_clock_and_sign(self):
        pairs = [(station(10, day=d, hour=h), station(9, minute=5 if h==9 else 6, day=d, hour=h))
                 for d in range(1,6) for h in range(9,17)]
        self.assertEqual([v for _,v in study.calendar(reversed(pairs))],([1]+[None]*7)*5)
        self.assertEqual([v for _,v in study.calendar((y,x) for x,y in pairs)],([-1]+[None]*7)*5)
        for bad in (pairs[:-1], pairs+[pairs[0]], [(pairs[0][0], pairs[1][1])]+pairs[1:]):
            with self.assertRaises(ValueError):
                study.calendar(bad)

    def test_plans_preserve_zeros_and_misses(self):
        result = study.schedules([[None]*4+[0]*4]*5)
        self.assertEqual(result["fixed"], Counter({(0,0):4,(5,0):4}))
        self.assertEqual(result["random"], Counter({(k,0):4**5*x for k,x in enumerate((1,5,10,10,5,1))}))
        self.assertEqual(study.schedules([[1,-1]*4]*5)["fixed"],Counter({(5,5):4,(5,-5):4}))
        for days in ([[None]*8]*4, [[0]*7]*5, [[2]*8]*5):
            with self.assertRaises(ValueError):
                study.schedules(days)

    def test_aggregate_totals(self):
        rates = public("rates")
        self.assertEqual([r["rule"] for r in rates],list(study.RULES))
        ref = int(rates[0]["above"])
        for r in rates:
            self.assertEqual(int(r["above"]),ref+int(r["up"])-int(r["down"]))
            self.assertEqual(sum(int(r[k]) for k in ("supported","below","unresolved")),12)
        for kind, size in (("fixed",8),("random",8**5)):
            group = [r for r in public("appointments") if r["plan"]==kind]
            self.assertEqual(sum(int(r["schedules"]) for r in group),size*12)
            self.assertEqual(sum(int(r["schedules"]) for r in group if r["reference"]=="above"),size*ref)
            self.assertEqual(sum(int(r["schedules"])*int(r["matched"]) for r in group),size*299//8)
            for r in group:
                self.assertEqual(r["matched"]=="0", r["apparent"]=="empty")

    def test_aggregate_uniform_and_complementary_rules(self):
        data = {(r["method"],r["rule"]):r for r in public("errors")}
        self.assertEqual(len(data),len(study.METHODS)*len(study.RULES))
        for method in study.METHODS:
            a, u, c, w, _ = [data[method,k] for k in study.RULES]
            self.assertEqual(float(c["expected"])+float(w["expected"]),float(a["usable"]))
            for col in ("mae","measured","bias"):
                self.assertEqual(a[col],u[col])
                weighted = sum(float(r["expected"])*float(r[col]) for r in (c,w))/float(a["usable"])
                self.assertAlmostEqual(weighted,float(a[col]),delta=1e-6)
        self.assertEqual(chart.OUTPUT.read_text(encoding="utf8"),chart.render())


if __name__ == "__main__":
    unittest.main()
