"""Offline synthetic cases and grouped public checks for the stay comparison."""
import csv
from unittest import TestCase

import stay
import stay_chart


def site(value,slots=()):
    return (value,value,slots)


class Stay(TestCase):
    def test_two_big_dates_only_and_a_later_setup(self):
        here = [site(50)]*5
        away = [site(100,range(9,17))]*2+[site(50)]*3
        diff = stay.explain(here,away,100)
        self.assertEqual(diff["misses"],["consistency"])
        self.assertEqual((diff["wins"],diff["hours"],diff["noon"]),(2,16,13))
        self.assertEqual(stay.explain(here,away,101)["misses"],["daytime","consistency"])
        with self.assertRaises(ValueError):
            stay.explain(here,away[:-1],100)

    def test_only_one_rule_changes_and_original_order_survives(self):
        first = dict(wins=2,misses=["consistency","worse-day"])
        second = dict(wins=1,misses=["consistency"])
        third = dict(wins=2,misses=["consistency"],noon=4)
        extra = dict(third,noon=15)
        ranked = [first,second,third,extra]
        self.assertEqual(stay.choose(dict(kind="stay",ranked=ranked)),("added",third))
        self.assertEqual(stay.choose(dict(kind="stay",ranked=ranked[:2])),(None,None))
        self.assertEqual(stay.choose(dict(kind="watch",ranked=[])),(None,None))

    def test_next_issue_and_cutoff_at_either_camp(self):
        point = dict(lat=0,lon=0)
        run = dict(init="2026-12-18T00:00:00Z",fetched="2026-12-18T07:10:00Z",
                   data=dict(a=point,b=point))
        row = dict(index=0,origin="a",choice=dict(id="b"),dates=["Dec 19, 2026"])
        pool = dict(a=dict(state="BCS"),b=dict(state="BC"))
        check = lambda runs:stay.follow(row,runs,pool)["status"]
        self.assertEqual(check([run]),"outside")
        self.assertEqual(check([run,None,run]),"missing")
        later = dict(run,init="2026-12-18T12:00:00Z",fetched="2026-12-19T07:00:00Z")
        self.assertEqual(check([run,later]),"late")
        pool["a"],pool["b"] = pool["b"],pool["a"]
        self.assertEqual(check([run,later]),"late")
        for bad in [dict(later,init="2026-12-19T00:00:00Z"),dict(later,fetched=run["fetched"]),
                    dict(later,data=dict(a=point,b=dict(lat=1,lon=0)))]:
            with self.assertRaises(ValueError):
                check([run,bad])

    def test_denominators_keep_unavailable_receipts_out_of_the_totals(self):
        def test_row(**later):
            choice = dict(id="b",noon=6)
            return dict(index=1,origin="a",choice=choice,ranked=[choice],next=later)
        rows = [test_row(status="missing"),test_row(status="matched",noon=-2,wins=3,misses=[]),
                test_row(status="matched",noon=6,wins=2,misses=["consistency"])]
        r = stay.drive_totals(rows)
        self.assertEqual((r["drives"],r["matched"],r["net"],r["initial_net"],r["next_net"]),(3,2,18,12,4))
        self.assertEqual((r["next_three"],r["next_three_noon"],r["next_two_noon"],r["next_loss"]),(1,0,1,1))

    def test_public_reconciliation(self):
        def read(name):
            with (stay_chart.ROOT/(name+".csv")).open(encoding="utf8") as f:
                return list(csv.DictReader(f))
        reasons = read("stay_reasons")
        groups = read("stay_drives")
        for row in read("stay"):
            key = row["period"],row["radius"]
            original,added = [r for r in groups if (r["period"],r["radius"])==key]
            self.assertEqual(row["move"],original["drives"])
            self.assertEqual(row["two_wins_only"],added["led"])
            self.assertEqual(int(row["starts"]),sum(int(row[k]) for k in ("move","stay","watch")))
            for r in (original,added):
                self.assertEqual(int(r["drives"]),sum(int(r[k]) for k in ("late","missing","outside","matched")))
                self.assertLessEqual(int(r["next_three_noon"]),int(r["next_two_noon"]))
                self.assertLessEqual(int(r["next_two_noon"]),int(r["matched"]))
            if key[0]=="all":
                subset = [x for x in reasons if x["radius"]==key[1]]
                self.assertEqual(sum(int(x["five_after_noon"]) for x in subset),int(row["five_after_noon"]))
                for x in subset:
                    self.assertEqual(x["stays"],row[x["reason"].replace("-","_")])
        self.assertEqual(stay_chart.draw(reasons),(stay_chart.ROOT/"stay.svg").read_text(encoding="utf8"))
