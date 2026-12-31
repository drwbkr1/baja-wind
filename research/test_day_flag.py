"""Public synthetic checks for flags, paired outcomes and the grouped station tables."""
import csv
from datetime import timedelta
from itertools import product
import unittest

import day_flag as study


def slot(n,passed):
    return dict(n=n,passed=passed)


def public(kind):
    path = study.HERE/"summary"/f"day_flag_{kind}.csv"
    with path.open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


class DayFlag(unittest.TestCase):
    def test_unknown_minutes_only_matter_when_they_can_change_the_answer(self):
        day = [slot(6,5)]*7
        self.assertEqual(study.outcome(day+[slot(1,0)]),1)
        self.assertIsNone(study.outcome(day+[slot(5,5)]))
        self.assertEqual(study.outcome(day+[slot(6,6)]),0)
        self.assertEqual(study.outcome([slot(0,0)]*7+[slot(6,6)]),0)
        self.assertRaises(ValueError,study.outcome,day)
        self.assertRaises(ValueError,study.outcome,day+[slot(1,2)])

    def test_stronger_wind_must_recur_in_every_hour(self):
        for needed in (1,4,6):
            for n in range(7):
                for passed in range(n+1):
                    day = [slot(6,0)]*7+[slot(n,passed)]
                    completions = {n-passed+extra>=needed for extra in range(7-n)}
                    expected = int(completions.pop()) if len(completions)==1 else None
                    self.assertEqual(study.outcome(day,needed),expected)

    def test_use_northern_standard_time_after_clock_change(self):
        for w in [study.lh.TRAIN[-1],study.wm.WEEKS[0],study.wm.LAST]:
            def rows():
                for k,s in study.lh.SECTORS.items():
                    for d in range(1,6):
                        for h in range(9,17):
                            delta = 8 if s=="north" and w.month>10 else 7
                            yield dict(station=k,sector=s,init=w,day=d,hour=h,
                                       valid=w+timedelta(days=d,hours=h+delta))
            batch = list(rows())
            self.assertEqual(len(study.calendar(batch,[w])),30)
            self.assertRaisesRegex(ValueError,"Duplicate",study.calendar,batch+[batch[0]],[w])
            self.assertRaisesRegex(ValueError,"Incomplete",study.calendar,batch[1:],[w])
            batch[-1]["valid"] += timedelta(hours=1)
            self.assertRaisesRegex(ValueError,"Wrong local",study.calendar,batch,[w])

    def test_rule_includes_nine_and_withholds_single_class_fit(self):
        k = "SAN_FELIPE"
        f = dict(donors=["LA_PAZ","CABOPULMO"],rate=0,fits={})
        model = dict(local={k:dict(rate=.3,offset=-1)},folds={"north":{"all":f}})
        def hour(speed):
            return dict(speed=speed,init=study.wm.LAST,day=1,valid=study.wm.LAST+timedelta(hours=41),
                        station=k,sector="north",prob=dict(raw=speed<=9,local_offset=speed<=10),
                        x=dict(east=1,north=2,hill=3,sea=4,reverse_hill=5,reverse_sea=6))
        day = [hour(10)]*7+[hour(9)]
        def scores():
            return study.predict(day,model)["scores"]["all"]
        self.assertEqual(scores()["raw"],0)
        day[-1] = hour(9.01)
        self.assertEqual((scores()["raw"],scores()["local_offset"]),(1,0))
        self.assertIsNone(scores()["direction"])
        f["donors"].append(k)
        self.assertRaisesRegex(ValueError,"leakage",scores)
        day[-1]["n"] = 6
        self.assertRaisesRegex(ValueError,"Observation",scores)

    def test_cutoff_unknown_and_withheld(self):
        out = study.counts([(.5,1),(.49,1),(0,None),(.8,None),(None,0),(.1,0)])
        self.assertEqual([out[k] for k in ("hit","missed","unknown_flag","unknown_clear","withheld")],[1]*5)
        self.assertAlmostEqual(out["brier"],(.25+.51**2+.01)/3)

    def test_bounds_against_all_assignments(self):
        triples = [(.2,.8,None),(.55,.55,None),(.6,.5,1),(.99,.1,None)]
        out = study.compare(triples)
        def score(y):
            return sum((b-v)**2-(a-v)**2 for (a,b,_),v in zip(triples,y))/4
        values = [score((a,b,1,c)) for a,b,c in product([0,1],repeat=3)]
        self.assertAlmostEqual(min(values),out["low"])
        self.assertAlmostEqual(max(values),out["high"])
        self.assertEqual((out["added"],out["removed"]),(1,1))
        same = study.compare([(.2,.2,None)])
        self.assertEqual((same["low"],same["high"]),(0,0))

    def test_station_correction_counts_disagreements_only(self):
        def row(a,b,y):
            return dict(y=y,scores={"all":dict(raw=a,local_offset=b)})
        out = study.correction([row(0,1,1),row(0,1,None),row(1,1,None)])
        self.assertEqual((out["fixed"],out["change"],out["low"],out["high"]),(1,-1,-2,0))

    def test_stay_requires_a_common_date(self):
        extra = [(0,0)]*3
        for a,b,expected in [(1,0,"same"),(0,1,"other"),(None,1,"flag_unknown"),
                             (0,None,"event_unknown"),(0,0,"false_flag")]:
            self.assertEqual(study.stay(extra+[(1,a),(0,b)]),expected)
        self.assertEqual(study.stay(extra+[(0,1),(0,None)]),"missed")
        self.assertEqual(study.stay(extra+[(0,None),(0,0)]),"clear_unknown")

    def test_grouped_tables_reconcile(self):
        rows = public("methods")
        self.assertEqual(len(rows),7*4*len(study.METHODS))
        for row in rows+public("sampling"):
            def total(fields):
                return sum(int(row[k]) for k in fields.split())
            self.assertEqual(total("hit false_flag unknown_flag"),int(row["flags"]))
            self.assertEqual(total("flags missed correct_clear unknown_clear withheld"),int(row["days"]))
            self.assertEqual(total("hit false_flag missed correct_clear"),int(row["scored"]))
        for r in public("changes"):
            self.assertLessEqual(float(r["low"]),float(r["high"]))
        for r in public("stays"):
            self.assertEqual(int(r["stays"]),sum(int(v) for k,v in r.items() if k not in ("station","stays")))
        all_rows = public("local")
        index = {(r["sample"],r["station"]):r for r in all_rows}
        for k in study.lh.SECTORS:
            for field in ("days","raw_errors","adjusted_errors","change","low","high"):
                self.assertEqual(sum(int(index[s,k][field]) for s in ("only","without")),
                                 int(index["all","all"][field]))
