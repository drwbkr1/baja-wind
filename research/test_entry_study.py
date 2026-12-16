"""Generated examples for paired access-reference comparisons."""
from itertools import permutations
import unittest

import entry_study as e


class ReferenceTest(unittest.TestCase):
    def test_unmeasured_is_separate_from_too_far(self):
        for missing in ("endpoint","disconnected"):
            for seen in permutations(["within","over",missing]):
                self.assertEqual(e.classify(seen),("partial",True))
            self.assertEqual(e.classify(["within",missing,missing]),("partial",False))
            self.assertEqual(e.classify([missing]*3),("none",False))
        self.assertEqual(e.classify(["within"]*3),("all_within",False))
        self.assertEqual(e.classify(["over"]*3),("all_over",False))
        self.assertEqual(e.classify(["over","within","within"]),("split",True))

    def test_keep_original_whole_kilometre_rule(self):
        self.assertEqual(e.status(dict(state="found",metres=8999.9),8),"within")
        self.assertEqual(e.status(dict(state="found",metres=9000),8),"over")
        self.assertEqual(e.status(dict(state="endpoint",metres=None),8),"endpoint")
        for state,m in [("found",-1),("found",None),("endpoint",0),("lost",None),("found",float("inf"))]:
            with self.assertRaises(ValueError):
                e.status(dict(state=state,metres=m),8)

    def test_match_on_same_offer_even_when_reference_totals_agree(self):
        # Each of the first two references looks equally good in aggregate,
        # but different windows from the two origins cross the cutoff.
        rows = [dict(start=k,end="same",limit=5) for k in ("a","b")]
        index = {}
        for start,distances in [("a",[5900,6000,6000]),("b",[6500,5000,None])]:
            for label,m in zip(e.LABELS,distances):
                index[start,label,1,"local"] = dict(metres=m,state="found" if m else "endpoint")
        pairs,refs = e.count(rows,index,1,"local")
        self.assertEqual([r["within"] for r in refs],[1,1,0])
        self.assertEqual(pairs["split"],1)
        self.assertEqual(pairs["partial"],1)
        self.assertEqual(pairs["any_split"],2)
        self.assertEqual(pairs["nearest_split"],1)
        self.assertEqual(pairs["partial_drives"],1)
        self.assertEqual(pairs["split_drives"],2)

    def test_drive_count_is_distinct_across_windows(self):
        rows = [dict(start="a",end="b",limit=k) for k in [5,6,7]]
        index = {("a",label,1,"motor"):dict(metres=m,state="found")
                 for label,m in zip(e.LABELS,[5400,6200,7200])}
        pairs,refs = e.count(rows,index,1,"motor")
        self.assertEqual(pairs["all_within"],1)
        self.assertEqual(pairs["split"],2)
        self.assertEqual(pairs["split_drives"],1)
        self.assertEqual([r["over"] for r in refs],[0,1,2])


if __name__=="__main__":
    unittest.main()
