import csv
from hashlib import sha256
from pathlib import Path
import unittest

import overnight_study as o


class OvernightTests(unittest.TestCase):
    def test_dms_and_permission(self):
        site = dict(id="a", lat=25., lon=-110., precision="area", kind="dispersed",
                    forecast_point="rounded", review="check_local")
        r = dict(id="a", original=[25., -110.], north=[25, 0, 1], west=[110, 0, 20],
                 forecast_point="rounded")
        s = o.position(r, site)
        self.assertAlmostEqual(s["lon"], -110-20/3600)
        self.assertEqual(o.weather_point(s), (25., -110.01))
        self.assertEqual(o.weather_point(site), (25., -110.))
        for edit in [dict(forecast_point=""), dict(west=[110, 1, 0]), dict(north=[25, 0, 60]),
                     dict(north=[25, -1, 0]), dict(original=[25., -111.]), dict(id="b")]:
            with self.assertRaises(ValueError):
                o.position(dict(r, **edit), site)
        for edit in [dict(forecast_point=""), dict(review="hold"), dict(precision="site")]:
            with self.assertRaises(ValueError):
                o.position(r, dict(site, **edit))

    def test_paired_queries_preserve_controls_and_cell_identity(self):
        at = dict(id="a", lat=25., lon=-110.)
        stops = {1: dict(at, lon=-110.009), 2: dict(at, lon=-110.011)}
        wind = dict(lat=25., lon=-110., speed=[4])
        other = dict(wind, lon=-110.1)
        targets = {0: (25., -110.), 1: (25., -110.01)}
        def match(reply):
            return o.compare_controls({"a": at}, stops, targets, {"a": wind}, reply)
        self.assertEqual(match({0: wind, 1: wind}), {1: wind, 2: wind})
        self.assertEqual(match({0: wind, 1: other}), {1: other, 2: other})
        for bad in [{0: other, 1: other}, {0: wind, 1: dict(wind, speed=[5])},
                    {1: other, 0: wind}, {0: wind}]:
            with self.assertRaises(ValueError):
                match(bad)

    def test_deduplicate_repeated_stops_and_keep_watch(self):
        a = dict(id="a", dates=["d"], kind="move", target="b", available=["b", "c"], qualified=["b", "c"])
        b = dict(a, target="c", qualified=["c", "b"])
        switched = o.comparison(a, b, "b")
        self.assertTrue(switched["switched"] and switched["order"] and not switched["action"])
        c = dict(a, kind="watch", target="a", available=[], qualified=[])
        watch = o.comparison(a, c, "b")
        self.assertTrue(watch["action"] and watch["options"] and not watch["switched"])
        with self.assertRaises(ValueError):
            o.comparison(a, b, "elsewhere")
        cases = [dict(mode="land", init="t", area="b", tests={"both": {"a": x}}) for x in [switched, watch]]
        result = o.summary(cases, "land", "both")
        self.assertEqual([result[k] for k in ("decision", "unique_changed", "changed_areas")], [2, 1, 1])

    def test_public_results(self):
        spec = Path(__file__).with_name("overnight_design.md").read_text(encoding="utf-8")
        self.assertEqual(sha256(spec.encode()).hexdigest(), o.DESIGN)
        def rows(key):
            with (o.trip_trial.SUMMARY/("overnight_"+key+".csv")).open(encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))
        scores, openings = rows("scores"), rows("openings")
        self.assertEqual([r["mode"] for r in scores], list(o.grid.MODES))
        self.assertEqual([(r["mode"], r["scenario"]) for r in openings],
                         [(m, s) for m in o.grid.MODES for s in o.SCENARIOS])
        for row in scores:
            self.assertEqual(int(row["cases"]), int(row["reports"])*len(o.grid.ISSUES))
            self.assertEqual(int(row["query_cases"]), int(row["query_reports"])*len(o.grid.ISSUES))
            self.assertLessEqual(int(row["point_cases"]), int(row["query_cases"]))
            self.assertLessEqual(int(row["hourly_cases"]), int(row["point_cases"]))
            for r in openings:
                if r["mode"] != row["mode"]:
                    continue
                self.assertEqual(int(r["comparisons"]), int(row["cases"])*27)
                self.assertEqual(int(r["unique_openings"]), len(o.grid.ISSUES)*27)
                self.assertEqual(int(r["action"])+int(r["switched"]), int(r["decision"]))
                self.assertLessEqual(int(r["unique_changed"]), int(r["decision"]))
                self.assertLessEqual(int(r["unique_changed"]), int(r["unique_exposed"]))
                self.assertLessEqual(int(r["unique_exposed"]), int(r["exposed"]))
                self.assertLessEqual(int(r["exposed"]), int(r["comparisons"]))
