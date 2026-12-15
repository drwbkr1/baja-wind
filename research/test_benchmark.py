"""Synthetic benchmark cases only. No archive or other data files are opened."""
from datetime import datetime, timedelta
import json
import unittest

from benchmark import METHODS, evaluate

SECTORS = {k: "north" if k in "ABC" else "south" for k in "ABCDEF"}
LOCATIONS = {k: (lat, -115.) for k, lat in zip("ABCDEF", [30, 31, 32, 29, 28, 27])}
PAIRS = [("A", "B", 100.), ("D", "E", 120.)]
START = datetime(2026, 12, 7)
TEST = START + timedelta(weeks=5)


def week(init, training=False):
    result = []
    for k, typical, speed in zip("ABCDEF", [8, 7, 10, 3, 12, 18], [2, 3, 4, 8, 9, 10]):
        for day in range(7):
            for hour in range(16, 24):
                t = init + timedelta(days=day, hours=hour)
                y = typical + hour-16 if training else speed+2
                result.append(dict(init=init, valid=t, station=k, observed=y,
                                   speed=y+4 if training else speed))
    return result


class Benchmark(unittest.TestCase):
    def setUp(self):
        self.train = [row for i in range(4) for row in week(START+timedelta(weeks=i), True)]
        self.test = week(TEST)

    def score(self, pairs=PAIRS, sectors=SECTORS):
        return evaluate(self.train, self.test, pairs, sectors, LOCATIONS)

    def test_speed_methods_seasons_and_distance_sensitivity(self):
        self.test.extend(week(datetime(2027, 7, 5)))
        result = self.score()
        json.dumps(result, allow_nan=False)
        self.assertEqual(result["eligible"], list("ABCDEF"))
        self.assertEqual(result["speed"]["raw"], dict(n=672, mae_mph=2, bias_mph=-2))
        self.assertEqual(result["hours"][0]["predicted"]["offset"], 0)
        self.assertEqual(result["hours"][1]["predicted"]["station_hour"], 9)
        self.assertEqual(result["ranking"]["200"]["raw"]["correct"], 8)
        self.assertEqual(result["ranking"]["100"]["raw"]["correct"], 4)
        self.assertEqual(result["ranking"]["100"]["station_hour"]["reversed"], 4)
        self.assertEqual(result["ranking"]["100"]["offset"]["forecast_tie"], 4)

    def test_only_outside_station_means_contribute_even_with_uneven_coverage(self):
        for row in self.train:
            if row["station"] in "ABC":
                row["observed"] = 55
            if row["station"] == "E" and (row["valid"]-START).days < 8:
                row["observed"] = None
        result = self.score()
        self.assertEqual(result["training_counts"]["E"]["16"], 20)
        a = (3 + 12/2 + 18/3) / (1 + 1/2 + 1/3)
        b = (3/2 + 12/3 + 18/4) / (1/2 + 1/3 + 1/4)
        self.assertAlmostEqual(result["hours"][0]["predicted"]["sector_hour"], a)
        self.assertAlmostEqual(result["decisions"][0]["predicted_gap"]["sector_hour"], a-b)

    def test_cross_sector_pair_excludes_both_regions(self):
        result = self.score([("A", "D", 90.)])
        self.assertEqual(result["speed"]["sector_hour"]["n"], 336)
        self.assertEqual(result["exclusions"]["decisions"], {"sector_coverage": 2})
        self.assertEqual(result["ranking"]["200"]["raw"]["n"], 0)
        # One donor outside both endpoint sectors is still insufficient.
        result = self.score([("A", "D", 90.)], SECTORS | {"F": "east"})
        self.assertEqual(result["decisions"][0]["reason"], "sector_coverage")
        result = self.score([("A", "D", 90.)], SECTORS | {"E": "east", "F": "east"})
        a = (12/2 + 18/3) / (1/2 + 1/3)
        d = (12 + 18/2) / (1 + 1/2)
        self.assertAlmostEqual(result["decisions"][0]["predicted_gap"]["sector_hour"], a-d)

    def test_one_undercovered_training_hour_excludes_station_for_all_methods(self):
        for row in self.train:
            if row["station"] == "A" and row["valid"].hour == 17 and (row["valid"]-START).days < 9:
                row["speed"] = None
        result = self.score()
        self.assertNotIn("A", result["eligible"])
        self.assertEqual(result["exclusions"]["hours"], {"training_coverage": 56})
        for m in METHODS:
            self.assertEqual(result["speed"][m]["n"], 280)
            self.assertEqual(result["ranking"]["200"][m]["n"], 2)

    def test_freeze_all_forecasts_then_weight_observed_days_equally(self):
        self.test[0]["speed"] = 100
        for i, row in enumerate(self.test[:24]):
            row["observed"] = None if i < 2 else (14 if i < 8 else 1)
        decision = self.score()["decisions"][0]
        self.assertEqual(decision["common"], [6,8,8])
        self.assertAlmostEqual(decision["predicted_gap"]["raw"], (97-23)/24)
        # Daily gaps are +9, -4, -4. Pooling the hours would reverse the sign.
        self.assertAlmostEqual(decision["observed_gap"], 1/3)
        self.assertEqual(decision["outcome"]["raw"], "correct")
        self.test[2]["observed"] = None
        self.assertEqual(self.score()["decisions"][0]["reason"], "observation_coverage")

    def test_missing_forecast_does_not_shorten_window_and_ties_stay_visible(self):
        self.test.pop(0)
        for row in self.test:
            if row["station"] == "A":
                row["observed"] = 5
        result = self.score()
        self.assertEqual(result["exclusions"]["decisions"], {"missing_forecast": 1})
        self.assertEqual(result["exclusions"]["hours"], {"missing_forecast": 1})
        self.assertEqual(result["ranking"]["100"]["raw"]["observed_tie"], 1)
        self.assertEqual(result["ranking"]["100"]["offset"]["both_tie"], 1)

    def test_reject_time_leakage_and_repeated_hours(self):
        self.test = week(START)
        with self.assertRaisesRegex(ValueError, "Training"):
            self.score()
        self.test = week(TEST)
        self.test.append(self.test[0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.score()
