"""Synthetic road labels only. Compare the search with exhaustive simple paths."""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import surface_layer as sl
import surface_study as study


def flip(graph):
    reverse = defaultdict(list)
    for a, edges in graph.items():
        for b,d,u,z in edges:
            reverse[b].append((a,d,u,z))
    return reverse


def oracle(graph, starts, targets):
    options = []
    def explore(x, seen, distance, dirt, unspecified):
        if x in targets:
            options.append((distance,dirt,unspecified))
            return
        for y,d,u,z in graph.get(x,()):
            if y not in seen:
                explore(y, seen | {y}, distance+d, dirt+u, unspecified+z)
    for x in starts:
        explore(x, {x}, 0,0,0)
    rows = []
    for point in sorted(options):
        if not rows or point[1]<rows[-1][1]:
            rows.append(point)
    return rows


class Surfaces(unittest.TestCase):
    def test_directed_frontiers_and_equal_costs(self):
        graph = {0:[(1,50,40,0), (1,51,30,10), (1,51,30,0), (1,60,0,58)],
                 1:[(0,5,0,2),(2,5,1,1)], 3:[(2,50,45,1),(2,95,10,2)]}
        expected = [(50,45,1),(55,41,1),(56,31,1),(65,1,59)]
        self.assertEqual(sl.sweep(graph,{0,3},{"end":{2}})["end"], expected)
        self.assertEqual(sl.sweep(flip(graph),{2},{"start":{0,3}},True)["start"],expected)
        self.assertEqual(sl.sweep(graph,{2},{"none":{0,3},"empty":set()}),{"none":[],"empty":[]})
        self.assertEqual(sl.sweep(graph,{0},{"shared":{0,1}})["shared"],[(0,0,0)])

    def test_many_small_graphs_against_every_simple_path(self):
        rng = random.Random(752)
        for _ in range(150):
            graph = defaultdict(list)
            for x in range(7):
                for y in range(7):
                    if x!=y and rng.random()<.31:
                        d = rng.randint(1,7)
                        u = rng.randint(0,d)
                        graph[x].append((y,d,u,rng.randint(0,d-u)))
            start = {0,1}
            targets = {"near":{2,3},"far":{4,5},"last":{6}}
            expected = {k:oracle(graph,start,v) for k,v in targets.items()}
            self.assertEqual(sl.sweep(graph,start,targets),expected)
            self.assertEqual(sl.sweep(graph,start,targets,True),expected)
            for k,nodes in targets.items():
                self.assertEqual(sl.sweep(flip(graph),nodes,{"start":start},True)["start"],expected[k])

    def test_vertex_split_uses_stored_length_once(self):
        g = sl.Network({})
        g.unknown = True
        g.add_links([(1,2,1.0016),(2,3,1.0016),(3,4,1.0018)],True,None)
        self.assertEqual(sl.sweep(g.graph,{4},{"end":{1}})["end"],[(3005,0,3005)])
        g.unknown = False
        g.add_links([(4,5,1.2)],False,frozenset())
        self.assertEqual(sl.sweep(g.graph,{1},{"end":{5}})["end"],[(4205,1200,3005)])

    def test_unknown_distance_and_rounding_counted_separately(self):
        primary = [93100000, 8000000, 11000000]
        alternative = [100100000, 4000000, 15800000]
        case = dict(scope="beach",index=1,origin="a",target="b",limit=100)
        trial = dict(case,surface=dict(shortest=primary,least=alternative,rounded=True,shortRounded=False))
        row = study.compare(trial,[primary,alternative])
        self.assertTrue(row["reduced"] and row["more_unknown"] and row["rounding_change"])
        self.assertFalse(row["combined_lower"] or row["rounding_loss"])
        missing = study.compare(dict(case,index=2,values=["endpoint"],surface=None),"endpoint")
        result = study.summarize([row,missing],"beach")
        self.assertEqual([result[k] for k in ("moves","drives","issues","fits","endpoint")],[2,1,2,1,1])
        with self.assertRaises(ValueError):
            study.compare(trial,[primary])

    def test_map_baseline_and_missing_states(self):
        refs = {"a|b":[1200.0], "b|a":["endpoint"], "a|c":["disconnected"]}
        valid = {"a|b":[[1200000,500000,0],[1500000,10000,1200000]],
                 "b|a":"endpoint","a|c":"disconnected"}
        sl.validate(valid,refs)
        for bad in [[], "endpoint", [[1200000,-1,5]], [[1200000,False,0]],
                    [[1200000,500000,800000]], [[1202000,10,0]],
                    [[1200000,5,10],[1300000,5,1]], [[1200000,5,1],[1200000,1,0]]]:
            with self.assertRaises(ValueError):
                sl.validate({**valid,"a|b":bad},refs)
        with self.assertRaises(ValueError):
            sl.validate({**valid,"b|a":"disconnected"},refs)

    def test_bad_or_stale_layer_leaves_atlas_intact(self):
        points = [dict(id="a",review="check_local",kind="campground",state="BC",coast="Gulf",
                       lat=28.,lon=-114.)]
        data = dict(version=sl.VERSION,source=sl.source.GPKG_SHA,credit=sl.source.CREDIT,
                    roster=sl.layer.fingerprint(points),links={"a|b":[[1210000,230000,0]]})
        obj = dict(data=data,sha256=sl.sha256(sl.encode(data)).hexdigest())
        with TemporaryDirectory() as root, patch.object(sl,"baseline",return_value={"a|b":[1210.]}):
            path = Path(root)/sl.FILE
            existing = {"other":True}
            sl.attach(existing,path.parent,points)
            self.assertEqual(existing,{"other":True})
            path.write_bytes(sl.encode(obj))
            loaded = {}
            sl.attach(loaded,path.parent,points)
            self.assertEqual(loaded["surfaces"],data["links"])
            moved = deepcopy(points)
            moved[0]["lon"] += .01
            sl.attach(existing,path.parent,moved)
            data["links"]["a|b"][0][1] += 1
            path.write_bytes(sl.encode(obj))
            sl.attach(existing,path.parent,points)
            self.assertEqual(existing,{"other":True})


if __name__ == "__main__":
    unittest.main()
