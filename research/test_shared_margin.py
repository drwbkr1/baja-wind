"""Forecast margins, strictly earlier fits, joint missing outcomes and offline display."""
import csv
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import margin_view as view
import shared_margin as m
import sites


class SharedMargin(unittest.TestCase):
    def test_all_offers_and_disjoint_issues(self):
        for mask in range(256):
            a = [9 if mask&(1<<i) else 9.01 for i in range(8)]
            b = list(reversed(a))
            for ready in m.SETUPS:
                starts = [h for h in range(ready,15) if all(
                    a[i]==b[i]==9 for i in (h-9,h-8,h-7))]
                r = m.options(a,b,ready)
                self.assertEqual(r["hours"]["first"],min(starts,default=None))
                self.assertEqual(r["hours"]["last"],max(starts,default=None))
                self.assertEqual(r["hours"]["widest"],r["hours"]["first"])
                self.assertEqual(r["margin"]["both"],0 if starts else None)
        with self.assertRaises(ValueError):
            m.options([8]*7,[8]*8,9)

    def test_lowest_peak_of_both_and_latest_can_differ(self):
        a = [9,5,5,5,9,9,9,9]
        b = [8,8,8,8,8,5,5,5]
        result = m.options(a,b,9)
        self.assertEqual(result["hours"],dict(first=9,widest=10,latest=14,last=14))
        self.assertEqual(result["margin"],dict(both=0,latest=1))
        self.assertEqual(m.options(a,b,12)["hours"]["widest"],12)

    def test_only_past_resolved_choices_in_the_correct_fold(self):
        def donor(station,sector,met,margin):
            return dict(station=station,sector=sector,date="2026-11-12",period="development",
                        setup=9,hours={"first":9},outcomes={"first":met},
                        margin=dict(both=margin,latest=margin))
        donors = [donor("a","north",0,0),donor("b","north",1,1),donor("c","south",1,1),
                  donor("d","south",None,1),donor("e","south",0,0.99)]
        p = dict(donors[0],period="extension",date="2026-12-01",margin=dict(both=1,latest=1))
        del p["outcomes"]
        fit = m.fit(donors,p)
        self.assertEqual(fit["sector_base"],[0.5,2])
        self.assertEqual(fit["sector_both"],[2.5/6,1])
        self.assertEqual(fit["station_base"],[2/5,3])
        self.assertEqual(fit["history"],[2/3,1])
        self.assertEqual(m.fit(donors[:2]+donors[3:],p)["sector_both"],[2/3,0])
        with self.assertRaises(ValueError):
            m.fit([*donors,dict(donors[0],date=p["date"])],p)
        with self.assertRaises(ValueError):
            m.fit(donors,dict(p,outcomes={}))

    def test_same_unknown_is_not_two_independent_events(self):
        row = dict(hours=dict(first=9,last=9),outcomes=dict(first=None,last=None),
                   estimates=dict(sector_base=[.5,5],sector_both=[.25,2]))
        self.assertEqual(m.paired([row],"last")["low"],0)
        r = m.risk([row],"sector_base")
        self.assertEqual((r["low"],r["high"],r["brier"]),(0,0,None))
        r = m.risk([row],"sector_both")
        self.assertEqual((r["low"],r["high"]),(-.1875,.3125))
        row["hours"]["last"] = 10
        row["outcomes"]["last"] = 1
        pair = m.paired([row],"last")
        self.assertEqual((pair["low"],pair["high"],pair["unresolved"]),(0,1,1))

    def test_same_date_is_not_the_same_minute(self):
        def miss(k,date,week,excess):
            return dict(station=k,date=date,issue=week,excess=excess,hours={"first":9},outcomes={"first":0})
        group = [miss("a",1,1,[1]),miss("b",1,1,[2]),miss("a",2,2,[3]),miss("c",2,2,[3])]
        counts = m.recurrence(group)
        self.assertEqual((counts["same_date"],counts["same_minute"]),(4,2))
        self.assertEqual((counts["repeat_stations"],counts["repeat_and_minute"]),(1,1))

    def test_public_totals_and_reviewed_page(self):
        values = view.build()
        self.assertEqual(sum(map(len,values.values())),38)
        for data in values.values():
            for method in m.METHODS:
                total = data["all"][method]
                for weekly in (True,False):
                    parts = [r[method] for key,r in data.items() if key!="all" and key.startswith("2026")==weekly]
                    for k,v in total.items():
                        self.assertEqual(sum(p[k] for p in parts),v)
        self.assertEqual(unescape(sites.research_page(view.PAGE)),view.populated())
        with TemporaryDirectory() as folder:
            path = Path(folder)/view.PAGE.name
            self.assertEqual(sites.research_page(path),"")
            path.write_bytes(view.PAGE.read_bytes()+b" ")
            self.assertEqual(sites.research_page(path),"")
        with (m.HERE/"summary/shared_margin_risk.csv").open(encoding="utf8",newline="") as f:
            scores = list(csv.DictReader(f))
        self.assertEqual(len(scores),126)
        for row in scores:
            self.assertLessEqual(float(row["low"]),float(row["high"]))
            self.assertLessEqual(int(row["resolved"]),int(row["offers"]))
            if row["method"]==row["reference"]:
                self.assertEqual(float(row["low"]),0)
                self.assertEqual(float(row["high"]),0)
