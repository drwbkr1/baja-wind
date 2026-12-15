"""Public, offline checks for the paired travel and forecast replay."""
from itertools import product
import csv
from pathlib import Path
import unittest

import trip_trial as trial


class TrialStudy(unittest.TestCase):
    def test_each_joint_failure_has_exactly_one_explanation(self):
        for travel, weather in product((True, False), repeat=2):
            self.assertEqual(trial.classify(travel, weather, True), "both_pass")
        self.assertEqual(trial.classify(True, True, False), "joint_only")
        self.assertEqual(trial.classify(False, True, False), "travel_only")
        self.assertEqual(trial.classify(True, False, False), "weather_only")
        self.assertEqual(trial.classify(False, False, False), "either")

    def test_distance_and_setup_can_fail_separately(self):
        home = dict(daytime=60, daily=[60]*3, general=65, hours=6)
        away = dict(daytime=80, daily=[80]*3, general=80, hours=10, first=[9, 10, 15])
        self.assertTrue(trial.outcome(home, away, 100, 10)["passed"])
        late = trial.outcome(home, away, 100, 11)
        long = trial.outcome(home, away, 101, 10)
        self.assertEqual((late["passed"], late["short"], late["net"]), (False, False, 2))
        self.assertEqual((long["passed"], long["short"], long["net"]), (False, True, 3))

    def test_weekly_tables_cover_the_same_openings(self):
        spec = Path(__file__).with_name("trial_design.md").read_text(encoding="utf-8")
        self.assertEqual(trial.digest(spec.encode()), trial.DESIGN)
        def read(name):
            with (trial.SUMMARY / name).open(encoding="utf-8", newline="") as stream:
                data = csv.DictReader(stream)
                if name == "trip_trial.csv":
                    self.assertEqual(tuple(data.fieldnames), trial.FIELDS)
                rows = list(data)
            self.assertEqual(len(rows), 128)
            return {tuple(r[k] for k in trial.KEY): {k: int(v) for k, v in r.items() if k not in trial.KEY}
                    for r in rows}
        rows, baseline = read("trip_trial.csv"), read("drives.csv")
        self.assertEqual(len(rows), 128)
        self.assertEqual(rows.keys(), baseline.keys())
        for key, r in rows.items():
            ref = baseline[key]
            self.assertEqual((r["origins"], r["move"], r["travel_pass"], r["repeat"]),
                             (ref["origins"], ref["move"], ref["lead_pass"], ref["lead_repeat"]))
            self.assertEqual(r["both_pass"]+r["joint_only"]+r["either"]+r["travel_only"]+r["weather_only"],
                             r["move"])
            self.assertEqual(r["repeat"]+r["restored"], r["both_pass"])
            self.assertEqual(r["travel_pass"], r["repeat"]+r["weather_only"]+r["joint_only"])
            self.assertLessEqual(r["conditional"], r["weather_pass"])
            self.assertLessEqual(r["pairs"], r["move"])
            self.assertLessEqual(r["across_short"], r["across"])
        main = [r for key, r in rows.items() if key[1:] == ("mon", "100", "50", "12")]
        self.assertEqual(len(main), 8)
        self.assertEqual([sum(r[k] for r in main) for k in ("move", "both_pass", "travel_only", "weather_only",
                                                           "either", "joint_only", "restored", "warning")],
                         [17, 9, 1, 1, 4, 2, 1, 0])
