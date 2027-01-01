"""Unit checks and public aggregate reconciliation without the private archive."""
from collections import defaultdict
import csv
from datetime import datetime, timedelta
import unittest

import station_pairs as pairs

NOW = datetime(2027, 1, 1, 0, 3, 41)
SEC = timedelta(seconds=1)
HOUR = timedelta(hours=1)
TRIP = ("start", "finish")
RANKS = {"start": [(10, "a"), (11, "b")], "finish": [(9, "b"), (15, "a")]}
GROUPS = {"a": "west", "b": "east"}


def read(name):
    with (pairs.HERE/"summary"/("station_pairs_"+name+".csv")).open(encoding="utf8") as handle:
        return list(csv.DictReader(handle))


def flags(a, b, groups=GROUPS, radius=10):
    histories = {"a": a, "b": b}
    return pairs.coverage(TRIP, pairs.select(RANKS, histories), histories, groups, NOW, radius)[1]


class PairedReports(unittest.TestCase):
    def test_keep_previous_layer_frozen(self):
        at = NOW-2*HOUR
        index = {"a": [(at-5*HOUR, at), (at-HOUR, at), (at-SEC, at+SEC)]}
        batch = (at-SEC, at, {"a"}, {"a"})
        last, old = pairs.layer(index, batch, NOW)
        self.assertEqual(last["a"], at-HOUR)
        self.assertEqual(old["a"], [at-HOUR])
        with self.assertRaises(ValueError):
            pairs.layer(index, batch, at-SEC)

    def test_age_and_time_edges_are_inclusive_except_archive(self):
        at = NOW-6*HOUR
        self.assertIn("latest", flags([at], [at+300*SEC]))
        self.assertNotIn("latest", flags([at], [at+301*SEC]))
        self.assertNotIn("six_hours", flags([at-SEC], [at]))
        self.assertNotIn("recent", flags([NOW-pairs.DAY], [NOW]))
        self.assertIn("latest_exact", flags([NOW], [NOW]))

    def test_geography_precedes_recency(self):
        self.assertEqual(flags([NOW], [NOW], radius=9.999), set())
        self.assertEqual(flags([NOW], [NOW], {"a": "one", "b": "one"}), {"near"})
        pool = {"a": [NOW]}
        same = pairs.select(RANKS, pool)
        ids, labels = pairs.coverage(TRIP, same, pool, GROUPS, NOW, 25)
        self.assertEqual((ids, labels), (frozenset({"a"}), {"near"}))
        self.assertEqual(pairs.coverage(TRIP, pairs.select(RANKS, {}), {}, GROUPS, NOW, 25)[1], set())

    def test_use_older_side_of_youngest_pair(self):
        left, right = [NOW, NOW-HOUR, NOW-2*HOUR], [NOW-HOUR-SEC, NOW-2*HOUR]
        selected = flags(left, right)
        self.assertIn("search", selected)
        self.assertIn("search_exact", selected)
        self.assertNotIn("latest", selected)
        self.assertEqual(pairs.youngest(left, right, NOW), HOUR+SEC)
        self.assertIsNone(pairs.youngest([NOW], [NOW-301*SEC], NOW))

    def test_one_airport_file_can_supply_multiple_stations(self):
        panel = {k: {"agency": "IEM"} for k in "abc"}
        panel["d"] = {"agency": "SMN"}
        result = pairs.advance(panel, {"d"}, {"IEM"}, {"a": NOW, "b": NOW-SEC},
                               {"a": NOW, "b": NOW, "c": NOW})
        self.assertEqual(result, dict(files=1, supplied=3, first=1, advanced=1, no_advance=1))

    def test_changes_and_reused_pairs(self):
        ranks = {**RANKS, "other": [(3, "b")]}
        routes = [TRIP, ("start", "other")]
        counts, ages = defaultdict(list), defaultdict(list)
        live = {"a": [NOW], "b": [NOW]}
        earlier = {"a": [NOW]}
        row = pairs.compare(routes, ranks, GROUPS, (earlier, live), NOW, NOW.date(), 25, counts, ages)
        self.assertEqual((row["changed"], row["gained"], row["lost"]), (2, 2, 0))
        self.assertEqual((row["after_latest"], row["after_latest_pairs"]), (2, 1))
        back = pairs.compare(routes, ranks, GROUPS, (live, earlier), NOW, NOW.date(), 25, counts, ages)
        self.assertEqual((back["gained"], back["lost"]), (0, 2))

    def test_public_tables_keep_missing_checks_and_distinct_pairs(self):
        days = read("downloads")
        dates = {r["date_utc"] for r in days if r["checked_utc"]}
        self.assertEqual((len(days), len(dates)), (17, 14))
        for r in days:
            if not r["checked_utc"]:
                self.assertFalse(any(v for k, v in r.items() if k != "date_utc"))
            else:
                self.assertEqual(int(r["supplied"]), sum(int(r[k]) for k in ("first","advanced","no_advance")))
        totals = {(r["radius_km"], r["layer"], r["screen"]): r for r in read("coverage")}
        self.assertEqual(len(totals), 48)
        for km in ("10", "25", "50"):
            rows = [r for r in read("daily") if r["radius_km"] == km]
            self.assertEqual({r["date_utc"] for r in rows}, dates)
            self.assertEqual(sum(int(r["routes"]) for r in rows), 182)
            for row in rows:
                self.assertEqual(int(row["after_latest"])-int(row["before_latest"]),
                                 int(row["gained"])-int(row["lost"]))
            for view in ("before", "after"):
                for label in ("six_hours", "latest", "search"):
                    for suffix, key in (("", "route_days"), ("_pairs", "pair_days")):
                        total = sum(int(r[f"{view}_{label}{suffix}"]) for r in rows)
                        self.assertEqual(total, int(totals[km, view, label][key]))
            ages = [r for r in read("age") if r["radius_km"] == km]
            self.assertEqual([int(r["hours"]) for r in ages], [1,2,3,6])
            for key in ("route_days", "routes", "pair_days", "pairs"):
                seq = [int(r[key]) for r in ages]
                self.assertEqual(seq, sorted(seq))
                self.assertEqual(seq[-1], int(totals[km, "after", "search"][key]))
                self.assertLessEqual(int(totals[km, "after", "latest"][key]), seq[-1])
