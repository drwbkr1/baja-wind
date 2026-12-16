"""Public examples for the beach roster and local map coverage audit."""
import csv
from pathlib import Path
import unittest

import beach_change as audit


def camp(key, **overrides):
    return dict(dict(id=key, lat=27., lon=-112., state="BCS", coast="Gulf",
                     kind="campground", review="check_local", shore="beach",
                     fee_status="free_reported"), **overrides)


class BeachChangeTests(unittest.TestCase):
    def test_eligible_beach_filters(self):
        rows = [camp("a"), camp("b",kind="dispersed",fee_status="free_verified"),
                camp("c",fee_status="unknown"), camp("d",fee_status="paid"),
                camp("e",kind="stop"), camp("f",review="hold"), camp("g",shore="inland")]
        self.assertEqual(audit.beaches(rows,True),rows[:2])
        self.assertEqual(audit.beaches(rows,False),rows[:4])

    def test_same_cell_and_fixed_denominator(self):
        old = [camp("a",state="BC",fee_status="paid"),camp("b"),camp("c",lon=-115.)]
        new = old+[camp("d")]
        cells = dict(a=1,b=1,c=3,d=2)
        base = audit.compare(old[:1], old, cells, 25)[0]
        self.assertEqual(base,dict(pins=2,cells=1,other=False,multiple=False))
        r = next(r for r in audit.coverage(old,new,cells)
                 if r["region"]=="BC_Gulf" and r["fees"]=="free" and r["km"]==25)
        self.assertEqual((r["original_starts"],r["current_starts"]),(1,1))
        self.assertEqual((r["other_before"],r["other_after"],r["more_points"]),(0,1,1))
        self.assertEqual((r["multi_before"],r["multi_after"]),(0,1))
        self.assertEqual(next(audit.coverage(old,new,cells))["current_starts"],4)

    def test_different_point_can_be_only_match(self):
        a,b = camp("a",shore="inland"),camp("b")
        row = audit.compare([a],[b],dict(a=1,b=2),25)[0]
        self.assertTrue(row["other"])
        self.assertFalse(row["multiple"])

    def test_distance_to_segment(self):
        line = lambda kind,a,b: (kind,"",[a,b])
        far = [line("shore",(0,0),(1,1)),line("paved",(0,0),(0,0)),
               line("unknown",(0,251),(0,350)),line("unpaved",(-400,0),(-251,0))]
        self.assertEqual(audit.road_group(far),"none")
        near = far+[line("track",(-400,250),(400,250))]
        self.assertEqual(audit.road_group(near),"track")
        self.assertEqual(audit.road_group(near+[line("unknown",(0,300),(0,250))]),"road")
        self.assertEqual(audit.road_group([line("paved",(300,300),(-300,-300))]),"road")

    def test_published_accounting(self):
        def read(name):
            with (Path(__file__).parent/"summary"/(name+".csv")).open(encoding="utf8") as src:
                return list(csv.DictReader(src))
        changes = read("beach_change")
        self.assertEqual(len({(r["region"],r["fees"],r["km"]) for r in changes}),48)
        for r in changes:
            for key in ("other","multi"):
                self.assertLessEqual(0,int(r[key+"_after"])-int(r[key+"_before"]))
                self.assertLessEqual(int(r[key+"_after"])-int(r[key+"_before"]),int(r["more_points"]))
                self.assertLessEqual(int(r[key+"_after"]),int(r["original_starts"]))
                self.assertLessEqual(int(r[key+"_after"]),int(r["current_"+key]))
                self.assertLessEqual(int(r["current_"+key]),int(r["current_starts"]))
        groups = read("pin_roads")
        self.assertEqual(len(groups),4)
        for r in groups:
            self.assertEqual(int(r["pins"]),sum(int(r[k]) for k in ("road","track_only","no_line")))
