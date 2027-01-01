"""Checks for the station comparison using synthetic inputs and published counts."""
from collections import Counter
from html import unescape
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import gain_size as audit
import gain_size_view as view
import sites


def case(week, gain, low, high=None, route=("A","B")):
    return dict(week=week, route=route, gain=gain, calls=[n for n in audit.CUTS if gain>=n],
                low=low, high=low if high is None else high)


class GainSize(unittest.TestCase):
    def test_ranges_and_floating_thresholds(self):
        for value,expected in [(-40,"negative"),(-0.5,"negative"),(0,"below"),(4.99,"below"),
                               (5-1e-11,"5-7"),(7.99,"5-7"),(8,"8-11"),(12,"12+"),(37,"12+")]:
            self.assertEqual(audit.band(value),expected)
        for value in (38,-41,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                audit.band(value)

    def test_direction_and_week_order(self):
        rows = [case(1,5,3),case(2,9,6),case(3,11,4,7),case(4,5,2),case(5,20,1,route=("B","A"))]
        result = audit.order(rows)
        self.assertEqual(result,dict(starts=5,repeated_routes=1,ranked_routes=1,comparisons=6,
                                     no_choice=1,right=4,wrong=0,tie=0,uncertain=1))
        self.assertEqual(audit.order(rows[::-1]),result)
        with self.assertRaises(ValueError):
            audit.order(rows+[rows[0]])

    def test_tie_is_distinct_from_unresolved_or_wrong(self):
        def count(key,lo,hi):
            return audit.order([case(1,5,10),case(2,6,lo,hi)])[key]
        self.assertEqual(count("wrong",8,9),1)
        self.assertEqual(count("uncertain",9,10),1)
        self.assertEqual(count("tie",10,10),1)
        self.assertEqual(count("right",11,12),1)
        same = audit.order([case(1,6,10),case(2,6+1e-11,-10)])
        self.assertEqual(same["ranked_routes"],0)
        self.assertEqual(same["no_choice"],1)

    def test_difference_uses_shared_reading_once(self):
        left,right = Counter(a=2,b=-1,c=1),Counter(a=1,b=-1)
        values = {"a":(1,2),"b":(2,3),"c":(2,1)}
        answers = []
        for a,b,c in product(range(1,4),range(2,6),range(2,4)):
            answers.append(((2*a-b+c)/2-(a-b))/6)
        self.assertEqual(audit.difference(left,right,values,2,1),(min(answers),max(answers)))
        self.assertEqual(audit.difference(left,left,values,2,2),(0,0))
        self.assertEqual(audit.difference(left,{},values,1,0),(None,None))

    def test_cost_applies_only_to_selected_moves(self):
        rows = [case(1,13,30),case(2,9,-12),case(3,6,29,30),case(4,4,36)]
        coeff = {(r["week"],r["route"]):{r["week"]:-1 if r["low"]<0 else 1} for r in rows}
        blocks = {r["week"]:(abs(r["low"]),r["high"]-r["low"]) for r in rows}
        a,b,c = list(audit.policies(rows,coeff,blocks))
        self.assertEqual((a["moves"],a["unresolved"],a["missed"],a["loss"]),(3,1,1,1))
        self.assertEqual((b["moves"],b["short"],b["missed"]),(2,1,1))
        self.assertEqual((c["moves"],c["low"],c["cost_low"],c["change_low"]),(1,1.25,0,-18/24))
        self.assertEqual(c["change_cost_low"],-18/24+2.5)
        self.assertEqual(audit.describe([],coeff,blocks)["low"],None)
        none = list(audit.policies(rows[-1:],coeff,blocks))[0]
        self.assertEqual((none["moves"],none["missed"],none["high"]),(0,1,0))

    def test_results_and_isolated_view(self):
        data = view.build()
        self.assertEqual(len(data),18)
        raw = data["monday_raw"]
        self.assertEqual(raw["all"]["all"],[38,28,6,0,8])
        self.assertEqual(raw["north"]["choices"][12]["lo"],285)
        self.assertEqual(raw["south"]["choices"][12]["hi"],-112)
        self.assertIsNone(data["tuesday_donor_rate"]["all"]["choices"][5]["forecast"])
        self.assertEqual(view.populated(),unescape(sites.research_page(view.PAGE)))
        self.assertEqual(view.OUTPUT.read_text(encoding="utf8"),view.chart())
        ElementTree.fromstring(view.chart())
        with TemporaryDirectory() as temp:
            path = Path(temp)/view.PAGE.name
            self.assertEqual(sites.research_page(path),"")
            for changed in (view.PAGE.read_bytes()+b" ",(view.HERE/"retention_view.html").read_bytes()):
                path.write_bytes(changed)
                self.assertEqual(sites.research_page(path),"")

    def test_reject_damaged_summaries(self):
        reader = view.read
        for field in ("moves","missed","low","cost_high","change_cost_low"):
            def altered(name,column):
                values = reader(name,column)
                if name=="minimum":
                    values["monday","raw","all","5"][field] = "555"
                return values
            with patch.object(view,"read",altered),self.assertRaises(ValueError):
                view.build()
