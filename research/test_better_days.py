"""Portable synthetic and aggregate checks. No access to the station archive."""
from html import unescape
from itertools import product
import json
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import better_days as study
import better_forecasts as source
import better_view as view
import sites


def decision(cut,km=100):
    origin = [(40,40,[]) for _ in cut]
    target = [(40+c,40+c,list(range(9,17)) if c>=40 else []) for c in cut]
    return study.decide(origin,target,km)


class TripDays(unittest.TestCase):
    def test_literal_design_and_histories(self):
        source.check_design()
        self.assertEqual(len(source.EXTRA),7)
        self.assertEqual(len(set(source.EXTRA)|set(source.lh.ISSUES)),10)
        self.assertTrue(all(t+7*source.DAY<source.prospective.FIRST for t in source.EXTRA))
        with self.assertRaises(ValueError):
            source.request({},source.prospective.FIRST)

    def test_gust_units_missing_hours_and_initialization(self):
        order = list(source.lh.SECTORS)
        def verify(index=0,value=None,unit="km/h"):
            series = [20]*168
            series[index] = value
            grids = {k:{"wind_gusts_10m":series} for k in order}
            payload = [{"hourly_units":{"wind_gusts_10m":unit}} for _ in order]
            with patch.object(source.lh,"validate",return_value=grids):
                return source.verify_grid(json.dumps(payload),source.EXTRA[0],order)
        self.assertEqual(set(verify()),set(order))
        for args in ((1,None),(167,False),(14,-1),(16,float("nan")),(0,40,"mph")):
            with self.assertRaises(ValueError):
                verify(*args)

    def test_full_date_and_gust_weight(self):
        g = dict(wind_speed_10m=[0]*168,wind_gusts_10m=[0]*168)
        for h in range(9,17):
            g["wind_gusts_10m"][24+h] = 45*study.lh.KMH
        self.assertEqual(study.daily(g,24),(75,81.25,[]))
        self.assertEqual(study.daily(g,144),(100,100,list(range(9,17))))
        for i in (0,145,-1):
            with self.assertRaises(ValueError):
                study.daily(g,i)

    def test_tie_can_block_only_the_four_day_stay(self):
        gains = [40,40,0,0,40]
        rows = [decision(gains[:n]) for n in (2,3,4,5)]
        self.assertEqual([r["planner"] for r in rows],[True,True,False,True])
        self.assertTrue(all(r["relaxed"] for r in rows))
        self.assertEqual([r["gain"] for r in rows],[13,13,13,21])

    def test_days_distance_and_loss_cutoffs(self):
        self.assertTrue(decision([40,10],200)["planner"])
        self.assertFalse(decision([40,9.99])["planner"])
        self.assertFalse(decision([40,9.99],200)["relaxed"])
        self.assertTrue(decision([40,40,-10])["planner"])
        self.assertFalse(decision([40,40,-10.01])["relaxed"])
        for d in (-1,0,201):
            with self.assertRaises(ValueError):
                decision([40,40],d)

    def test_ties_and_quota_are_based_on_forecasts(self):
        def option(name,km,wins,gain,sector="south"):
            return dict(days=4,issue="monday",sector=sector,week=1,km=km,wins=wins,gain=gain,
                        mean=True,route=("x",name),predicted=dict(raw=4-1e-11),planner=False,relaxed=False)
        rows = [option("b",31,2,9),option("a",31,2,9),option("c",32,3,8),
                option("d",20,2,3),option("e",10,2,10,"north")]
        study.select(rows)
        self.assertEqual([r["calls"]["half"] for r in rows],[True,True,True,False,True])
        self.assertEqual([r["calls"]["majority"] for r in rows],[False,False,True,False,False])
        self.assertEqual([r["calls"]["largest"] for r in rows],[False,True,False,False,False])
        self.assertTrue(all(r["calls"]["raw"] for r in rows))

    def test_shared_reports_cancel_before_bounds(self):
        weights = {"u":{"a":1,"b":-1},"v":{"a":1,"c":-1}}
        blocks = {"a":(0,6),"b":(1,2),"c":(0,1)}
        diff = study.change([dict(index="u")],[dict(index="v")],weights,blocks,2)
        exact = [((a-b)-(a-c))/12 for a,b,c in product(range(7),range(1,4),range(2))]
        self.assertEqual((diff["low"],diff["high"]),(min(exact),max(exact)))
        self.assertEqual(diff["cost_low"],diff["low"])
        self.assertEqual(study.change([],[dict(index="v")],weights,blocks,2)["cost_low"],2)

    def test_threshold_uncertainty_and_clear_losses(self):
        rows = [dict(days=4,low=a,high=b) for a,b in [(24,25),(23,24),(-2,-1),(-1,0)]]
        self.assertEqual(study.classify(rows),dict(moves=4,met=1,short=2,unresolved=1,loss=1))

    def test_every_published_policy_and_table(self):
        scores = view.build()
        self.assertEqual(len(scores),33)
        primary = scores["monday_4_all"]
        self.assertEqual((primary["ties"],primary["earlier"]),(3,3))
        a,b = primary["planner"],primary["majority"]
        self.assertEqual((a["lo"],a["hi"],a["off"]["moves"],a["on"]["moves"]),(-124,-107,6,3))
        self.assertEqual((b["lo"],b["hi"]),(36,95))
        self.assertGreater(scores["monday_4_pair2"]["planner"]["lo"],0)
        self.assertEqual(scores["monday_5_all"]["planner"]["lo"],0)
        self.assertEqual(scores["tuesday_5_all"]["planner"]["hi"],-89)
        self.assertEqual(view.RULES,study.RULES)

    def test_malformed_aggregates_fail(self):
        row = dict(moves="1",met="1",short="1",loss="0",unresolved="0",starts="10")
        with self.assertRaises(ValueError):
            view.stats(row,10,4)
        for lo,hi in [("nan","0"),("1","0"),("0","0.002")]:
            with self.assertRaises(ValueError):
                view.reports(dict(low=lo,high=hi),1,None)
        with self.assertRaises(ValueError):
            view.reports(dict(low=0,high=0,cost_low=0,cost_high=0),40,1)

    def test_embedded_public_data_and_accessible_chart(self):
        self.assertEqual(view.populated(),view.PAGE.read_text(encoding="utf8"))
        self.assertEqual(unescape(sites.research_page(view.PAGE)),view.populated())
        self.assertEqual(view.chart(),view.OUTPUT.read_text(encoding="utf8"))
        svg = ElementTree.fromstring(view.chart())
        self.assertTrue(svg.find("{*}desc").text)
        self.assertEqual(svg.get("role"),"img")


if __name__=="__main__":
    unittest.main()
