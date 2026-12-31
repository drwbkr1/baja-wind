"""Synthetic limits and public-only checks of travel counts."""
import csv
import unittest
from xml.etree import ElementTree

from drive_maps import SUMMARY, classify, summarize
from drive_maps_chart import draw, series


class RoadAgreement(unittest.TestCase):
    def test_whole_kilometre_edge_is_neither_a_clear_pass_nor_a_clear_failure(self):
        for distances,kind,earlier,rounded in [
            ((98000,99999.999),"below",False,False),
            ((98000,100000),"edge",False,False),
            ((100000,100001),"edge",False,True),
            ((100900,120999),"edge",True,True),
            ((100900,121000),"edge",False,True),
            ((99999,101000),"surface",True,False),
            ((101000,103000),"over",True,False),
            ((105000,125000),"over",False,False),
        ]:
            with self.subTest(distances=distances):
                self.assertEqual(classify(distances,100,120),(kind,earlier,rounded))

    def test_incomplete_is_distinct_from_over_and_cannot_supply_an_earlier_only_result(self):
        for values in [(0,0),(999.9,110000),("endpoint","endpoint"),(101001,"disconnected")]:
            self.assertEqual(classify(values,100,120),("incomplete",False,False))
        self.assertEqual(classify((12000,12000),None,None),("incomplete",False,False))
        for values in [(33000,32000),(-1,0),(1,False),(1200,float("nan")),("missing",1300)]:
            with self.assertRaises(ValueError):
                classify(values,100,120)
        with self.assertRaises(ValueError):
            classify((17000,18000),100,99)

    def test_repeated_decisions_and_reversed_routes_stay_separate(self):
        base = dict(scope="free",wait=False,origin="a",target="b",index=0,agreed=True,
                    afternoon=True,primary=dict(kind="surface",earlier=True,rounded=False),
                    wider=dict(kind="below",earlier=False,rounded=False))
        result = list(summarize([base,dict(base,index=1),dict(base,origin="b",target="a",afternoon=False),
                                 dict(base,agreed=False,index=3)]))
        actual = {(r["radius"],r["category"]):(r["cases"],r["drives"],r["issues"])
                  for r in result if r["scope"]=="free" and r["first_day"]==1}
        self.assertEqual(actual["all","moves"],(4,2,3))
        self.assertEqual(actual["all","changed"],(3,2,2))
        self.assertEqual(actual[1,"earlier_only"],(3,2,2))
        self.assertEqual(actual[1,"below_at_15"],(0,0,0))
        self.assertEqual(actual[3,"below_at_15"],(2,1,2))

    def test_public_figure_checks_the_partition_and_counts_each_move_once_per_search(self):
        with SUMMARY.open(encoding="utf8",newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),76)
        self.assertEqual([item[2] for item in series(rows)],
                         [(6,0,0,10),(7,0,2,15),(9,1,1,13),(13,1,4,21)])
        with self.assertRaises(ValueError):
            series(rows+[rows[0]])
        with self.assertRaises(ValueError):
            series([dict(r,cases=999) if r["category"]=="below_at_15" else r for r in rows])
        svg = draw(rows)
        self.assertEqual(svg,SUMMARY.with_suffix(".svg").read_text(encoding="utf8"))
        marks = ElementTree.fromstring(svg).findall("{http://www.w3.org/2000/svg}rect")
        self.assertEqual(sum(m.get("height")=="31" for m in marks),103)
