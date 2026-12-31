"""Synthetic setup and map inputs only."""
from unittest import TestCase

from outing_road import category, classify, hours, totals


class RoadOutings(TestCase):
    def test_setup_counts_only_first_day_and_removes_ties(self):
        here = [(0,0,[9,11])]*5
        there = [(0,0,[9,13,16])] + here[1:]
        self.assertEqual(hours(here,there),([1,0,0,0,0,-1,-1,-1,-2],9))
        self.assertEqual(hours(here,here)[1],None)
        there[4] = (0,0,[9,10,11,12,13])
        self.assertEqual(hours(here,there)[1],17)

    def test_group_boundaries(self):
        self.assertEqual([category(t) for t in (None,9,11,12,14,15,16,17)],
                         ["none","gone_noon","gone_noon","gone_15","gone_15","gone_17","gone_17","still_17"])
        for m,g,n in [([0,0],"incomplete",0),([900,"disconnected"],"incomplete",0),
                      (["endpoint","endpoint"],"incomplete",0),
                      ([100000,100500],"both",1),([100001,101000],"broad_only",1),
                      ([101000,101100],"neither",0),([100999,"disconnected"],"incomplete",1)]:
            self.assertEqual(classify(m),(g,n))

    def test_shared_points_excluded_and_directions_separate(self):
        row = dict(i=1,a="a",b="b",diff=[1]*4+[0]*5,last=12,
                   metres=["endpoint","endpoint",99000,105000])
        out = totals([row,dict(row,i=2),dict(row,a="b",b="a"),dict(row,i=3,last=None,diff=None)])
        for r in out:
            if r["group"]=="all" or r["group"]==("incomplete" if r["radius"]==1 else "broad_only"):
                self.assertEqual((r["comparisons"],r["pairs"],r["gone_15"],r["expiring_issues"]),(3,2,3,2))
            else:
                self.assertEqual(r["comparisons"],0)
