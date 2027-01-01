"""Synthetic geometry, optional layers and published diagnostics only."""
import csv
import tempfile
import unittest
from pathlib import Path

import road_ends as e
import road_end_study as study


def pin(band):
    return dict(vertex=band,line=band)


def summary(name):
    with (study.HERE/"summary"/(name+".csv")).open(encoding="utf8",newline="") as stream:
        return list(csv.DictReader(stream))


class Geometry(unittest.TestCase):
    def test_crossing_between_vertices_and_beyond_end(self):
        p = (0,0)
        a,b = (0,-.02),(0,.02)
        vec = e.audit.vector
        self.assertLess(e.segment(p,a,b),.01)
        self.assertLess(e.arc(vec(*p),vec(*a),vec(*b)),.01)
        self.assertEqual(e.band(e.distance(a,p)*1000),"wide")
        for start,finish in [(a,a),(b,(0,.03)),((0,.03),b)]:
            self.assertAlmostEqual(e.segment(p,start,finish),e.arc(vec(*p),vec(*start),vec(*finish)),places=5)
        off = (.01,0)
        self.assertAlmostEqual(e.segment(off,a,b),e.arc(vec(*off),vec(*a),vec(*b)),places=5)

    def test_band_edges_disagreement_and_unbounded_distance(self):
        self.assertEqual([e.band(v) for v in (0,1000,1000.1,3000,3000.1)],["near","near","wide","wide","outside"])
        first = dict(a=(1150,900),b=(e.inf,e.inf))
        other = dict(a=(1150.0001,900.4),b=(4200,4100))
        self.assertEqual(e.agree(first,other)["a"],dict(vertex="wide",line="near"))
        for pair in ((990,900),(1150,1001),(1150,909),(1150.1,900)):
            with self.assertRaises(ValueError):
                e.agree(first,dict(other,a=pair))

    def test_projection_radius_and_connection_are_distinct(self):
        near,wide,out = map(pin,e.BANDS)
        self.assertEqual(study.identify(near,wide,[True,False]),("destination","mixed"))
        self.assertEqual(study.identify(wide,near,[True,True]),("start","within"))
        self.assertEqual(study.identify(wide,wide,[False,False]),("both","over"))
        self.assertEqual(study.identify(out,wide,[None,None]),("both","unmatched"))
        self.assertEqual(study.identify(near,near,[True,None]),("other","incomplete"))
        with self.assertRaises(ValueError):
            study.identify(near,out,[True,True])


class Layer(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id=k,state="test",coast="Pacific",lat=0,lon=x,kind="dispersed",
                          review="check_local") for k,x in [("a",0),("b",.05)]]
        self.data = dict(version=e.VERSION,source=e.source.GPKG_SHA,credit=e.source.CREDIT,
                         roster=e.roads.fingerprint(self.rows),pins=dict(a=pin("near"),b=pin("wide")))
        self.layers = dict(crossings={},otherRoads={k:["endpoint","endpoint",6,7] for k in ("a|b","b|a")})

    def test_require_both_directions_and_matching_eligibility(self):
        self.assertEqual(e.validate(self.data,self.rows,self.layers),self.data["pins"])
        for edit in [dict(near="unknown"),dict(vertex="outside"),dict(vertex="near",line="near")]:
            with self.assertRaises(ValueError):
                e.validate(dict(self.data,pins=dict(a=pin("near"),b=dict(pin("wide"),**edit))),
                           self.rows,self.layers)
        self.layers["otherRoads"]["b|a"][0] = 8
        with self.assertRaises(ValueError):
            e.validate(self.data,self.rows,self.layers)

    def test_stale_or_damaged_file_cannot_block_other_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder/e.FILE
            e.attach(self.layers,folder,self.rows)
            self.assertNotIn("roadEnds",self.layers)
            path.write_bytes(e.encode(dict(data=self.data,sha256=e.digest(e.encode(self.data)))))
            self.assertEqual(e.read(folder,self.rows,self.layers),self.data["pins"])
            altered = [dict(self.rows[0],lon=.01),self.rows[1]]
            with self.assertRaises(ValueError):
                e.read(folder,altered,self.layers)
            path.write_bytes(b"broken")
            e.attach(self.layers,folder,self.rows)
            self.assertEqual(set(self.layers),{"crossings","otherRoads"})


class Counts(unittest.TestCase):
    def test_two_unmatched_ends_are_one_comparison(self):
        case = dict(index=1,origin="a",target="b",side="both",outcome="within",noon=False,
                    trials=[False,False])
        counts = study.tally([dict(kind="move")],[case],dict(a=pin("wide"),b=pin("wide")),{"a"})
        self.assertEqual([counts[k] for k in ("cases","uses","area_uses","noon_both","max_cases","tied_max")],
                         [1,2,1,0,1,2])

    def test_published_counts_match_prior_and_issue_totals(self):
        prior = {r["days"]:r for r in summary("card_roads") if r["view"]=="near"}
        totals = summary("road_ends")
        self.assertEqual([r["days"] for r in totals],["2","5","7"])
        for r in totals:
            base = prior[r["days"]]
            for a,b in [("starts","starts"),("moves","move"),("cases","lead_missing")]:
                self.assertEqual(r[a],base[b])
            for columns in (study.SIDES,study.RESULTS):
                self.assertEqual(int(r["cases"]),sum(int(r[k]) for k in columns))
            self.assertEqual(int(r["uses"]),int(r["start"])+int(r["destination"])+2*int(r["both"]))
            self.assertLessEqual(int(r["noon_both"]),int(r["within"]))
        by_issue = summary("road_ends_issues")
        self.assertEqual(len({r["init"] for r in by_issue}),29)
        received = [r for r in by_issue if r["available"]=="1"]
        self.assertEqual(len(received),20)
        self.assertTrue(all(r["cases"]=="" for r in by_issue if r["available"]=="0"))
        for column in ("starts","moves","cases","issues","uses","noon_both","noon_one",*study.SIDES,*study.RESULTS):
            self.assertEqual(int(totals[0][column]),sum(int(r[column]) for r in received))
        self.assertEqual(sum(int(r["pins"]) for r in summary("road_ends_pins")),32)


if __name__=="__main__":
    unittest.main()
