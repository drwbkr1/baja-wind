"""Synthetic spells and checks on the published daily and five-date results."""
import csv
from fractions import Fraction
from hashlib import sha256
import unittest
from xml.etree import ElementTree

import spell_chart as chart
import spell_study as s


def rows(name):
    with (s.HERE/"summary"/(name+".csv")).open(encoding="utf-8") as source:
        return list(csv.DictReader(source))


class FirstSpell(unittest.TestCase):
    def test_day_boundary_never_joins_two_isolated_readings(self):
        flags = [False]*40
        flags[7] = flags[8] = True
        self.assertIsNone(s.onset(flags))
        flags[9] = flags[10] = flags[38] = flags[39] = True
        self.assertEqual(s.onset(flags), 8)
        self.assertEqual(s.onset(flags[-8:]), 6)
        self.assertEqual(s.onset([True]*8), 0)
        for invalid in ([True]*7, [True]*7+[None], [1]*8):
            with self.assertRaises(ValueError):
                s.onset(invalid)

    def test_timing_scores_use_same_date_and_keep_correct_absences(self):
        self.assertTrue(s.outcome(0, 0)["exact"])
        self.assertTrue(s.outcome(3, 4)["within_one"])
        self.assertFalse(s.outcome(3, 5)["within_one"])
        self.assertTrue(s.outcome(6, 8)["earlier_day"])
        self.assertTrue(s.outcome(14, 6)["later_day"])
        self.assertTrue(s.outcome(0, None)["false_call"])
        self.assertTrue(s.outcome(None, 0)["missed"])
        self.assertTrue(s.outcome(None, None)["clear"])

    def test_sampling_does_not_treat_missing_as_calm(self):
        def labels(f):
            return [s.reference({"nominal": 0, "forward": f}, clock) for clock in s.REFERENCES]

        self.assertEqual(labels(None), [True, None, None, None])
        self.assertEqual(labels(Fraction(3, 6)), [True, True, False, False])
        self.assertEqual(labels(Fraction(2, 6)), [True, True, True, False])
        self.assertEqual(labels(Fraction(0, 6)), [True]*4)
        self.assertTrue(all(v == 1 for v in s.sampling.reference(
            {s.sampling.ISSUES[0]+s.timedelta(minutes=m): 9 for m in range(-50, 51, 10)},
            s.sampling.ISSUES[0]).values()))

    def test_pairwise_changes_and_missing_denominators(self):
        def row(pred, revised, y):
            p = dict.fromkeys(s.METHODS, pred)
            p["both"] = revised
            return dict(predicted=p, observed={} if y == "gap" else {"nominal": y}, mean_mph=9)

        group = [row(0, 4, 0), row(3, 0, 0), row(None, 3, None), row(0, None, "gap")]
        stats, c = s.summarize(group, "nominal")
        self.assertEqual((c["possible"], c["n"], c["hidden"], c["hidden_matched"]), (4, 3, 3, 2))
        self.assertEqual((c["within_one_gained"], c["within_one_lost"]), (1, 1))
        self.assertEqual((c["false_call_gained"], c["false_call_lost"]), (1, 0))
        self.assertEqual(len(stats), 6)

    def test_overlapping_totals_can_involve_different_dates(self):
        def sample(k, obs):
            return dict(station=k, first_utc="test", panel="six", days=1, predicted={"raw": 1},
                        observed=dict(zip(s.REFERENCES, obs)))
        records = [sample("A", [0, 0, 0, 0]), sample("B", [1, 1, None, 1]),
                   sample("C", [None, None, 2, None]), sample("D", [0])]
        self.assertEqual(s.overlap({"cases": records}),
                         dict(matched=3, each=[2, 2, 2], all_three=1, any_clock=3))

    def test_public_counts_cover_all_cases(self):
        data = rows("spells")
        self.assertEqual(len(data), 156)
        key = ("days", "panel", "reference", "subset")
        indexed = {tuple(r[k] for k in key)+(r["method"],): r for r in data}
        self.assertEqual(len(indexed), len(data))
        for r in data:
            vals = {k: int(v) for k, v in r.items() if k not in (*key, "method")}
            v = vals.__getitem__
            self.assertGreaterEqual(min(vals.values()), 0)
            self.assertGreaterEqual(v("possible"), v("n"))
            self.assertEqual(v("observed")+v("false_call")+v("clear"), v("n"))
            self.assertEqual(v("predicted"), v("both")+v("false_call"))
            self.assertEqual(v("observed"), v("both")+v("missed"))
            self.assertEqual(v("both"), v("earlier_day")+v("same_day")+v("later_day"))
            self.assertTrue(v("exact") <= v("within_one") <= v("same_day"))
            if r["reference"] != "nominal":
                matched = indexed[r["days"], r["panel"], "matched_nominal", "all", r["method"]]
                self.assertEqual(matched["n"], r["n"])
                self.assertEqual(matched["predicted"], r["predicted"])
            if r["subset"] == "all" and r["panel"] == "six" and r["reference"] == "nominal":
                for groups in (("north", "south"), ("2026-11-09", "2026-11-16", "2026-11-23")):
                    for k, total in vals.items():
                        self.assertEqual(total, sum(int(indexed[r["days"], "six", "nominal", g, r["method"]][k])
                                                    for g in groups))
        changes = rows("spell_changes")
        self.assertEqual(len(changes), 26)
        for c in changes:
            group = tuple(c[k] for k in key)
            for metric in ("false_call", "within_one"):
                a, b = [int(indexed[(*group, m)][metric]) for m in ("direction", "both")]
                self.assertEqual(b-a, int(c[metric+"_gained"])-int(c[metric+"_lost"]))

    def test_design_and_figure(self):
        plan = (s.HERE/"spell_design.md").read_text(encoding="utf-8")
        self.assertEqual(sha256(plan.encode()).hexdigest(), s.DESIGN)
        self.assertEqual(chart.build(), (chart.ROOT/"spells.svg").read_text(encoding="utf-8"))
        self.assertEqual(ElementTree.fromstring(chart.build()).get("role"), "img")
        with self.assertRaises(ValueError):
            chart.counts(dict(rows("spells")[0], n=42))
