"""Check update logic on synthetic data only."""
import unittest
from datetime import datetime, timedelta

from outing_update import compare, summarize, timing, warning


class OutingUpdate(unittest.TestCase):
    def test_threshold_gap_and_local_clock(self):
        a = [80]*24
        b = a.copy()
        b[12] = 79.999
        self.assertEqual(compare(a,b,11,3),dict(saved=[11,12,13,14],latest=[13,14],
                         shared=[13,14],state="later",**{"from":11}))
        self.assertEqual(compare(a,b,13,4)["state"],"kept")
        self.assertEqual(compare(a,b,14,4)["state"],"none")
        for bad in (a[:-1],a+[1],[float('nan')]*24,[-1]*24,[101]*24):
            with self.assertRaises(ValueError):
                compare(a,bad,9,2)
        for first,n in ((10.5,3),(9,1),(12,5),(8,4),(18,2)):
            with self.assertRaises(ValueError):
                compare(a,b,first,n)

    def test_hidden_changes_and_incomplete_receipts(self):
        a = [0]*9+[90]*3+[0]*12
        b = a[::-1]
        c = [0]*24
        pairs = [(a,b),(a,c),(c,b),(a,a),(c,c)]
        view = [compare(x,y,9,3) for x,y in pairs]
        self.assertEqual([d["state"] for d in view],["shift","lost","added","kept","none"])
        row = dict(state="morning",views=[None,view],index=0,start=1,target=2,origin=3,cells=(3,2))
        r = summarize([row,dict(state="late"),dict(state="warning")],"all",3)
        self.assertEqual((r["moves"],r["usable"],r["all_shared"],r["hidden"]),(3,1,0,1))
        self.assertEqual((r["original"],r["latest"],r["common"]),(3,3,1))

    def test_warning_window(self):
        old = [[80]*24 for _ in range(5)]
        new = [d.copy() for d in old]
        new[0][9:12] = [20]*3
        new[4][17:] = [20]*7
        self.assertFalse(warning(old,new))
        new[0][12:17] = [60]*5
        self.assertFalse(warning(old,new))
        new[0][12] = 59
        self.assertTrue(warning(old,new))
        new[0] = old[0].copy()
        new[0][23] = 39
        self.assertFalse(warning(old,new))
        new[1][0] = 39
        self.assertTrue(warning(old,new))

    def test_first_local_clock_cutoff_is_inclusive(self):
        midnight = datetime(2026,12,21,7)
        cutoff = midnight+timedelta(hours=9)
        self.assertEqual(timing(midnight-timedelta(seconds=1),midnight),"full")
        self.assertEqual(timing(midnight,midnight),"morning")
        self.assertEqual(timing(cutoff,midnight),"morning")
        self.assertEqual(timing(cutoff+timedelta(seconds=1),midnight),"late")
