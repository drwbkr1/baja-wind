"""Offline station move examples and reconciliation of published summaries."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import move_chart
import move_study as study


def example(usual=-1, forecast=3, observed=2, common=(8, 8, 8)):
    return dict(predictions={"station_hour": usual, "land": forecast},
                observed=observed, common=common)


def pair():
    base = dict(init="week", start="day", a="A", b="B", km=75, common=[7, 8, 6])
    grid = dict(base, measured=1, predictions=dict(land=2, nearest=3, station_hour=-1,
                                                  land_offset=1, nearest_offset=4))
    terrain = dict(base, observed_gap=1, predicted_gap=dict(raw=2, station_hour=-1, offset=1,
                                                           direction=1.5, both=0.5))
    return grid, terrain


class StudyTests(unittest.TestCase):
    def test_sign_for_both_endpoints_and_origins(self):
        for flip in (-1, 1):
            row = example(-flip, 4*flip, 3*flip)
            here = study.score([row], "favorite", "land", 2)
            other = study.score([row], "other", "land", 2)
            self.assertEqual((here["helped"], here["net_mph"], here["net_after_cost_mph"]), (1, 3, 2))
            self.assertEqual((other["moves"], other["missed"], other["excess_mph"]), (0, 0, 0))
            back = study.score([row], "other", "switch", 2)
            self.assertEqual((back["hurt"], back["net_mph"], back["excess_mph"]), (1, -3, 3))

    def test_crossing_margin_and_opportunity_cost(self):
        rows = [example(), example(observed=-5), example(forecast=2), example(observed=0)]
        out = study.score(rows, "favorite", "land", 2)
        self.assertEqual([out[k] for k in ("moves", "helped", "hurt", "missed", "tied")], [3, 1, 1, 1, 1])
        self.assertEqual([out[k] for k in ("gain_mph", "loss_mph", "net_mph", "excess_mph",
                                          "net_after_cost_mph")], [.5, 1.25, -.75, 1.75, -1.5])
        self.assertEqual(study.score(rows, "favorite", "land", 1)["moves"], 4)

    def test_coverage_and_zero_observations(self):
        rows = [example(usual=0), example(common=(8, 5, 8), observed=None), example(common=(8, 6, 7))]
        scored = study.score(rows, "favorite", "stay", 0)
        self.assertEqual([scored[k] for k in ("n", "missing", "no_order", "missed")], [1, 1, 1, 1])
        complete = study.score(rows, "favorite", "stay", 0, 8)
        self.assertEqual((complete["n"], complete["missing"], complete["net_mph"]), (0, 2, ""))
        for x in (None, float("inf"), float("nan"), True):
            with self.assertRaises(ValueError):
                study.gap(x)

    def test_ties_and_zero_margin(self):
        self.assertEqual(study.gap(1e-9), 1e-9)
        self.assertEqual(study.gap(-1e-10), 0)
        grid, terrain = pair()
        grid["predictions"]["nearest"] = 1e-11
        grid["measured"] = terrain["observed_gap"] = -1e-12
        rows = list(study.join([grid], [terrain]))
        self.assertEqual(study.score(rows, "favorite", "nearest", 0)["moves"], 0)
        self.assertEqual(study.score(rows, "favorite", "land", 0)["tied"], 1)
        self.assertEqual(study.score(rows, "other", "station_hour", 0)["moves"], 1)

    def test_unmatched_and_malformed_replays(self):
        grid, terrain = pair()
        for change in (dict(init="other"), dict(a="B", b="A"), dict(km=80), dict(start="late"),
                       dict(common=[8]*3), dict(observed_gap=None),
                       dict(predicted_gap=dict(terrain["predicted_gap"], raw=3))):
            with self.assertRaises(ValueError):
                list(study.join([grid], [dict(terrain, **change)]))
        with self.assertRaises(ValueError):
            list(study.join([grid, grid], [terrain, terrain]))
        with self.assertRaises(ValueError):
            list(study.join([grid], []))
        for bad in ([8, 8], [8, 9, 8], [8, 8, 5]):
            with self.assertRaises(ValueError):
                list(study.join([dict(grid, common=bad)], [dict(terrain, common=bad)]))

    def test_report_and_design_integrity(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            path.write_bytes(b"{}")
            self.assertEqual(study.frozen(path, study.sha256(b"{}").hexdigest()), {})
            with self.assertRaises(ValueError):
                study.frozen(path, "wrong")
        design = Path(__file__).with_name("move_design.md").read_text(encoding="utf-8")
        self.assertEqual(study.sha256(design.encode()).hexdigest(), study.DESIGN)


class PublicChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (move_chart.SUMMARY / "move_study.csv").open(encoding="utf-8", newline="") as handle:
            cls.rows = list(csv.DictReader(handle))

    def test_accounting(self):
        by_key = {(r["group"], r["origin"], r["margin_mph"], r["method"]): r for r in self.rows}
        self.assertEqual(len(by_key), len(self.rows))
        self.assertEqual(len(by_key), 9 * 2 * 5 * 9)
        for (group, origin, margin, method), row in by_key.items():
            stay = by_key[group, origin, margin, "stay"]
            n, moves = int(row["n"]), int(row["moves"])
            self.assertEqual(n, int(stay["n"]))
            self.assertEqual(n + int(row["no_order"]) + int(row["missing"]), int(row["possible"]))
            self.assertEqual(moves, sum(int(row[k]) for k in ("helped", "hurt", "tied")))
            self.assertEqual(int(row["helped"]) + int(row["missed"]), int(stay["missed"]))
            net = float(row["net_mph"])
            self.assertAlmostEqual(net, float(row["gain_mph"]) - float(row["loss_mph"]), delta=.00016)
            self.assertAlmostEqual(net + float(row["excess_mph"]), float(stay["excess_mph"]), delta=.00016)
            self.assertAlmostEqual(net - moves/n, float(row["net_after_cost_mph"]), delta=.00011)
            self.assertLessEqual(moves, int(by_key[group, origin, "0", method]["moves"]))

    def test_figure(self):
        svg = (move_chart.SUMMARY / "move_study.svg").read_text(encoding="utf-8")
        self.assertEqual(move_chart.build(), svg)
        self.assertIn('role="img"', svg)
        with self.assertRaises(ValueError):
            move_chart.select(self.rows * 2)
        with self.assertRaises(ValueError):
            move_chart.select([])


if __name__ == "__main__":
    unittest.main()
