"""Public-only checks. Synthetic station labels and generated summaries."""
from hashlib import sha256
from html import unescape
from itertools import permutations
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import borrow_view as view
import borrow_wind as study
import sites


class BorrowTests(unittest.TestCase):
    def setUp(self):
        self.sectors = {k:"north" if k<"d" else "south" for k in "abcdef"}

    def test_same_fold_after_reversing(self):
        for abc in ("abc","def"):
            for a,b,c in permutations(abc):
                f = study.donors((a,b),self.sectors)
                back = study.donors((b,a),self.sectors)
                for m in ("third","opposite","pooled",*study.SINGLE):
                    self.assertEqual(f[m],back[m])
                    self.assertEqual(*f[m])
                    self.assertFalse({a,b}.intersection(f[m][0]))
                self.assertEqual(f["third"],((c,),(c,)))
                self.assertEqual(set(f["pooled"][0]),set("abcdef")-{a,b})
                self.assertEqual({f[m][0][0] for m in study.SINGLE},set("abcdef")-set(abc))
                self.assertEqual(f["split"],((a,),(c,)))
                self.assertEqual(f["copy"],((a,),(a,)))
                self.assertEqual(f["start"],((a,),()))
                self.assertEqual(f["end"],((),(b,)))
                self.assertEqual(back["local_offset"],((b,),(a,)))
        for route in (("a","a"),("a","f")):
            with self.assertRaises(ValueError):
                study.donors(route,self.sectors)
        with self.assertRaises(ValueError):
            study.donors(("a","b"),self.sectors|{"g":"south"})

    def test_missing_endpoints_and_shift_weight(self):
        data = {"c":2,"d":-1,"e":1,"f":-4}
        f = study.donors(("a","b"),self.sectors)
        self.assertEqual(study.shift(data,f["pooled"][0]),-.5)
        self.assertEqual(study.shift(data,f["third"][1]),2)
        self.assertEqual(study.shift(data,()),0)
        with self.assertRaises(ValueError):
            study.shift({"c":float("nan")},("c",))

    def test_common_shift_preserves_order_but_changes_calls(self):
        # Five hours with one station just above the new cutoff are enough.
        def gain(change):
            home,away = (study.adjust(speed,change) for speed in (9,8))
            self.assertEqual(home[1]-away[1],1)
            return 5*(away[0]-home[0])
        self.assertEqual(gain(0),0)
        self.assertEqual(gain(1),5)
        self.assertEqual(gain(2),0)
        self.assertEqual(study.adjust(.1,-2),(1,0))
        for d in study.SHIFTS.values():
            for speed in (0,9-d,9-d+.01,25):
                self.assertEqual(study.adjust(speed,d)[0],int(speed<=9-d))
        for x in (-1,float("inf"),float("nan")):
            with self.assertRaises(ValueError):
                study.adjust(x,2)

    def test_added_and_cancelled_share_unknown_destination(self):
        a = {"weights":{"trip":{"a":-1,"b":1}}}
        c = {"weights":{"trip":{"c":-1,"b":1}}}
        values = {"a":(1,0),"b":(0,6),"c":(4,0)}
        self.assertEqual(study.contrast([a],[c],values),
                         dict(low6=3,high6=3,charged_low6=3,charged_high6=3))
        self.assertEqual(study.contrast([a],[],values),
                         dict(low6=-1,high6=5,charged_low6=-31,charged_high6=-25))

    def test_destination_missing_and_partial_hours(self):
        sample = [dict(route=("a","b"),detail={"monday":{"third":dict(
            slots=[(0,1,10),(1,0,2)],flips=(1,3))}})]
        obs = {("b",0):[9,9,9,13,13,13],("b",1):[0,0,0,0,0,None]}
        self.assertEqual(study.accuracy(sample,"monday","third",obs),
                         dict(complete=1,mae=1,brier=.5,start_flips=1,end_flips=3))

    def test_freeze_both_before_observations(self):
        for name,digest in (("design",study.DESIGN),("followup",study.FOLLOWUP)):
            text = (study.HERE/("borrow_wind_"+name+".md")).read_text(encoding="utf8")
            self.assertEqual(sha256(text.encode()).hexdigest(),digest)
        with patch.object(study.base,"observed") as read:
            with self.assertRaises(ValueError):
                study.evaluate([],[],[])
            with patch.object(study,"controls",return_value=[]),patch.object(study,"FROZEN",study.fingerprint([])):
                with self.assertRaises(ValueError):
                    study.evaluate([],[],[])
            read.assert_not_called()

    def test_changed_public_totals_rejected(self):
        with self.assertRaises(ValueError):
            view.counts(dict(moves=2,hits=1,open_hits=1,losses=1),3)
        with self.assertRaises(ValueError):
            view.hours(dict(starts=5,low6=-1,high6=0,charged_low6=-30,charged_high6=-30),1)
        with self.assertRaises(ValueError):
            view.hours(dict(starts=5,low6=0,high6=223,charged_low6=-30,charged_high6=193),1)

    def test_cases_and_controls(self):
        data = view.build(True)
        self.assertEqual(len(data),34)
        all_m = data["all_monday"]["methods"]
        self.assertEqual(all_m["third"]["change"],[3,2,236,273])
        self.assertGreater(all_m["third"]["mae"],all_m["raw"]["mae"])
        self.assertEqual(data["north_monday"]["methods"]["third"]["change"],[0,0,0,0])
        self.assertLess(data["site2_monday"]["methods"]["third"]["change"][-1],0)
        self.assertEqual(data["pair1_monday"]["methods"]["third"]["change"][0],0)
        self.assertEqual(data["pair1_tuesday"]["methods"]["third"]["change"][0],0)
        self.assertEqual(view.populated(),view.PAGE.read_text(encoding="utf8"))
        self.assertEqual(view.populated(),unescape(sites.research_page(view.PAGE)))
        self.assertEqual(view.chart(),view.OUTPUT.read_text(encoding="utf8"))
        self.assertTrue(ElementTree.fromstring(view.chart()).find("{*}desc").text)


if __name__=="__main__":
    unittest.main()
