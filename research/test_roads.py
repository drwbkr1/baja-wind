"""Synthetic graph tests. No external packages, private sites or provider requests."""
import hashlib
import unittest

from road_sources import check, parse_state
from road_study import Network, direction, ford_only, examine, comparisons, panel, summarize


def site(n, **overrides):
    return dict(dict(id=str(n),state="BC",coast="Gulf",kind="dispersed",review="check_local",
                     precision="area",lat=30.0,lon=-115.0+n*.01), **overrides)


def line(*nodes):
    return [(n,(site(n)["lat"],site(n)["lon"])) for n in nodes]


class Sources(unittest.TestCase):
    def test_checks_and_clock(self):
        self.assertEqual(parse_state(b"timestamp=2026-09-01T01\\:40\\:55Z\nsequenceNumber=25\n"),
                         ("2026-09-01T01:40:55Z",25))
        body = b"\0\0\0\tOSMHeaderdata"
        receipt = dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),
                       md5=hashlib.md5(body,usedforsecurity=False).hexdigest())
        check(body,receipt)
        for bad in (body[:-1], body[:-1]+b"b", b"\0"*len(body)):
            with self.assertRaises(ValueError):
                check(bad,receipt)
        for key in ("md5","sha256"):
            with self.assertRaises(ValueError):
                check(body,receipt|{key:"bad"})

    def test_exclusions_and_direction(self):
        road = dict(highway="residential")
        for attr in (dict(access="private"),dict(barrier="gate"),dict(maxheight="2"),
                     dict(highway="service",service="driveway"),dict(surface="sand"),
                     dict(motor_vehicle="no"),dict(ford="yes"),dict(smoothness="horrible"),
                     {"vehicle:conditional":"no"},dict(oneway="alternating"),dict(highway="footway")):
            self.assertIsNone(direction(road|attr))
        self.assertTrue(ford_only(dict(ford="yes")))
        self.assertFalse(ford_only(dict(ford="yes",barrier="gate")))
        self.assertEqual(direction(dict(highway="motorway")),1)
        self.assertEqual(direction(road|dict(junction="roundabout")),1)
        self.assertEqual(direction(road|dict(oneway="-1")),-1)
        self.assertEqual(direction(road|dict(oneway="no")),0)


class Study(unittest.TestCase):
    def setUp(self):
        self.net = Network()
        self.net.add(1,dict(highway="primary",surface="asphalt"),line(0,1,2))
        self.net.add(2,dict(highway="primary",oneway="yes",toll="yes"),line(2,3,4))
        self.net.add(3,dict(highway="track",surface="gravel"),line(4,5,6))
        self.net.index()

    def test_direction_types_and_nearest(self):
        paths = dict(self.net.paths(0,[4,6],True))
        self.assertEqual(paths[6]["way_ids"],[1,2,3])
        lengths = paths[6]["km_by_tag"]
        self.assertGreater(lengths["toll"],0)
        self.assertAlmostEqual(lengths["track"],lengths["other_surface"])
        self.assertAlmostEqual(lengths["surface_unlisted"]+lengths["paved"],paths[4]["network_km"])
        self.assertEqual(dict(self.net.paths(6,[0],True)),{})
        self.assertEqual(dict(self.net.paths(0,[6],False)),{})
        point = line(6)[0][1]
        self.assertEqual(self.net.nearest(point,True),(0.,6))
        self.assertEqual(self.net.nearest(point,False),(None,None))

    def test_gate_turn_and_ford(self):
        self.net.blocked.add(1)
        self.assertFalse(dict(self.net.paths(0,[4],True,diagnostic=True)))
        self.net.water.add(1)
        self.assertFalse(dict(self.net.paths(0,[4],True)))
        self.assertEqual(dict(self.net.paths(0,[4],True,diagnostic=True)),{4:None})
        self.net.via.add(1)
        self.assertFalse(dict(self.net.paths(0,[4],True,diagnostic=True)))
        self.net.via.clear()
        self.net.closed_ways.add(2)
        self.assertFalse(dict(self.net.paths(0,[4],True,diagnostic=True)))

    def test_denominators_are_directional_and_keep_unavailable_cases(self):
        camps = panel([site(0),site(6),site(10,state="BCS"),site(7,review="hold"),site(120)])
        pairs = comparisons(camps)
        self.assertEqual(len(pairs),6)
        for code in ("BC","BCS"):
            for tracks in (True,False):
                examine(self.net,code,camps,pairs,tracks)
        out = summarize(pairs)
        self.assertEqual(out["roads"]["status"],dict(different_extract=4,unmatched_pin=2))
        self.assertEqual(out["include_tracks"]["status"],dict(different_extract=4,mapped=1,unconnected=1))
        self.assertEqual(out["include_tracks"]["distinct_connected_pairs"],1)
        self.assertEqual(out["include_tracks"]["mapped_with_unknown_surface"],1)
        self.assertEqual(out["include_tracks"]["mapped_with_area_pin"],1)

    def test_shortest_path_and_length_consistency(self):
        self.net.add(4, dict(highway="tertiary"),[(0,line(0)[0][1]),(7,(30.5,-114.98)),(4,line(4)[0][1])])
        self.assertEqual(dict(self.net.paths(0,[4],False))[4]["way_ids"],[1,2])
        self.assertEqual(dict(self.net.paths(4,[0],False))[0]["way_ids"],[4])
        camps = panel([site(0),site(4)])
        pairs = comparisons(camps)
        for mode in (True,False):
            examine(self.net,"BC",camps,pairs,mode)
        self.assertEqual(summarize(pairs)["roads"]["distinct_connected_pairs"],1)
        pairs[0]["roads"]["network_km"] = 0
        with self.assertRaises(ValueError):
            summarize(pairs)
