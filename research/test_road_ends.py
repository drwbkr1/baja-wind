"""Synthetic geometry, optional layers and published diagnostics only."""
import csv
import tempfile
import unittest
from pathlib import Path

import road_ends as e
import road_end_study as study
import entrance_pairs as pairs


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


class PairedChecks(unittest.TestCase):
    def test_switching_ends_does_not_change_the_route(self):
        def case(a,b):
            return dict(index=1,origin=a,target=b,side="both",trials=[True,True])
        pins = dict(a=pin("wide"),b=pin("wide"))
        rows = [pairs.classify(case(*ab),pins) for ab in ("ab","ba")]
        selected = pairs.coverage(rows,{"a"})
        self.assertEqual((selected["any_end"],selected["full"],selected["noon_both"]),(2,0,0))
        both = pairs.coverage(rows,{"b","a"})
        self.assertEqual(both,dict(size=2,cases=2,any_end=2,full=2,one=0,two=2,
                                   issues=1,drives=2,routes=1,noon_both=2))
        for side in ("start","destination","other"):
            with self.assertRaises(ValueError):
                pairs.classify(case("a","b")|dict(side=side),pins)

    def test_tied_full_coverage_and_omission(self):
        pins = {k:pin("wide") for k in "abc"}
        pins["x"] = pin("near")
        def case(i,k):
            return pairs.classify(dict(index=i,origin="x",target=k,side="destination",
                                       trials=[False,None]),pins)
        rows = [case(i,k) for i,k in enumerate("abc")]
        groups = {2:rows,5:[],7:[]}
        with self.assertRaisesRegex(ValueError,"Tied pairs"):
            pairs.compare(groups)
        rows.extend([case(3,"a"),case(4,"b")])
        counts, = pairs.compare(groups)["entrance_checks"]
        self.assertEqual((counts["issue_alone"],counts["issue_tied"],counts["issue_behind"]),(1,4,0))
        self.assertEqual((counts["route_alone"],counts["route_tied"],counts["route_behind"]),(1,0,2))
        self.assertEqual(counts["routes_leaders"],3)

    def test_public_aggregates_reconcile_with_individual_endpoints(self):
        def numbers(name):
            return [{k:int(v) for k,v in r.items()} for r in summary(name)]
        original = numbers("road_ends")
        selected = numbers("entrance_stays")
        counts, = numbers("entrance_checks")
        choices = numbers("entrance_choices")
        single = [r for r in choices if r["size"]==1]
        double = [r for r in choices if r["size"]==2]
        n = original[0]["pins"]
        self.assertEqual((len(single),len(double)),(n,n*(n-1)//2))
        self.assertEqual(sum(r["any_end"] for r in single),original[0]["uses"])
        self.assertEqual(max(r["any_end"] for r in single),original[0]["max_cases"])
        self.assertEqual(sum(r["two"] for r in double),original[0]["both"])
        self.assertEqual(sum(r["one"] for r in double),(n-1)*sum(r["full"] for r in single))
        for r in choices:
            self.assertEqual(r["one"]+r["two"],r["full"])
            self.assertLessEqual(r["noon_both"],r["full"])
            self.assertLessEqual(r["routes"],r["drives"])
            self.assertLessEqual(r["full"],r["any_end"])
        for before,after in zip(original,selected,strict=True):
            self.assertEqual((before["days"],before["cases"]),(after["days"],after["cases"]))
            self.assertLessEqual(after["noon_both"],before["noon_both"])
        self.assertEqual(selected[0],{"days":2,**max(double,key=lambda d:d["full"])})
        for field in ("issue","route"):
            self.assertEqual(sum(counts[field+"_"+suffix] for suffix in ("alone","tied","behind")),
                             counts["all_"+field+"s"])
        for metric in ("full","drives","routes","noon_both"):
            high=max(r[metric] for r in double)
            self.assertEqual(counts[metric+"_leaders"],sum(r[metric]==high for r in double))
            self.assertEqual(counts[metric+"_selected"],int(selected[0][metric]==high))


if __name__=="__main__":
    unittest.main()
