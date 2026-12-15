"""The published comparison and small synthetic searches need no private inputs."""
import csv
from pathlib import Path
import unittest

import local_picks as replay


def issue(a, b):
    def item(point, pair):
        return dict(cell=point, score=pair[0], hours=pair[1])
    return dict(init="2026-10-05T00:00:00Z", forecasts={
        "a": item("west", a), "twin": item("west", a), "b": item("east", b)})


class LocalPicks(unittest.TestCase):
    def test_ties_and_returns_count_points_and_keep_signed_hours(self):
        frames = [issue((90, 20), (85, 14)), issue((80, 15), (80, 13)),
                  issue((75, 11), (81, 12)), issue((91, 18), (88, 14))]
        totals = replay.score(dict(leaders=["a", "b", "b", "twin"], friday="b"), frames)
        self.assertEqual([totals[k] for k in ("transitions", "changed", "still_tied", "returned")],
                         [3, 2, 1, 1])
        self.assertEqual([totals["next_" + k] for k in replay.SCORES], [1, 1, 0, -2, 0, 1, 1])
        self.assertEqual([totals["last_" + k] for k in replay.SCORES], [0, 1, 0, 0, 0, 0, 0])
        self.assertEqual([totals["friday_" + k] for k in replay.SCORES], [1, 0, 3, 4, 1, 0, 0])

    def test_centers_do_not_duplicate_point_sets(self):
        frames = [issue((80, 12), (80, 12)), issue((75, 12), (90, 16))]
        common = dict(radius=100, state="BCS", points=["east", "west"], ids=["a", "b"], friday="a")
        block = dict(issues=frames, searches=[
            dict(common, center="z", leaders=["b", "b"]),
            dict(common, center="a", leaders=["a", "b"]),
            dict(common, center="t", points=["west"], ids=["a", "twin"]),
            dict(common, center="v", points=[], ids=[])])
        sets, centers, empty, _ = replay.weekly({"weeks": [block]})
        self.assertEqual([sets[k] for k in ("no_point", "one_point", "shared_only", "multiple")],
                         [1, 1, 1, 2])
        self.assertEqual((sets["n"], sets["changed"], centers["n"], centers["changed"]), (1, 1, 2, 1))
        self.assertEqual((empty["n"], empty["last_gap_sum"]), (0, 0))

    def test_frozen_design_and_complete_public_panel(self):
        root = Path(__file__).parent
        design = (root / "local_picks_design.md").read_text(encoding="utf-8")
        self.assertEqual(replay.digest(design.encode()), replay.DESIGN)
        with (root / "summary/local_picks.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(tuple(reader.fieldnames), replay.COLUMNS)
            rows = list(reader)
        self.assertEqual(len(rows), 32)
        for radius in ("100", "200"):
            for weight in ("centers", "sets"):
                sample = [r for r in rows if r["radius_km"] == radius and r["weight"] == weight]
                self.assertEqual(len(sample), 8)
                self.assertEqual(len({r["monday_utc"] for r in sample}), 8)
                for r in sample:
                    self.assertEqual(sum(int(r[k]) for k in ("no_point", "one_point", "multiple")), 23)
                    self.assertEqual(r["n"], r["sets" if weight == "sets" else "multiple"])
                    self.assertEqual(int(r["transitions"]), 7 * int(r["n"]))
                    self.assertLessEqual(int(r["still_tied"]), int(r["changed"]))
                    self.assertLessEqual(int(r["returned"]) + int(r["last_different"]), int(r["n"]))
        primary = [r for r in rows if r["weight"] == "sets" and r["radius_km"] == "100"]
        self.assertEqual([sum(int(r[k]) for r in primary) for k in
                          ("n", "returned", "last_different", "last_gain_three", "last_lost_four")],
                         [56, 20, 13, 7, 10])
