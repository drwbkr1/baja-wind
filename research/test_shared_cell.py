"""Synthetic La Paz cases and public data checks. No source reports required."""
import copy
import csv
from datetime import timedelta
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

import shared_cell as s
import shared_cell_chart as chart


class Inputs(unittest.TestCase):
    def test_different_point_clock_units_or_wind_fails(self):
        init = s.TRAIN[0]
        utc = [(init + timedelta(hours=h)).isoformat(timespec="minutes") for h in range(168)]
        unit = dict(time="iso8601", wind_speed_10m="km/h", wind_direction_10m="°", wind_gusts_10m="km/h")
        fields = dict(time=utc, wind_speed_10m=[0]*168, wind_direction_10m=[90]*168,
                      wind_gusts_10m=[None] + [2]*167)
        point = dict(latitude=1, longitude=2, utc_offset_seconds=0, hourly_units=unit, hourly=fields)

        def check(other):
            return list(s.common_weather(init, (1, 2), [point, other]))

        self.assertEqual(len(check(point)), 56)
        for other in (dict(point, longitude=3), dict(point, utc_offset_seconds=1),
                      dict(point, hourly_units=dict(unit, wind_speed_10m="mph"))):
            with self.assertRaises(ValueError):
                check(other)
        other = copy.deepcopy(point)
        other["hourly"]["wind_speed_10m"][-1] = 1
        with self.assertRaisesRegex(ValueError, "Unequal"):
            check(other)
        fields["wind_direction_10m"][0] = None
        with self.assertRaisesRegex(ValueError, "Invalid"):
            check(point)

    def test_halfway_goes_earlier_and_missing_never_moves_to_later(self):
        t = s.TEST[0] + timedelta(hours=16)
        indexed = {t: {-15: {(1.852, 0, None)}}}
        early, late = (t - timedelta(minutes=m) for m in (20, 10))
        station = {late: [(late, t, 10.)]}
        self.assertEqual(s.match([t], indexed, station)[t]["reason"], "station")
        station[early] = [(early, t, 5.), (early, t + timedelta(minutes=1), 0.)]
        row = s.match([t], indexed, station)[t]
        self.assertEqual((row["station_min"], row["minutes"], row["b"]), (-20, 5, 0))
        self.assertAlmostEqual(row["a"], 1.852/1.609344)
        station[early].append((early, t + timedelta(minutes=1), 1.))
        self.assertEqual(s.match([t], indexed, station)[t]["reason"], "station")
        with self.assertRaisesRegex(ValueError, "Repeated target"):
            s.match([t, t], indexed, station)

    def test_dont_replace_a_closer_bad_airport_report(self):
        t = s.TEST[0] + timedelta(hours=16)
        indexed = {t: {-15: {(1.852, 0, None)}, -14: {(None, 0, None)}}}
        self.assertEqual(s.match([t], indexed, {})[t]["reason"], "missing_speed")

    def test_history_uses_paired_gaps_and_earlier_issues_only(self):
        start = s.TRAIN[0]
        rows = {start + timedelta(days=d, hours=h): dict(reason="matched", a=h, b=17)
                for d in range(20) for h in range(16, 24)}
        self.assertEqual(s.history(rows)["hour"][16], -1)
        self.assertEqual(s.history(rows)["constant"], 2.5)
        with self.assertRaisesRegex(ValueError, "Training date"):
            s.history({**rows, start + timedelta(days=28, hours=16): dict(reason="station")})
        rows[start + timedelta(hours=16)] = dict(reason="station")
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            s.history(rows)


class Gaps(unittest.TestCase):
    def setUp(self):
        self.tt = [s.TEST[0] + timedelta(days=d, hours=h) for d in range(3) for h in range(16, 24)]
        self.p = {t: dict(gap={k: 24. if i == 0 else 0. for k in s.METHODS})
                  for i, t in enumerate(self.tt)}
        self.obs = {t: dict(reason="matched", minutes=0, a=9, b=12 if i < 8 else 9)
                    for i, t in enumerate(self.tt)}

    def test_equal_days_and_all_predictions_when_observations_are_missing(self):
        for t in self.tt[:2]:
            self.obs[t] = dict(reason="station")
        case = s.case(self.tt, self.p, self.obs, False)
        self.assertEqual(case["actual"], -1)
        self.assertEqual(case["gap"]["hour"], 1)
        self.assertFalse(case["complete"])
        self.obs[self.tt[2]]["minutes"] = 1
        self.assertIsNone(s.case(self.tt, self.p, self.obs, True))
        with self.assertRaisesRegex(ValueError, "calendar"):
            s.case(self.tt[::-1], self.p, self.obs, False)

    def test_zero_floor_threshold_and_ties(self):
        t = self.tt[0]
        def check(a, b):
            self.obs[t].update(a=a, b=b)
            return s.case([t], self.p, self.obs, True)
        self.assertTrue(check(9, 12)["straddles"])
        self.assertFalse(check(8, 9)["straddles"])
        self.assertFalse(check(9, 11)["robust"])
        self.assertTrue(check(0, 3)["robust"])
        self.assertFalse(check(0, 2)["robust"])
        rows = [check(3, 1), check(0, 3), check(1, 1)]
        scores = s.score(rows, "hour")
        self.assertEqual((scores["right"], scores["wrong"], scores["confirmed"]), (1, 1, 1))
        self.assertEqual(s.score([], "hour")["mae"], "")

    def test_at_nine_and_at_eight_knots(self):
        self.assertEqual(s.threshold(9, 9), ("neither", False))
        self.assertEqual(s.threshold(9, 10), ("smn", False))
        self.assertEqual(s.threshold(8*1.852/1.609344, 9), ("airport", False))
        self.assertEqual(s.threshold(9*1.852/1.609344, 9), ("airport", True))
        self.assertEqual(s.threshold(8, 10), ("smn", True))

    def test_public_counts_and_missing_denominators(self):
        def read(key):
            with (Path(__file__).parent/"summary"/("shared_" + key + ".csv")).open() as f:
                return list(csv.DictReader(f))
        obs, scores = read("observed"), read("scores")
        self.assertEqual((len(obs), len(scores)), (16, 80))
        for r in obs:
            methods = [x for x in scores if all(x[k] == r[k] for k in ("targets", "week", "clock"))]
            self.assertCountEqual((x["method"] for x in methods), s.METHODS)
            n = int(r["paired"])
            self.assertEqual(sum(int(r[k]) for k in ("airport_higher", "smn_higher", "ties")), n)
            self.assertLessEqual(int(r["robust_2"]), int(r["airport_by_2"])+int(r["smn_by_2"]))
            for x in methods:
                self.assertEqual(n, int(x["paired"]))
                self.assertEqual(x["mae"] == "", n == 0)
                self.assertLessEqual(int(x["confirmed"]), int(x["calls"]))
                if x["method"] == "shared":
                    self.assertEqual(x["mae"], r["mean_abs"])
                    self.assertEqual(int(x["forecast_tie"]), n)
        for r in read("diagnostics"):
            self.assertEqual(sum(int(r["minute_"+str(i)]) for i in range(6)), int(r["paired"]))
            self.assertEqual(int(r["airport_only_above_9"])+int(r["smn_only_above_9"]), int(r["straddles_9"]))
            self.assertLessEqual(int(r["robust_split_9"]), int(r["straddles_9"]))

    def test_chart_labels_match_both_directions_and_legend(self):
        svg = chart.build()
        self.assertEqual(svg, (chart.ROOT/"shared_cell.svg").read_text(encoding="utf-8"))
        root = list(ET.fromstring(svg))
        colors = {root[i+1].text: el.get("fill") for i, el in enumerate(root)
                  if el.get("width") == "14" and el.get("height") == "14"}
        bars = [(el.get("fill"), int(root[i+1].text)) for i, el in enumerate(root) if el.get("height") == "30"]
        expected = []
        for row in sorted(chart.read("observed"), key=lambda r: r["clock"], reverse=True):
            airport, smn = int(row["airport_by_2"]), int(row["smn_by_2"])
            expected.extend([(colors["SMN higher by 2+ mph"], smn),
                             (colors["Less than 2 mph apart"], int(row["paired"])-smn-airport),
                             (colors["Airport higher by 2+ mph"], airport)])
        self.assertEqual(bars, expected)


if __name__ == "__main__":
    unittest.main()
