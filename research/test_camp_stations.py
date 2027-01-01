"""Synthetic availability checks that require no station or campsite data."""
from datetime import timedelta
import unittest

from camp_stations import card_counts, opportunity, persistence, summarize
from station_screen import location_groups

H = timedelta(hours=1)
S = timedelta(seconds=1)


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.ranks = [(1,"a"),(2,"b"),(50,"c"),(50.00001,"d")]
        self.flags = {k:["pass"] for _,k in self.ranks}
        self.groups = dict(a="a",b="a",c="c",d="d")

    def case(self, limit=6*H, **ages):
        return opportunity(self.ranks,ages,self.flags,self.groups,50,limit)

    def test_unrounded_clocks_and_distances(self):
        self.assertFalse(self.case(d=H)["mapped"])
        self.assertTrue(self.case(c=6*H)["nearest_ok"])
        self.assertFalse(self.case(c=6*H+S)["nearest_age"])
        self.assertTrue(self.case(24*H,a=24*H-S)["nearest_age"])
        self.assertFalse(self.case(24*H,a=24*H)["any_ok"])
        with self.assertRaises(ValueError):
            self.case(a=-S)

    def test_expired_nearest_is_still_the_reference(self):
        r = self.case(a=25*H,b=6*H,c=H)
        self.assertTrue(r["mapped"] and r["added"] and r["same_group"])
        self.assertFalse(r["nearest_age"] or r["other_group"] or r["aligned"])
        self.assertTrue(self.case(a=25*H,c=H)["other_group"])

    def test_flags_and_geography(self):
        self.flags["a"] = ["inland","elevation"]
        self.flags["b"] = []
        r = self.case(a=H,b=H,c=H)
        self.assertTrue(r["nearest_age"] and r["added"] and r["other_group"])
        self.assertFalse(r["nearest_ok"] or r["two_ids"])

    def test_grouping_uses_inactive_bridges(self):
        xy = dict(a=(28,-112),b=(28.08,-112),c=(29,-112))
        groups = location_groups(xy,dict(a=1,b=2,c=2))
        self.assertEqual(len(set(groups.values())),1)
        self.groups = groups
        r = self.case(a=H,c=H)
        self.assertTrue(r["two_ids"])
        self.assertFalse(r["two_groups"] or r["aligned"])

    def test_all_pairs_and_exact_cutoff(self):
        self.assertTrue(self.case(a=H,b=2*H,c=2*H+300*S)["aligned"])
        r = self.case(a=H,b=2*H,c=2*H+301*S)
        self.assertTrue(r["two_groups"])
        self.assertFalse(r["aligned"] or r["added"])

    def test_card_union_counts_a_pin_only_once_per_check(self):
        layers = [dict(a=25*H,b=H), dict(a=H,b=H), dict(a=25*H,b=7*H), dict(a=7*H,b=H)]
        self.assertEqual(card_counts([self.ranks],layers,self.flags,self.groups),
                         dict(both=1,six_only=1,day_only=1,shown=3,ever=1,half=1,every=0))

    def test_repeat_pins_and_offline_age(self):
        self.assertEqual(persistence([0,1,2,4],4),dict(ever=3,half=2,every=1))
        self.flags["a"] = ["inland","elevation"]
        result = summarize([self.ranks],[dict(a=6*H,b=5*H),dict(b=H)],
                           self.flags,self.groups,"test")
        first,_,last = result["nearest"]
        self.assertEqual((first["inland"],first["elevation"],last["archived"]),(1,1,1))
        self.assertEqual((result["coverage"][0]["any_ok"],result["coverage"][0]["added"]),(2,1))
        self.assertEqual(result["coverage"][-1]["any_ok"],0)
        self.assertEqual(result["pins"][1]["every"],1)
