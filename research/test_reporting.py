"""Synthetic report cases and aggregate consistency. No private data or network."""
import csv
from datetime import timedelta
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

import reporting as r
import reporting_chart as chart

SUMMARY = Path(__file__).with_name("summary")


def read(name):
    with (SUMMARY/(name + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


class WindGroup(unittest.TestCase):
    t = r.START + timedelta(hours=16, minutes=40)

    def test_calm_correction_variable_and_north(self):
        self.assertEqual(r.decode("COR MMLP 091640Z 00000KT", self.t), ((0, 0, None), True))
        self.assertEqual(r.decode("MMLP 091640Z VRB02KT", self.t), ((2, None, None), False))
        self.assertEqual(r.decode("METAR MMLP 091640Z AUTO 36011G25KT 10SM", self.t),
                         ((11, 360, 25), False))
        self.assertEqual(r.decode("MMLP 091640Z 01007KT RMK 18015KT", self.t)[0], (7, 10, None))

    def test_no_fallback_to_remarks_or_malformed_fields(self):
        for text in ["MMLT 091640Z 12003KT", "MMLP 091641Z 12003KT", "MMLP 081640Z 12003KT",
                     "MMLP 091640Z RMK 18006KT", "MMLP 091640Z 09005MPS", "MMLP 091640Z 00004KT",
                     "MMLP 091640Z 10000KT", "MMLP 091640Z 27012G09KT", "MMLP 091640Z 12106KT"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                r.decode(text, self.t)

    def test_seconds_missing_conflict_and_changed_download(self):
        header = "station,valid,sknt,drct,gust,metar\n"
        good = "MMLP,2026-11-09 16:40,8,330,M,MMLP 091640Z 33008KT\n"
        old = {self.t: {(8*1.852, 330, None)}}

        def check(rows, original=old):
            return r.audit((header+rows).encode(), original)

        self.assertEqual(check(good*2)[0], {self.t: 8})
        self.assertEqual(check("")[1], {self.t: "missing"})
        self.assertEqual(check(good, {})[1], {self.t: "extra"})
        self.assertEqual(check(good, {self.t: {(0., 0, None)}})[1], {self.t: "mismatch"})
        self.assertEqual(check(good.replace(",8,", ",M,"))[1], {self.t: "mismatch"})
        self.assertEqual(check(good+good.replace("08KT", "07KT"))[1], {self.t: "conflict"})
        self.assertEqual(check(good.replace("08KT", "08MPS"))[1], {self.t: "undecodable"})
        with self.assertRaises(ValueError):
            check(good.replace("16:40", "16:40:40"))
        with self.assertRaises(ValueError):
            check(good.replace("11-09", "11-30"))


class ConditionalRanges(unittest.TestCase):
    def test_calm_and_whole_knots(self):
        self.assertEqual(r.airport_range(0, "half"), (0, r.KNOT/2))
        self.assertEqual(r.airport_range(0, "code"), (0, r.KNOT))
        self.assertEqual(r.airport_range(1, "code"), (r.KNOT, 1.5*r.KNOT))
        self.assertEqual(r.airport_range(8, "code"), (7.5*r.KNOT, 8.5*r.KNOT))
        with self.assertRaises(ValueError):
            r.airport_range(1.5, "code")

    def test_speed_cutoff_orientation_and_smaller_station_step(self):
        row = dict(knots=8, marks={0: dict(mph=14.4/r.study.KMH)})
        _, cuts = r.reading(row, "code", 0)
        self.assertEqual(cuts, (1, 0, 1))
        _, both = r.reading(row, "both_steps", 0)
        self.assertEqual(both, (1, -1, 1))
        self.assertEqual(r.split(9, 10), -1)
        self.assertEqual(r.split(10, 9), 1)
        self.assertEqual(r.split(9, 9), 0)
        row["marks"][0]["mph"] = 0
        gap, _ = r.reading(row, "both_steps", 0)
        self.assertEqual(gap.high, 8.5*r.KNOT)

    def test_joint_clock_cannot_retain_opposite_directions(self):
        shifts = {n: {0: (r.Gap(k, k-1, k+1), (v, v, v), {})}
                  for n, k, v in [(-10, 4, 1), (0, 3, 1), (10, -3, -1)]}
        self.assertEqual(r.joint(shifts), dict(paired=1, order_kept=0, kept_2=0, kept_9=0))
        shifts[10] = shifts[0]
        self.assertEqual(r.joint(shifts), dict(paired=1, order_kept=1, kept_2=1, kept_9=1))

    def test_loss_extrema_need_a_common_report_and_interior_points(self):
        g = r.Gap(1, 0, 4)
        self.assertEqual(r.errors(g, 3), r.Gap(2, 0, 3))
        self.assertEqual(r.errors(g, 3, 3), r.Gap(0, 0, 0))
        self.assertEqual(r.errors(g, 3, 2), r.Gap(1, -1, 1))
        self.assertEqual(r.errors(g, 1, 5), r.Gap(-4, -4, 2))
        with self.assertRaises(ValueError):
            r.Gap(1, 2, 4)
        with self.assertRaises(ValueError):
            r.errors(g, float("nan"))

    def test_window_keeps_forecasts_even_when_observations_are_missing(self):
        tt = [r.START + timedelta(days=d, hours=h) for d in range(3) for h in range(16, 24)]
        p = {t: {k: 24 if i == 0 else 0 for k in r.study.METHODS} for i, t in enumerate(tt)}
        hours = {t: (r.Gap(3, 2, 4) if i < 8 else r.Gap(0, -1, 1), None, p[t])
                 for i, t in enumerate(tt) if i >= 2}
        [(g, _, guesses)] = r.pool(hours, p)
        self.assertEqual(g, r.Gap(1, 0, 2))
        self.assertEqual(guesses["hour"], 1)
        del hours[tt[2]]
        self.assertEqual(r.pool(hours, p), [])


class PublicComparison(unittest.TestCase):
    def test_figure_preserves_both_thresholds_and_denominators(self):
        svg = chart.build()
        self.assertEqual(svg, (SUMMARY/"reporting.svg").read_text(encoding="utf-8"))
        tags = list(ET.fromstring(svg))
        bars = [(float(t.get("width")), int(tags[i+1].text)) for i, t in enumerate(tags)
                if t.get("height") == "20" and t.get("fill") != "#e0e7e2"]
        n, rows = chart.counts()
        self.assertEqual((n, [r[1:] for r in rows]), (149, [(77, 48), (48, 30), (46, 28), (34, 19)]))
        self.assertEqual(bars, [(round(v*184/n, 3), v) for _, x, y in rows for v in (x, y)])

    def test_point_estimates_reproduce_the_preceding_study(self):
        ref = {(r["clock"], r["targets"], r["method"]): r for r in read("shared_scores") if r["week"] == "all"}
        rows = read("reporting_errors")
        self.assertEqual(len(rows), 240)
        for item in rows:
            if item["subset"] == "all":
                original = ref[item["clock"], item["targets"], item["method"]]
                self.assertEqual(original["paired"], item["n"])
                if int(item["n"]):
                    self.assertAlmostEqual(float(item["mae"]), float(original["mae"]), delta=.000051)
            for name in ("mae", "difference"):
                if not int(item["n"]):
                    self.assertEqual(item[name+ "_low"] + item[name] + item[name+"_high"], "")
                    continue
                lo, v, hi = (float(item[name+s]) for s in ("_low", "", "_high"))
                self.assertLessEqual(lo, v)
                self.assertLessEqual(v, hi)
                if item["mode"] == "reported" or (name == "difference" and item["method"] == item["reference"]):
                    self.assertEqual(lo, hi)

    def test_counts_and_joint_denominators(self):
        rows = read("reporting_observations")
        self.assertEqual(len(rows), 40)
        for row in rows:
            self.assertTrue(0 <= int(row["kept_2"]) <= int(row["gap_2"]) <= int(row["possible_2"]) <= int(row["n"]))
            if row["targets"] == "1":
                self.assertTrue(0 <= int(row["kept_9"]) <= int(row["split_9"]) <= int(row["possible_9"]) <= int(row["n"]))
        for joint in read("reporting_joint"):
            subset = [x for x in rows if x["subset"] == "common" and x["targets"] == "1" and
                      all(x[k] == joint[k] for k in ("clock", "mode"))]
            self.assertCountEqual([x["shift_min"] for x in subset], ["-10", "0", "10"])
            for x in subset:
                self.assertEqual(joint["paired"], x["n"])
                for key in ("order_kept", "kept_2", "kept_9"):
                    self.assertLessEqual(int(joint[key]), int(x[key]))


if __name__ == "__main__":
    unittest.main()
