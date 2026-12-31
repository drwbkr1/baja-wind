"""Public road tests. No camp coordinates or road source needed."""
from collections import defaultdict
import csv
from itertools import product
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import road_gaps as study
import road_gaps_layer as layer


def exhaustive(graph,starts,ends,mode):
    """All simple directed paths on a tiny graph, including shared terminals."""
    if not starts or not ends:
        return "endpoint"
    costs = []
    def walk(v,path,m):
        if v in ends:
            costs.append(m+ends[v])
        for u,d,rule in graph.get(v,[]):
            if u not in path and (mode=="motor" or rule is None or rule.intersection({"a","b"})):
                walk(u,path|{u},m+d)
    for s,d in starts.items():
        walk(s,{s},d)
    return min(costs,default="disconnected")


class RoadGaps(unittest.TestCase):
    def test_pay_for_both_ends_and_reselect(self):
        # Free ends would select 0 to 1. The first goal reached isn't the cheapest finish.
        graph = {0:[(1,3,None)],2:[(3,30,None),(4,35,None)],3:[(4,1,None)]}
        self.assertEqual(layer.shortest(graph,{0:9,2:0},{1:80,3:70,4:1},"a","b","motor"),32)
        self.assertEqual(layer.shortest(graph,{0:9},{0:8,1:1},"a","b","motor"),13)
        self.assertEqual(layer.shortest(graph,{1:0},{0:0},"a","b","motor"),"disconnected")

    def test_independent_search_and_missing_roads(self):
        rng = Random(932)
        for _ in range(100):
            g,rev = defaultdict(list),defaultdict(list)
            for a,b in product(range(7),repeat=2):
                if a==b or rng.random()>.27:
                    continue
                m = rng.randint(1,100)
                rule = rng.choice([None,{"a"},{"b"},{"other"}])
                g[a].append((b,m,rule))
                rev[b].append((a,m,rule))
            src,dst = [{i:rng.randint(0,60) for i in range(7) if rng.random()<.32} for _ in range(2)]
            ends = {k:[(u,m,None) for u,m in values.items()] for k,values in (("a",src),("b",dst))}
            for mode in ("local","motor"):
                truth = exhaustive(g,src,dst,mode)
                self.assertEqual(layer.shortest(g,src,dst,"a","b",mode),truth)
                self.assertEqual(layer.reverse_search(rev,ends,"a","b",1,mode),truth)

    def test_access_is_specific_to_the_road_and_pair(self):
        ends = {"a":[(1,5,{"other"}),(1,35,None),(2,1000,{"b"}),(3,1000.1,None)]}
        self.assertEqual(layer.terminal(ends,"a",1,"local","a","b"),{1:35,2:1000})
        self.assertEqual(layer.terminal(ends,"a",3,"motor","a","b"),{1:5,2:1000,3:1000.1})

    def test_unrounded_and_missing(self):
        for road,total,label in ((99000,100000,"within"),(99000,100000.01,"gap"),
                                 (100000.001,101000,"rounded"),(101000,101000,"over"),
                                 (0,1200,"unmeasured"),(999.9,1000.1,"unmeasured"),
                                 ("endpoint","endpoint","endpoint"),("disconnected","disconnected","disconnected")):
            self.assertEqual(study.state(road,total,100),label)
        self.assertEqual(study.verdict(["over","gap","rounded","disconnected"]),"missing")
        self.assertEqual(study.verdict(["over","gap","rounded","within"]),"mixed")
        self.assertTrue(study.changes(["over","over","gap","gap"],"roads"))
        self.assertFalse(study.changes(["over","over","gap","gap"],"adjusted"))
        self.assertFalse(study.changes(["endpoint","endpoint","within","within"],"adjusted"))

    def test_coverage_and_order(self):
        base = {"x":[9000,9500,7000,8000]}
        good = {"x":[10100,10200,9400,10000]}
        layer.agreement(good,good,base)
        for bad in ([],[10000]*3,[11001,11001,8000,8000],[9000,9500,9400,9600],
                    [9000,8000,7000,8000],[9000,9500,"endpoint",8000],[9000,9500,7000,float("nan")]):
            with self.assertRaises(ValueError):
                layer.validate({"x":bad},base)
        with self.assertRaises(ValueError):
            layer.agreement(good,{"x":[10100,10200,9400,10000.0001]},base)

    def test_stale_roster_and_incomplete_layers_are_optional(self):
        base = {"a|b":[1200,1300,1100,1100]}
        good = {"a|b":[2200,2300,1200,1200]}
        data = dict(version=layer.VERSION,source=layer.source.GPKG_SHA,credit=layer.source.CREDIT,
                    roster=layer.roads.fingerprint([]),baseline=layer.digest(layer.encode(base)),links=good)
        with TemporaryDirectory() as tmp, patch.object(layer,"baseline",return_value=base):
            root = Path(tmp)
            for d in (data,dict(data,roster="old"),dict(data,baseline="stale"),dict(data,links={})):
                payload = dict(data=d,sha256=layer.digest(layer.encode(d)))
                (root/layer.FILE).write_text(json.dumps(payload),encoding="utf8")
                layers = {"otherRoads":{}}
                layer.attach(layers,root,[])
                self.assertEqual("roadGaps" in layers,d==data)
                self.assertEqual(layers["otherRoads"],{})

    def test_public_groups(self):
        def read(name):
            with (study.HERE/"summary"/("road_gaps_"+name+".csv")).open(encoding="utf8",newline="") as f:
                return list(csv.DictReader(f))
        trips,tests = read("trips"),read("tests")
        self.assertEqual((len(trips),len(tests)),(105,28))
        for r in tests:
            self.assertEqual(sum(int(r[k]) for k in study.STATES),int(r["cases"]))
        for sample,key in {(r["sample"],r["example"]) for r in trips}:
            rows = {r["category"]:int(r["cases"]) for r in trips if (r["sample"],r["example"])==(sample,key)}
            self.assertEqual(sum(rows[k] for k in ("over","missing","mixed","within")),rows["all"])
            self.assertEqual(sum(int(r["cases"]) for r in tests if (r["sample"],r["example"])==(sample,key)),
                             4*rows["all"])
            self.assertLessEqual(rows["area_within"],rows["within"])
            self.assertLessEqual(rows["report_within"],rows["within"])


if __name__=="__main__":
    unittest.main()
