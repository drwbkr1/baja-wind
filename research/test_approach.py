"""Local road display and pin sensitivity. Public fixtures, no private data."""
from contextlib import redirect_stderr
from copy import deepcopy
import csv
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import approach as a
import approach_study as study

try:
    import shapely as sh
except ImportError:
    sh = None


class GeometryTests(unittest.TestCase):
    def test_project_across_a_long_segment(self):
        s = dict(lat=26.04, lon=-113.23)
        p = (26.05, -113.24)
        coord = a.unproject(s, *a.project(s, p))
        self.assertAlmostEqual(coord["lat"], p[0])
        self.assertAlmostEqual(coord["lon"], p[1])
        d, idx, x, y = a.nearest([(-4000, 8), (-4000, 8), (5000, 8), (5000, 3)])
        self.assertEqual((idx, d, x, y), (1, 8, 0, 8))
        self.assertEqual(a.nearest([(5, 0), (10, 0)]), (5, 0, 5, 0))
        self.assertIsNone(a.nearest([(2, 3), (2, 3)]))
        self.assertEqual(a.pixels([(0, 0), (0, .1), (1.7, 3.2)]), [[0, 0], [2, -3]])

    def test_display_avoids_known_restrictions_and_classifies_surface_separately(self):
        self.assertEqual(a.classify(dict(natural="coastline")), (False, "shore"))
        self.assertEqual(a.classify(dict(highway="residential", access="private")), (False, None))
        self.assertEqual(a.classify(dict(highway="primary", vehicle="no")), (True, None))
        self.assertEqual(a.classify(dict(highway="motorway")), (True, "through"))
        self.assertEqual(a.classify(dict(highway="residential")), (False, "local"))
        self.assertEqual(a.classify(dict(highway="track", surface="sand")), (False, None))
        self.assertEqual(a.surface(dict(highway="tertiary", surface="dirt"), "main"), "unpaved")
        self.assertEqual(a.surface(dict(surface="asphalt"), "local"), "paved")
        self.assertEqual(a.surface(dict(surface="gravel"), "track"), "track")
        self.assertEqual(a.surface({}, "main"), "unknown")

    @unittest.skipUnless(sh, "Shapely only used to build optional water polygons")
    def test_shore_orientation_and_broken_lines(self):
        box = sh.box(-10, -10, 10, 10)
        up = sh.LineString([(0, -10), (0, 10)])
        self.assertEqual(sh.Polygon(a.water_polygons([up], box)[0]).bounds, (0, -10, 10, 10))
        self.assertEqual(sh.Polygon(a.water_polygons([up.reverse()], box)[0]).bounds, (-10, -10, 0, 10))
        self.assertEqual(a.water_polygons([up, up.reverse()], box), [])
        self.assertEqual(a.water_polygons([sh.LineString([(0, 0), (0, 10)])], box), [])

    @unittest.skipUnless(sh, "Shapely only used to build optional water polygons")
    def test_island_hole(self):
        box = sh.box(-10, -10, 10, 10)
        island = sh.LineString([(-2, -2), (2, -2), (2, 2), (-2, 2), (-2, -2)])
        wet = a.water_polygons([island], box)
        self.assertEqual(sorted(sh.Polygon(p).area for p in wet), [16, 400])


class PrivateLayerTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id="example", state="BC", lat=30, lon=-115)]
        self.roads = dict(sources={"BC": "a"*64, "BCS": "b"*64},
                          dates={"BC": "2025-10-01", "BCS": "2025-10-02"})
        tile = dict(lines=[["paved", "Example", [[-2, 10], [3, -5]]]], water=[])
        self.data = dict(schema=a.SCHEMA, roster=a.identity(self.rows), maps={"example": tile}, **self.roads)

    def test_incompatible_inputs_fall_back(self):
        with TemporaryDirectory() as td, redirect_stderr(io.StringIO()):
            f = Path(td)/a.FILE
            layers = dict(roads=deepcopy(self.roads))
            f.write_bytes(a.encode(dict(data=self.data, sha256=sha256(a.encode(self.data)).hexdigest())))
            a.attach(layers, f.parent, self.rows)
            self.assertEqual(layers.pop("approaches"), self.data["maps"])
            a.attach(layers, f.parent, [dict(self.rows[0], lon=-114.99)])
            self.assertNotIn("approaches", layers)
            a.attach({}, f.parent, self.rows)
            layers["roads"]["sources"]["BC"] = "c"*64
            a.attach(layers, f.parent, self.rows)
            self.assertNotIn("approaches", layers)
            layers["roads"] = self.roads
            f.write_bytes(f.read_bytes().replace(b"Example", b"Modified"))
            a.attach(layers, f.parent, self.rows)
            self.assertEqual(layers, dict(roads=self.roads))

    def test_bad_feature_or_missing_map(self):
        for update in ({"water": [[[0, 1], [2, 1], [3, 5], [5, 6]]]},
                       {"lines": [["route", "", [[1, 2], [3, 4]]]]},
                       {"lines": [["track", "", [[True, 2], [3, 4]]]]},
                       {"lines": [["unknown", "", [[2001, 2], [3, 4]]]]}):
            data = deepcopy(self.data)
            data["maps"]["example"].update(update)
            with self.assertRaises(ValueError):
                a.checked(data, self.rows, self.roads)
        with self.assertRaises(ValueError):
            a.checked(dict(self.data, maps={}), self.rows, self.roads)


class StudyTests(unittest.TestCase):
    def test_small_offset_can_cross_request_boundary(self):
        site = dict(lat=27, lon=-112.00499, forecast_point="rounded")
        records = {"road": [10, 4, 0, -10, 0], "changed": True}
        flags = study.measure(site, records)
        self.assertTrue(flags["changed_250"] and flags["gained"])
        with self.assertRaises(ValueError):
            study.measure(site, dict(records, changed=False))
        missing = study.measure(site, {"track": [100, 8, 0, 0, 100]})
        self.assertTrue(missing["track_only_250"] and missing["missing"])
        self.assertFalse(missing["same"] or missing["changed"])

    def test_matching_requires_both_ends_and_deduplicates_ordered_pairs(self):
        good = dict(road_250=True, missing=False, changed=True)
        bad = dict(road_250=False, missing=True, changed=False)
        trips = [dict(days=5, starts="mon", pair=pair) for pair in ["ab", "ab", "ba", "ac"]]
        rows = list(study.pair_table(trips, {"a": good, "b": good, "c": bad}))
        self.assertEqual([r["n"] for r in rows[-2:]], [4, 3])
        self.assertEqual([rows[-1][k] for k in ("both_250", "missing", "same", "changed")], [2, 1, 0, 2])

    def test_public_counts_and_denominators(self):
        spec = Path(__file__).with_name("approach_design.md").read_text(encoding="utf-8")
        self.assertEqual(sha256(spec.encode()).hexdigest(), study.DESIGN)
        def table(name):
            with (study.prior.SUMMARY/(name+".csv")).open(encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))
        pins = table("approach_pins")
        self.assertEqual(tuple(pins[0]), study.PINS)
        self.assertEqual(len(pins), 6)
        for row in pins:
            r = {k: int(row[k]) for k in study.PINS[2:]}
            self.assertEqual(r["n"], r["road_250"]+r["track_only_250"]+r["neither_250"])
            self.assertEqual(r["road_250"], r["overview_250"]+r["gained"]-r["lost"])
            self.assertEqual(r["road_1000"], r["changed"]+r["same"])
            self.assertEqual(r["n"], r["road_1000"]+r["missing"])
        support = {(r["days"], r["starts"]): r for r in table("map_shortcut_support")}
        pairs = table("approach_pairs")
        self.assertEqual(tuple(pairs[0]), study.PAIRS)
        self.assertEqual(len(pairs), 12)
        for row in pairs:
            self.assertEqual(row["n"], support[row["days"], row["starts"]][row["unit"]])
            self.assertEqual(int(row["both_1000"]), int(row["changed"])+int(row["same"]))
            self.assertEqual(int(row["n"]), int(row["both_1000"])+int(row["missing"]))
            self.assertLessEqual(int(row["both_250"]), int(row["both_1000"]))
