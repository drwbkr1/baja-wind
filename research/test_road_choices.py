"""Offline checks for wind comparisons and graph coverage, no private data needed."""
from collections import Counter
import csv
from pathlib import Path
import unittest

import road_choices as study


def read(name, fields, key):
    with (study.trial.SUMMARY / name).open(encoding="utf-8", newline="") as f:
        table = csv.DictReader(f)
        assert tuple(table.fieldnames) == fields
        rows = list(table)
    result = {tuple(r[k] for k in key): Counter({k: int(v) for k, v in r.items() if k not in key}) for r in rows}
    assert len(result) == len(rows)
    return result


class TestRoadChoices(unittest.TestCase):
    def test_integer_costs_never_invent_an_endpoint(self):
        self.assertIsNone(study.lengths(40.1, None))
        self.assertEqual(study.lengths(40.1, 39.9), (41, 91, 41))
        self.assertEqual(study.lengths(40, 81.1), (40, 90, 82))
        counts, cells = Counter(), set()
        edge = {"roads": {"status": "unconnected", "ford_sensitive": True}}
        self.assertIsNone(study.measure(edge, "roads", 12, {}, {}, counts, cells))
        self.assertFalse(cells)
        self.assertEqual(counts, Counter(disconnected=1, ford_sensitive=1))

    def test_unknown_lead_is_neither_failed_nor_substituted(self):
        lead = {"pass": True, "km": 100, "net": 7}
        shorter = {"pass": True, "km": 70, "net": 7}
        counts = Counter()
        study.compare(counts, [None, shorter])
        self.assertEqual(counts["other_only"], 0)
        self.assertEqual(counts["comparable"], 0)
        study.compare(counts, [lead, None, shorter, shorter])
        self.assertEqual(counts["comparable"], 1)
        self.assertEqual(counts["all_mapped"], 0)
        self.assertEqual(counts["shorter_equal_hours"], 1)
        study.compare(counts, [{"pass": False}, shorter])
        self.assertEqual(counts["other_only"], 1)
        self.assertEqual(counts["both_pass"], 1)
        self.assertEqual(counts["all_mapped"], 1)

    def test_repeated_openings_are_not_distinct_routes(self):
        e = {"area": True, **{profile: {"status": "mapped"} for profile in study.PROFILES}}
        edges = {("a", "b"): e, ("b", "a"): e}
        def trip(a, b):
            return {"origin": a, "drives": [{"id": b}]}
        blocks = [{"init": "2026-10-05", "openings": [trip("a", "b"), trip("b", "a")]},
                  {"init": "2026-10-06", "openings": [trip("a", "b")]}]
        all_days = list(study.support(edges, blocks))[-1]
        self.assertEqual([all_days[k] for k in ("distinct", "mapped_uses", "most_used", "precise_mapped")],
                         [2, 3, 2, 0])

    def test_summaries_match_original_openings_and_pair_counts(self):
        design = Path(__file__).with_name("road_choices_design.md").read_text(encoding="utf-8")
        self.assertEqual(study.digest(design.encode()), study.DESIGN)
        rows = read("road_choices.csv", study.FIELDS, study.KEY)
        support = read("road_support.csv", study.SUPPORT, study.SUPPORT[:2])
        baseline = read("drives.csv", study.drive.FIELDS, study.drive.FIELDS[:5])
        self.assertEqual((len(rows), len(support)), (64, 6))
        for (week, starts, profile, setup), r in rows.items():
            base = baseline[week, starts, "100", "50", "12"]
            self.assertEqual([r[k] for k in ("origins", "move", "multiple")],
                             [base[k] for k in ("origins", "move", "another")])
            self.assertEqual(r["mapped"]+r["unmatched"]+r["disconnected"], r["candidates"])
            self.assertLessEqual(r["ford_sensitive"], r["disconnected"])
            self.assertLessEqual(r["all_mapped"], r["comparable"])
            self.assertLessEqual(r["comparable"], r["multiple"])
            self.assertLessEqual(r["graph_pass"], r["direct_pass"])
            self.assertLessEqual(r["graph_pass"]+r["distance_short"], r["mapped"])
        for (starts, profile), s in support.items():
            self.assertEqual(s["distinct"], s["unmatched"]+s["disconnected"]+s["mapped"])
            for hour in ("12", "15"):
                group = [r for (_, g, p, h), r in rows.items()
                         if (starts == "all" or starts == g) and (p, h) == (profile, hour)]
                self.assertEqual(len(group), 16 if starts == "all" else 8)
                self.assertEqual(sum(r["mapped"] for r in group), s["mapped_uses"])
                self.assertEqual(sum(r["candidates"] for r in group), s["candidates"])
        main = sum((r for k, r in rows.items() if k[1:] == ("mon", "roads", "12")), Counter())
        self.assertEqual([main[k] for k in ("move", "multiple", "candidates", "mapped", "direct_pass",
                                             "plus50_pass", "graph_pass", "comparable")], [17, 4, 22, 4, 4, 1, 0, 0])
