"""Standalone checks for the stay explanations and aggregate tables."""
import csv
from itertools import product
import unittest
from xml.etree import ElementTree

import stay_time as st
import stay_time_chart as chart


def public(name):
    with (st.SUMMARY/("stay_"+name+".csv")).open(encoding="utf8",newline="") as f:
        return [{k:v if k=="rule" else float(v) if k.startswith("omit") else int(v)
                 for k,v in row.items()} for row in csv.DictReader(f)]


def trip(misses,slots=8,name="b"):
    return dict(misses=misses,gains=[max(0,slots-j) for j in range(9)],target=name,
                map="missing",floor=False,cells=("a",name),wins=2)


class StayTime(unittest.TestCase):
    def test_single_and_multiple_misses(self):
        home = [(40,40,[])]*4
        away = [(90,90,list(range(9,17)))]*2+home[:2]
        x = st.assess(home,away,50,None,None)
        self.assertEqual(x["misses"],["consistency"])
        self.assertEqual(x["gains"],list(range(16,7,-1)))
        self.assertEqual(x["latest"],17)
        y = st.assess(home,away[1:]+home[:1],50,None,None)
        self.assertEqual(y["misses"],["destination","daytime","consistency"])
        self.assertTrue(y["floor"])
        self.assertEqual(y["latest"],13)
        self.assertEqual(y["map"],"direct")

    def test_distance_floor_and_approach(self):
        refs = [19999]*4
        check = lambda gain,lengths:st.distance_test(gain,19,refs,lengths)
        self.assertEqual(check(15.94,refs),(None,"direct"))
        self.assertEqual(check(16,[20000]*4),(20,"within"))
        self.assertEqual(check(16,[20000,20000.01]*2),(20,"mixed"))
        self.assertEqual(check(16,[20000.01]*4),(20,"over"))
        self.assertEqual(st.distance_test(16,19,["endpoint"]*4,[None]*4),(20,"missing"))
        self.assertEqual(st.distance_test(16,19,[999]*4,[1000]*4),(20,"missing"))

    def test_lower_rank_only_when_one_change_suffices(self):
        a,b,c = trip(["consistency","daytime"]),trip(["consistency"],5),trip(["consistency"],8,"c")
        row = dict(kind="stay",days=4,ranked=[a,b,c])
        self.assertEqual(st.choose(row,"any",None),(1,b))
        self.assertEqual(st.choose(row,"consistency",12),(2,c))
        self.assertIsNone(st.choose(row,"consistency",15))
        self.assertIsNone(st.choose(row,"daytime",9))
        for kind in ["move","watch"]:
            self.assertIsNone(st.choose(dict(row,kind=kind),"any",None))

    def test_multiple_alternatives_and_rules_count_once(self):
        options = [trip(["consistency"]),trip(["worse-day"],8,"c")]
        rows = [dict(origin="a",index=i,start=i,kind="stay",days=4,ranked=options) for i in range(2)]
        summary,_,changes = st.summarize(rows,4,0)
        self.assertEqual(summary[1]["any_after"],2)
        self.assertEqual(summary[1]["multiple_rules"],2)
        self.assertEqual([r["lower_rank"] for r in changes if r["setup"]==12 and r["rule"]=="worse-day"],[2])

    def test_every_public_group_has_a_balanced_denominator(self):
        totals,checks,changes = map(public,("time","checks","changes"))
        samples = [(0,n) for n in st.LENGTHS]+[(1,4)]
        self.assertEqual((len(totals),len(checks),len(changes)),(28,49,224))
        for (first,n),hour in product(samples,st.SETUPS):
            def group(rows):
                return [r for r in rows if r["first"]==first and r["days"]==n and r.get("setup",hour)==hour]
            r, = group(totals)
            a = group(checks)
            b = {x["rule"]:x for x in group(changes)}
            self.assertEqual(r["searches"],384 if first else 640)
            self.assertEqual(r["searches"],r["move"]+r["watch"]+r["stay"])
            self.assertTrue(0<=r["lead_after"]<=r["enough"]<=r["positive"]<=r["stay"])
            self.assertEqual(r["tie"],r["tie_clear"]+r["tie_setup"]+r["tie_other"])
            self.assertEqual(sum(x["shown"] for x in a),r["stay"])
            self.assertEqual(sum(x["alone"] for x in a),r["single"])
            self.assertEqual({x["rule"] for x in a},set(st.REASONS))
            self.assertEqual(set(b),{*st.REASONS,"any"})
            self.assertEqual(b["any"]["changed"],r["any_after"])
            self.assertEqual(r["any_after"]+r["multiple_rules"],sum(b[k]["changed"] for k in st.REASONS))
            for x in a:
                self.assertTrue(0<=x["alone"]<=x["shown"]<=x["failed"]<=r["stay"])
                self.assertLessEqual(b[x["rule"]]["changed"],x["anywhere"])
            for x in b.values():
                self.assertEqual(sum(x[k] for k in st.MAPS),x["changed"])
                self.assertEqual(x["direct"],x["below_floor"]+x["distance_only"])
                self.assertTrue(0<=x["omit_low"]<=x["omit_high"]<=1)
                self.assertTrue(0<=x["cells"]<=x["routes"]<=x["changed"])

    def test_four_day_result_and_chart(self):
        self.assertEqual(chart.cases(),[("9 AM",78,0,12),("Noon",78,0,12),("3 PM",78,3,9),("5 PM",78,3,9)])
        self.assertEqual(chart.chart(),chart.OUTPUT.read_text(encoding="utf8"))
        figure = ElementTree.fromstring(chart.chart())
        self.assertEqual(len(figure.findall(".//{*}rect")),49)
        self.assertTrue(figure.find("{*}desc").text)
        row, = [r for r in public("time") if not r["first"] and r["days"]==4 and r["setup"]==12]
        self.assertEqual([row[k] for k in ("stay","single","lead_after","any_after")],[453,23,23,25])


if __name__=="__main__":
    unittest.main()
