"""Public tests for the fixed-calendar preview and saved-plan comparison."""
import csv
from datetime import date
import unittest

import road_history as h


def case(i,prior="within",result="within",scope="free",pair="a|b",first="2026-12-20"):
    return dict(index=i,pair=pair,first=first,scope=scope,wait=False,
                prior=None if prior=="missing" else {},previous=prior,example="direct",
                result=result,misses=["consistency","worse-day"] if result=="direct" else [])


class History(unittest.TestCase):
    def test_same_point_receipt_order_and_complete_hours(self):
        current = dict(init="2026-12-19T12:00:00Z",fetched="2026-12-19T18:00:00Z",
                       data=dict(a=dict(lat=1,lon=1),b=dict(lat=2,lon=2)))
        old = dict(current,init="2026-12-19T00:00:00Z",fetched="2026-12-19T06:00:00Z",hours=152)
        pair = [dict(id="a",state="BCS"),dict(id="b",state="BC")]
        def check(f):
            return h.coverage(f,current,pair,date(2026,12,20))
        self.assertEqual(check(old),"available")
        self.assertEqual(check(None),"missing")
        self.assertEqual(check(dict(old,init="2026-12-18T12:00:00Z")),"wrong_issue")
        self.assertEqual(check(dict(old,hours=151)),"incomplete")
        self.assertEqual(check(dict(old,fetched=current["fetched"])),"order")
        self.assertEqual(check(dict(old,fetched="2026-12-19T18:00:01Z")),"order")
        changed = dict(old["data"],b=dict(lat=2,lon=3))
        self.assertEqual(check(dict(old,data=changed)),"grid")

    def test_all_failures_and_equalities(self):
        a = [(55,60,[])]*5
        b = [(75,70,[9])]*5
        self.assertEqual(h.problems(a,b,100),([],20))
        self.assertEqual(h.problems(a,b,100.001)[0],["daytime"])
        # Mean 60, three qualifying days and two exactly at the loss boundary.
        boundary = [(65,70,[9])]*2+[(80,70,[9])]+[(45,70,[9])]*2
        self.assertEqual(h.problems(a,boundary,1)[0],["daytime"])
        self.assertEqual(h.problems([(80,80,[10])]*5,[(59,65,[10])]*5,1)[0],list(h.RULES))
        with self.assertRaises(ValueError):
            h.problems(a[:4],b[:4],100)

    def test_rounding_cannot_hide_a_threshold_or_calendar_change(self):
        item = dict(saved=10,gain=-10,date="date")
        self.assertTrue(h.same_day(item,dict(item,gain=-10+1e-10)))
        self.assertFalse(h.same_day(item,dict(item,gain=-10-1e-10)))
        self.assertFalse(h.same_day(item,dict(item,saved=10-1e-10)))
        self.assertFalse(h.same_day(item,dict(item,date="different")))

    def test_missing_previous_keeps_next_failure_but_cannot_raise_a_warning(self):
        missing = case(1,"missing","direct")
        with self.assertRaises(ValueError):
            h.flags(missing)
        rows = [missing,case(2,"direct","over"),case(3,"over"),case(4),
                case(5,"mixed","direct"),case(5,"mixed","direct","beach_all")]
        tables = h.tables(rows)
        reasons = [r for r in tables["reasons"] if r["rule"]=="consistency"]
        self.assertEqual([(r["failed"],r["alone"]) for r in reasons],[(3,0),(2,0)])
        a,b,d,r = [row for row in tables["prediction"] if row["unit"]=="combinations"]
        self.assertTrue(all(row["matched"]==4 for row in (a,b,d,r)))
        self.assertEqual([row["errors"] for row in (a,b,d,r)],[2,2,1,2])
        self.assertEqual([r[k] for k in ("missed_loss","false_warning","detected_loss","retained")],[1]*4)
        self.assertEqual((r["drop_issue_min"],r["drop_issue_max"]),(-1,1))
        self.assertEqual((r["drop_route_min"],r["drop_route_max"]),("",""))
        with self.assertRaises(ValueError):
            h.tables(rows+[case(5,"within","direct","beach_all")])

    def test_overlapping_days_count_once(self):
        rows = [case(i,first=f"2026-12-{d:02d}") for i,d in enumerate([25,20,26,21,30,20])]
        self.assertEqual(h.disjoint(rows),3)
        self.assertEqual(h.disjoint([]),0)

    def test_public_tables_match_the_same_sample_and_additional_warnings(self):
        def read(k,unit):
            path = h.HERE/"summary"/("road_history_"+k+".csv")
            with path.open(encoding="utf8",newline="") as f:
                return [r for r in csv.DictReader(f) if r["unit"]==unit]
        for unit,total,n in (("cases",99,96),("combinations",59,56)):
            groups = {r["group"]:r for r in read("coverage",unit)}
            self.assertEqual(int(groups["all"]["total"]),total)
            self.assertEqual(int(groups["unmatched"]["total"]),total-n)
            self.assertEqual(int(groups["matched"]["total"]),n)
            prediction = read("prediction",unit)
            self.assertEqual([r["method"] for r in prediction],list(h.METHODS))
            for r in prediction:
                self.assertEqual(int(r["matched"]),n)
                self.assertEqual(int(r["missed_loss"])+int(r["detected_loss"]),int(groups["matched"]["losses"]))
                self.assertEqual(int(r["false_warning"])+int(r["missed_loss"]),int(r["errors"]))
                self.assertEqual(int(r["retained"])+int(r["false_warning"]),n-int(groups["matched"]["losses"]))
            direct,road = prediction[-2:]
            added = groups["added_by_road"]
            self.assertEqual(int(road["detected_loss"])-int(direct["detected_loss"]),int(added["losses"]))
            self.assertEqual(int(road["false_warning"])-int(direct["false_warning"]),
                             int(added["total"])-int(added["losses"]))
            singles = sum(int(r["alone"]) for r in read("reasons",unit))
            self.assertEqual(singles+int(groups["multiple"]["total"]),int(groups["direct_failure"]["total"]))
