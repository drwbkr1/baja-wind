"""Checks for the nearby point comparison with no private inputs."""
import csv
from pathlib import Path
import unittest

import nearby


class NearbyTest(unittest.TestCase):
    def test_next_radius_can_add_a_point_without_a_gain(self):
        home = dict(lat=30, lon=-115, coast="Gulf", precision="site")
        beaches = dict(a=home, b=dict(home, lat=30.4), c=dict(home, lat=31, coast="Pacific"))
        cells = {"a": 1, "b": 1, "c": 2}
        frames = []
        for hours in (13, 12, 14):
            scores = dict(a=dict(score=80, hours=10), b=dict(score=80, hours=10), c=dict(score=85, hours=hours))
            searches = {
                ("a", "both", 100): dict(camps=2, points=1, leader="a", next=dict(
                    radius=150, points=2, km=nearby.distance((30, -115), (31, -115)), coast="Pacific")),
                ("a", "both", 150): dict(leader="c"),
            }
            frames.append((scores, searches))
        row = nearby.classify("a", home, beaches, cells, frames, "both", 100)
        self.assertTrue(row["shared_only"] and row["multi_pin"] and row["nearest_across"])
        self.assertFalse(row["multi_point"] or row["different_from_center"])
        self.assertEqual([row[f"new_across_{i}"] for i in range(1, 4)], [True, False, True])
        self.assertFalse(row["gain_all"])

    def test_december_offsets_and_unrounded_hours(self):
        run = dict(init="2026-12-15T00:00:00Z", hours=216, data={})
        for state in ("BC", "BCS"):
            speed = [9*1.609344]*216
            speed[72+16] = 9.01*1.609344
            run["data"][state] = dict(speed=speed, gust=[0]*216)
        scores = nearby.ratings(run, {s: dict(state=s) for s in run["data"]})
        self.assertEqual(scores, dict(BC=dict(score=80, hours=24), BCS=dict(score=80, hours=23)))

    def test_public_columns_totals_and_design(self):
        root = Path(__file__).parent
        self.assertEqual(nearby.outlook.digest((root/"nearby_design.md").read_text(encoding="utf-8").encode()),
                         nearby.DESIGN)
        with (root/"summary/nearby.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(tuple(reader.fieldnames), nearby.FIELDS)
            raw = list(reader)
        rows = {(r["state"], r["coasts"], int(r["radius_km"])):
                {k: int(r[k]) for k in nearby.FIELDS[3:]} for r in raw}
        self.assertEqual(len(raw), 24)
        for state, n in (("BC", 11), ("BCS", 16)):
            for radius in nearby.RADII:
                both = rows[state, "both", radius]
                same = rows[state, "same", radius]
                self.assertEqual(both["multi_point"] - same["multi_point"], both["requires_crossing"])
                for r in (both, same):
                    self.assertEqual(n, r["centers"])
                    self.assertEqual(n, r["empty"] + r["single"] + r["multi_point"])
                    self.assertEqual(r["multi_pin"], r["multi_point"] + r["shared_only"])
                    self.assertLessEqual(r["expanded"], n-r["multi_point"])
                    for i in (1, 2, 3):
                        self.assertLessEqual(r["gain_all"], r[f"gain_{i}"])
                        self.assertLessEqual(r[f"new_across_{i}"], r[f"new_gain_{i}"])
                        self.assertLessEqual(r[f"new_gain_{i}"], r[f"wider_gain_{i}"])
                        self.assertLessEqual(r[f"wider_gain_{i}"], r["expanded"])
                        self.assertEqual(same[f"new_across_{i}"], 0)
        keep = [rows[s, "both", 100] for s in ("BC", "BCS")]
        self.assertEqual([sum(r[k] for r in keep) for k in
                          ("multi_pin", "multi_point", "different_from_center", "gain_all", "new_across_3")],
                         [20, 17, 22, 6, 2])
