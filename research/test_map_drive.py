"""Synthetic comparisons in the public source tree."""
import unittest

import map_drive as audit


def pair(first,second):
    return [(0,0,first),(0,0,second)]


class MapDriveTests(unittest.TestCase):
    def test_any_gain_can_outlast_the_move(self):
        r = audit.comparison(pair([9],[]),pair([9,11,13,14],[12]),"alternative")
        self.assertEqual((r["last"],r["cutoff"]),(14,13))
        self.assertEqual(r["gains"],[4,3,3,2,2,1,0,0,0])
        self.assertEqual(r["passes"],[True]*5+[False]*4)

    def test_enough_hours_can_still_fail_the_wind_tests(self):
        r = audit.comparison(pair([],[]),pair([9,10],[10,11]),"daytime")
        self.assertEqual((r["last"],r["cutoff"]),(17,None))
        self.assertFalse(any(r["passes"]))

    def test_count_cards_and_searches_separately(self):
        drive = dict(id="a",rank=2,code="target",**audit.comparison(pair([],[]),pair([9,10],[12]),"target"))
        example = dict(origin="home",days=2,index=1,start="date",metric="daytime",count=3)
        rows = [dict(**example,kind="move",higher=[dict(id="b",rank=1,code="scope"),drive]),
                dict(**example,kind="watch",higher=[])]
        r = audit.summarize(rows,2,"daytime")
        self.assertEqual([r[k] for k in ("searches","cards","higher","first_higher","comparable")],[2,6,2,1,1])
        self.assertEqual([r[k] for k in ("noon_gain","noon_minimum","noon_pass","earlier_cutoff")],[1,0,0,1])
        self.assertEqual(audit.summarize(rows,2,"general")["searches"],0)
