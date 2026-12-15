"""Synthetic graph and public replay checks. No road extracts or camps required."""
from collections import Counter
from contextlib import redirect_stderr
from copy import deepcopy
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas_map import encode
import detour
import detour_layer as layer
import detour_study as study
import road_study


def camp(k, state, lat):
    return dict(id=k, state=state, lat=lat, lon=-115, kind="campground", review="check_local")


class GraphTests(unittest.TestCase):
    def test_interior_of_long_segment_and_overlapping_endpoints(self):
        g = detour.ShortcutGraph()
        g.add([(1, (30, -115)), (2, (30.1, -115)), (3, (30.2, -115))])
        g.index()
        self.assertEqual(g.endpoints((30.05, -115))[1], {1, 2})
        rows, counts = detour.pairs(g, {"a": (30.05, -115), "b": (30.15, -115)})
        self.assertEqual(rows, [["a", "b", 0, 0]])
        self.assertEqual(counts, {"a": [2, 2], "b": [2, 2]})

    def test_both_directions_optimistic_but_not_screened(self):
        pins = {i: (30+i*.01, -115) for i in range(1, 6)}
        g = detour.ShortcutGraph()
        g.add(list(pins.items()))
        g.add([(6, (31, -115)), (7, (32, -115))])
        target = g.shortest({4, 5}, {"a": {1, 2}, "b": set(), "c": {6}})
        self.assertAlmostEqual(target["a"], detour.distance(pins[4], pins[2]))
        self.assertEqual(target["a"], g.shortest({1, 2}, {"b": {4}})["b"])
        self.assertIsNone(target["b"])
        self.assertIsNone(target["c"])
        self.assertIsNone(g.shortest(set(), {"a": {2}})["a"])
        directed = road_study.Network()
        directed.add(1, {"highway": "primary", "oneway": "yes"}, list(pins.items()))
        directed.index()
        trips = layer.screen(directed, {"a": pins[1], "b": pins[4]}, [("a", "b"), ("b", "a")])
        self.assertEqual(set(trips), {("a", "b")})

    def test_disconnected_is_not_zero_and_larger_window_can_gain_a_match(self):
        g = detour.ShortcutGraph()
        g.add([(1, (30, -115)), (2, (30.001, -115)), (3, (30.002, -115))])
        g.add([(4, (30.08, -115)), (5, (30.081, -115))])
        g.index()
        rows, _ = detour.pairs(g, {"a": (30, -115), "b": (30.02, -115), "c": (30.08, -115)})
        self.assertEqual(rows, [["a", "b", None, 0], ["a", "c", None, None], ["b", "c", None, None]])


class LayerTests(unittest.TestCase):
    def setUp(self):
        self.sites = {k: camp(k, state, lat) for k, state, lat in
                      [("a", "BC", 30), ("b", "BC", 30.3), ("c", "BCS", 29.9)]}
        self.sources = {s: dict(sha256=str(i)*64, replication_utc="2026-12-01T00:00:00Z")
                        for i, s in enumerate(("BC", "BCS"))}
        pair = (55.2, 48.9)
        self.layer = layer.pack(self.sites, self.sources, {("a", "b"): pair, ("b", "a"): pair},
                                {("a", "b"): 90.15})
        self.roads = dict(sources=self.layer["sources"], dates=self.layer["dates"])

    def test_bound_to_roster_and_state_extracts(self):
        self.assertEqual(layer.validate(self.layer, self.sites, self.roads), {"a|b": [48, 90], "b|a": [48, None]})
        moved = deepcopy(self.sites)
        moved["a"]["lat"] += .001
        with self.assertRaises(ValueError):
            layer.validate(self.layer, moved, self.roads)
        for field in ("sources", "dates"):
            with self.assertRaises(ValueError):
                layer.validate(self.layer, self.sites, {**self.roads, field: {}})

    def test_reject_unexpected_pairs_bad_lengths_and_conflicting_profiles(self):
        for change in ({"a|c": [10, 90]}, {"a|b": [47, 90]}, {"b|a": [48, 47]}, {"a|b": [48, True]},
                       {"b|a": [-1, 90]}, {"a|b": [48, 99.5]}, {"a|b": [None, 90]}):
            broken = deepcopy(self.layer)
            broken["links"].update(change)
            with self.assertRaises(ValueError):
                layer.validate(broken, self.sites, self.roads)
        with self.assertRaises(ValueError):
            study.thresholds(80, 81, 70)
        with self.assertRaises(ValueError):
            study.thresholds(None, 72, None)

    def test_optional_layer_failure_leaves_roads(self):
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()):
            folder = Path(tmp)
            data = {"roads": self.roads}
            src = folder/layer.FILE
            src.write_bytes(encode(dict(data=self.layer, sha256=sha256(encode(self.layer)).hexdigest())))
            layer.attach(data, folder, self.sites.values())
            self.assertEqual(data.pop("detours"), self.layer["links"])
            src.write_bytes(src.read_bytes().replace(b"90]", b"99]"))
            layer.attach(data, folder, self.sites.values())
            self.assertEqual(data, {"roads": self.roads})


class ReplayTests(unittest.TestCase):
    def test_five_days_need_five_hours_and_three_daily_wins(self):
        home = dict(daytime=60, daily=[60]*5, general=60, hours=3)
        dest = dict(daytime=80, daily=[80]*5, general=80, hours=8, first=[9])
        self.assertTrue(study.previous.trial.outcome(home, dest, 100)["passed"])
        self.assertFalse(study.previous.trial.outcome(home, dest, 100, 10)["passed"])
        dest["daily"] = [100, 100, 68, 66, 66]
        self.assertFalse(study.previous.trial.outcome(home, dest, 100)["passed"])

    def test_cutoff_is_inclusive_and_unknown_stays_missing(self):
        a = study.judge(study.thresholds(85, 84.9, 80.99), 80)
        b = study.judge(study.thresholds(None, 90, 81), 80)
        c = study.judge(study.thresholds(None, None, None), 80)
        self.assertEqual((a["split"], a["wide"], b["wide"], c["wide"]), (True, "within", "over", "missing"))
        counts = study.count([[], [a, b], [b, c], [b]])
        self.assertEqual([counts[k] for k in ("origins", "move", "choices", "split", "lead_over", "every_over")],
                         [4, 3, 5, 1, 2, 1])

    def test_public_denominators_match_original_replay(self):
        self.assertEqual(study.digest(Path(__file__).with_name("detour_design.md").read_text(encoding="utf-8").encode()),
                         study.DESIGN)
        def read(name):
            with (study.SUMMARY/(name+".csv")).open(encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))
        base = {(r["week_utc"], r["starts"]): r for r in read("road_choices")
                if r["profile"] == "roads" and r["setup"] == "12"}
        combined = read("map_shortcuts")
        self.assertEqual(tuple(combined[0]), ("days", *study.FIELDS))
        weekly = [r for r in combined if r["days"] == "3"]
        self.assertEqual(len(weekly), 16)
        totals = Counter()
        for row in weekly:
            earlier = base.pop((row["week_utc"], row["starts"]))
            counts = {k: int(row[k]) for k in study.FIELDS[2:]}
            totals.update(counts)
            self.assertEqual((row["origins"], row["move"], row["choices"], row["common"]),
                             (earlier["origins"], earlier["move"], earlier["candidates"], earlier["mapped"]))
            for p in study.PROFILES:
                self.assertEqual(sum(counts[p+"_"+k] for k in ("missing", "over", "within")), counts["choices"])
            self.assertLessEqual(counts["wide_over"], counts["tight_over"])
            self.assertLessEqual(counts["every_over"], counts["lead_over"])
            self.assertLessEqual(counts["lead_over"]+counts["lead_split"], counts["move"])
            self.assertLessEqual(counts["split"], counts["common"])
        self.assertFalse(base)
        self.assertEqual([totals[k] for k in ("origins", "move", "choices", "wide_over", "tight_over", "split",
                                              "common", "lead_over", "every_over", "lead_split")],
                         [736, 56, 84, 9, 13, 8, 13, 4, 4, 8])
        support = [r for r in read("map_shortcut_support") if r["days"] == "3"]
        self.assertEqual(tuple(support[0]), ("days", *study.SUPPORT))
        self.assertEqual([s["starts"] for s in support], ["mon", "tue-thu", "all"])
        self.assertEqual([support[-1][k] for k in ("choices", "distinct", "wide_over", "split")], ["84", "15", "8", "2"])

        self.assertEqual(study.digest(Path(__file__).with_name("detour_five.md").read_text(encoding="utf-8").encode()),
                         study.FIVE)
        self.assertEqual(len(combined), 32)
        paired = read("map_shortcut_pairs")
        self.assertEqual(tuple(paired[0]), study.PAIRED)
        for r in paired:
            group = [x for x in combined if x["starts"] == r["starts"]]
            parts = {k: int(r[k]) for k in study.PAIRED[1:]}
            both = parts["different"]+parts["same"]
            self.assertLessEqual(parts["new_over"]+parts["cleared"]+parts["unknown"], parts["same"])
            for days, key, other in (("3", "three_only", "five_only"), ("5", "five_only", "three_only")):
                cases = [x for x in group if x["days"] == days]
                self.assertEqual(len(cases), 8)
                self.assertEqual(sum(int(x["move"]) for x in cases), both+parts[key])
                self.assertEqual(sum(int(x["origins"]) for x in cases), both+parts[key]+parts[other]+parts["neither"])
        five = [x for x in combined if x["days"] == "5"]
        self.assertEqual([sum(int(x[k]) for x in five) for k in ("move", "choices", "wide_over", "split", "lead_over")],
                         [27, 37, 8, 1, 5])
        by_five = read("map_shortcut_support")[-1]
        self.assertEqual([by_five[k] for k in ("days", "starts", "choices", "distinct", "wide_over")],
                         ["5", "all", "37", "11", "5"])
