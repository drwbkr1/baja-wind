import csv
import unittest
from collections import Counter
from pathlib import Path

from evaluate import HOURS, distance, number, ranking, scores


class Methods(unittest.TestCase):
    def test_bounds(self):
        for value in ["", "/////", "nan", "-1", "200"]:
            self.assertIsNone(number(value, 150))
        self.assertEqual(number("0", 150), 0)

    def test_distance(self):
        self.assertAlmostEqual(distance((25, -110), (26, -110)), 111.19, places=2)

    def test_signed_error(self):
        self.assertEqual(scores([(1, 4), (2, 3)])["bias_mph"], -2)

    def test_forecast_frozen_before_missing_observations(self):
        f = {"a": dict.fromkeys(HOURS, 6), "b": dict.fromkeys(HOURS, 7)}
        f["a"][HOURS[0]] = 42
        obs = {"a": dict.fromkeys(HOURS[1:], 6), "b": dict.fromkeys(HOURS, 7)}
        r = ranking(obs, f, ["a", "b"], lambda k: (0, 0))
        self.assertEqual(len(r), 16)
        self.assertEqual(r[0]["outcome"], "reversed")
        self.assertEqual(r[0]["matched"], 23)
        self.assertEqual(r[1]["outcome"], "correct")
        for t in HOURS[1:3]:
            del obs["a"][t]
        self.assertEqual(len(ranking(obs, f, ["a", "b"], lambda k: (0, 0))), 15)

    def test_published_totals(self):
        def read(name):
            with (Path(__file__).parent / "summary" / name).open() as f:
                return list(csv.DictReader(f))
        pairs = read("pairs.csv")
        self.assertEqual(len(pairs), 221)
        counts = Counter((r["group"], r["outcome"]) for r in pairs if float(r["km"]) <= 200)
        self.assertEqual(sum(counts.values()), 57)
        self.assertEqual(counts["4_plus", "correct"], 7)
        sites = [r for r in read("stations.csv") if r["core"] == "True"]
        self.assertEqual(sum(int(r["hours"]) for r in sites), 2638)
        self.assertEqual(len(read("coverage.csv")), 28)
        self.assertEqual(sum(r["outcome"] == "correct" for r in read("san_felipe.csv")), 3)


if __name__ == "__main__":
    unittest.main()
