"""Synthetic reversal cases and read-only checks on the public comparison."""
import csv
from unittest import TestCase

import outing
import reversals as study
import reversals_chart as chart


def example(a="a",b="b",week=1,move=True):
    return dict(init=week,origin=a,target=b,start=12,calls={"raw":{"count":move}})


def reports(cases,counts):
    return {k:None if counts[k[:2]] is None else int(k[2]<=counts[k[:2]])
            for c in cases for k in outing.weights(c)}


class Reversals(TestCase):
    def test_common_history_ties_abstention_and_reversed_order(self):
        mixed = [(1,1,0)]*5+[(2,0,1)]*4+[(3,1,1)]*4+[(4,0,0)]*4
        self.assertEqual(study.rank(mixed),dict(dates=17,gap=-1,order=-1))
        self.assertEqual(study.rank(mixed,1),dict(dates=12,gap=4,order=1))
        self.assertEqual(study.rank(mixed[1:])["order"],0)
        self.assertEqual(study.rank(mixed[:9])["order"],0)
        self.assertEqual(study.rank(mixed[:10])["order"],-1)

    def test_threshold_counts_and_sums_can_disagree_in_both_directions(self):
        self.assertEqual(study.calls([.49]*5,[.5]*5),dict(count=True,sum=False))
        self.assertEqual(study.calls([.5]*5,[.75]*5),dict(count=False,sum=True))
        self.assertEqual(study.calls([0]*5,[.25]*4+[0]),dict(count=False,sum=True))
        self.assertEqual(study.calls([1]*5,[1]*5),dict(count=False,sum=False))
        for bad in ([0]*4,[1]*6,[float("nan")]*5,[-1]*5,[1.1]*5):
            with self.assertRaises(ValueError):
                study.calls([0]*5,bad)

    def test_fail_closed_before_join(self):
        with self.assertRaisesRegex(ValueError,"Choices differ"):
            study.verify_dates(None,{},None,None)
        with self.assertRaisesRegex(ValueError,"Invalid prediction"):
            study.predict(dict(hour=12,init=study.wm.LAST),dict(labels=[]),None)
        with self.assertRaisesRegex(ValueError,"Invalid prediction"):
            study.predict(dict(hour=12,init=study.archive.LOCK),{},None)
        with self.assertRaisesRegex(ValueError,"calendar"):
            study.choices([],[])

    def test_same_direction_repeats_on_one_route_and_some_dates_tie(self):
        cases = [example(week=t,move=t!=2) for t in range(1,5)]
        counts = {(t,"a"):2 for t in range(1,5)}
        counts.update({(t,"b"):v for t,v in enumerate([3,5,2,0],1)})
        row = study.summary(cases,reports(cases,counts),"raw","count")
        self.assertEqual([row[k] for k in ("better","tied","worse","moves","missed")],[2,1,1,3,1])
        self.assertEqual([row[k] for k in ("pairs_better","pairs_hit","low","high")],[1,1,-1,-1])

    def test_shared_unknown_sums_and_strict_reversals(self):
        cases = [example(),example("b","c")]
        obs = reports(cases,{(1,"a"):0,(1,"b"):None,(1,"c"):5})
        row = study.summary(cases,obs,"raw","count")
        self.assertEqual((row["low"],row["high"],row["move_unknown"]),(5,5,2))
        self.assertEqual([study.outcome(*gap) for gap in [(1,2),(-3,-1),(0,2),(-3,0),(0,0)]],
                         ["better","worse","unknown","unknown","tied"])
        with self.assertRaises(ValueError):
            study.timing(cases,obs,"raw","count",[1])

    def test_timing_respects_whole_weeks_and_time_invariant_choices(self):
        cases = [example(week=t,move=t==1) for t in (1,2)]
        cases += [example("b","c",week=t) for t in (1,2)]
        obs = reports(cases,{(1,"a"):1,(2,"a"):4,(1,"b"):5,(2,"b"):0,(1,"c"):4,(2,"c"):2})
        r = study.timing(cases,obs,"raw","count",[1,2])
        self.assertEqual((r["actual"],r["minimum"],r["below"],r["equal"],r["above"]),(5,-3,1,1,0))
        self.assertEqual(study.timing(cases[2:],obs,"raw","count",[1,2])["equal"],2)

    def test_public_totals_and_timing_counts(self):
        def read(name):
            with (chart.ROOT/(name+".csv")).open(encoding="utf8") as f:
                return list(csv.DictReader(f))
        rows = read("reversals")
        self.assertEqual(len(rows),540)
        primary = {}
        for row in rows:
            for prefix,n in [("","choices"),("move_","moves")]:
                self.assertEqual(int(row[n]),sum(int(row[prefix+k]) for k in ("better","worse","tied","unknown")))
            self.assertEqual(int(row["better"]),int(row["missed"])+int(row["move_better"]))
            if row["period"]=="five":
                self.assertEqual(row["low"],row["high"])
                primary[row["sector"],row["method"],row["rule"]] = int(row["low"])
        for row in read("reversals_timing"):
            self.assertEqual(sum(int(row[k]) for k in ("below","equal","above")),120)
            self.assertGreater(int(row["equal"]),0)
            self.assertEqual(primary.pop((row["sector"],row["method"],row["rule"])),int(row["actual"]))
        self.assertFalse(primary)
        self.assertEqual(chart.draw(rows),(chart.ROOT/"reversals.svg").read_text(encoding="utf8"))
        for r in rows:
            r["choices"] = "19"
        with self.assertRaises(ValueError):
            chart.draw(rows)
