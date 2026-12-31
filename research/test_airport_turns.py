"""Offline checks on clock alignment, forecast isolation and grouped wind outcomes."""
from collections import Counter
import csv
from datetime import datetime, timedelta
import unittest
from xml.etree import ElementTree

import airport_turns as study
import airport_turns_chart as chart


def read(name):
    with (chart.ROOT / f"airport_{name}.csv").open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


class AirportTurns(unittest.TestCase):
    def test_design_and_clocks(self):
        study.design()
        last = lambda init, region: list(study.clock.targets(init, region))[-1][-1]
        self.assertEqual(last(study.TEST[0], "north"), datetime(2026, 11, 15))
        self.assertEqual(last(study.TEST[0], "south"), datetime(2026, 11, 14, 23))
        self.assertEqual(last(study.TRAIN[0], "north"), datetime(2026, 10, 10, 23))

    def test_minutes_across_midnight_and_no_fallback(self):
        t = datetime(2026, 11, 15)
        def select(*rows):
            reports = [(t+timedelta(minutes=i), v, 200, None) for i, v in rows]
            return study.observed(dict(utc=t.isoformat(), init="test", day=5), study.index(reports))
        a = select((-20, 0), (-20, 0), (21, 1.852))
        b = select((-15, 3*1.852))
        self.assertEqual(a["minutes"], -20)
        self.assertEqual(a["observed"], 0)
        self.assertEqual(select((21, 0))["reason"], "outside")
        self.assertEqual(select((1, None), (2, 0))["reason"], "missing_speed")
        self.assertEqual(select((1, 0), (-1, 0))["reason"], "equidistant")
        self.assertEqual(select((0, 0), (0, 1.852))["reason"], "conflict")
        with self.assertRaises(ValueError):
            select((0, 1.5*1.852))
        self.assertIsNone(study.observed_gap(a, b, 4))
        gap = study.observed_gap(a, b, 5)
        self.assertEqual(study.large(gap["actual"]), -1)
        self.assertEqual(gap["robust"], 0)
        c = select((-20, 4*1.852))
        self.assertEqual(study.observed_gap(c, a, 0)["robust"], 1)
        self.assertIsNone(study.observed_gap(a, select((0, None)), 20))

    def test_history_requires_both_signs_and_separate_weeks(self):
        rows = [dict(init=i%3, actual=2 if i<10 else -2 if i<20 else 0, calm=0) for i in range(80)]
        self.assertEqual(study.history(rows)["two_sided"], 1)
        self.assertEqual(study.history(rows)["usual"], "")
        self.assertEqual(study.history(rows)["home"], "")
        self.assertEqual(study.history(rows[:-1])["two_sided"], 0)
        for r in rows[:10]:
            r.update(init=1, calm=-1)
        self.assertEqual(study.history(rows)["two_sided"], 0)
        self.assertEqual(study.history(rows)["home"], "B")

    def test_future_labels_and_missing_training_cannot_enter_fit(self):
        with self.assertRaises(ValueError):
            study.fit([dict(init="2026-11-09")])
        with self.assertRaises(ValueError):
            study.predict(dict(observed=None, init="2026-11-09"), {})
        with self.assertRaises(ValueError):
            study.predict(dict(init="2026-10-05"), {})

    def test_side_recall_penalizes_abstention(self):
        group = [dict(init="w", day=1, utc=i, actual=d, robust=d//3 if abs(d)==3 else 0)
                 for i, d in enumerate((3, -3, -2, 1))]
        hourly = {i: {"raw": v} for i, v in enumerate((2, -2, 2, 0))}
        score = study.score(group, hourly, "A", "raw")
        self.assertEqual((score["a_hits"], score["b_hits"], score["opposite"]), (1, 1, 1))
        self.assertEqual(score["balanced_recall"], .75)
        self.assertEqual(score["both_days"], 1)
        self.assertEqual(score["a_false"], 1)
        self.assertEqual(study.score(group[:1], hourly, "A", "raw")["balanced_recall"], "")
        self.assertEqual(study.score([], {}, "", "usual")["gap_mae_mph"], "")

    def test_forecasts_use_all_hours_and_home_orientation(self):
        pairs = []
        for init in study.TEST:
            for i in range(40):
                base = dict(init=init.date().isoformat(), utc=str((init, i)))
                pairs.append((dict(base, pred=dict.fromkeys(study.METHODS[2:], 9 if i<5 else 10)),
                              dict(base, pred=dict.fromkeys(study.METHODS[2:], 10))))
        for home, expected in (("A", -5), ("B", 5), ("", None)):
            _, plans = study.forecasts_for_pair(pairs, dict(home=home))
            self.assertEqual(len(plans), 3 if home else 0)
            for methods in plans.values():
                self.assertEqual(methods["raw"], dict(predicted_gain=expected, move=int(expected>=5)))
                self.assertFalse(methods["usual"]["move"])
        with self.assertRaises(ValueError):
            study.forecasts_for_pair(pairs[1:], dict(home="B"))

    def test_missing_hour_is_not_a_tie(self):
        group = [dict(calm=-1)]*5 + [dict(calm=0)]*35
        self.assertEqual(study.outcome(group, "A")["result"], "supported")
        self.assertEqual(study.outcome(group[:-1], "A")["result"], "unresolved")
        self.assertEqual(study.outcome(group[1:], "A")["result"], "unresolved")
        self.assertEqual(study.outcome(group, "B")["result"], "below")
        self.assertEqual(study.outcome([], "B")["low"], -40)


class PublicTables(unittest.TestCase):
    def test_figure_and_support(self):
        history, rows = read("history"), read("turns")
        self.assertEqual(sum(int(r["two_sided"]) for r in history), 3)
        self.assertFalse(any(r["a_screen"] == r["b_screen"] == "1" for r in history))
        data = chart.series(rows, history)
        self.assertEqual(data["raw"], (40, 41, 85))
        self.assertEqual(data["offset"], (32, 91, 80))
        with self.assertRaises(ValueError):
            chart.series(rows[1:], history)
        self.assertEqual(chart.render(), (chart.ROOT / "airport_turns.svg").read_text(encoding="utf8"))
        ElementTree.fromstring(chart.render())

    def test_weeks_recombine_and_sensitivity_never_changes_calls(self):
        scores, moves = read("turns"), read("moves")
        self.assertEqual((len(scores), len(moves)), (168, 252))
        for r in scores:
            if r["issue"] != "all" or r["minutes"] != "5":
                continue
            weeks = [s for s in scores if s["issue"] != "all" and
                     all(r[k] == s[k] for k in ("a", "b", "method"))]
            self.assertEqual(len(weeks), 3)
            for k in list(r)[5:]:
                if k not in ("gap_mae_mph", "balanced_recall"):
                    self.assertEqual(int(r[k]), sum(int(s[k]) for s in weeks))
        outcomes = Counter()
        for m in moves:
            if m["minutes"] != "5":
                continue
            tests = [r for r in moves if all(m[k] == r[k] for k in ("a", "b", "issue", "method"))]
            self.assertEqual({r["minutes"] for r in tests}, {"0", "5", "10"})
            self.assertEqual(len({(r["move"], r["predicted_gain"], r["home"]) for r in tests}), 1)
            self.assertEqual(int(m["high"])-int(m["low"]), 2*(40-int(m["matched"])))
            if m["method"] == "raw":
                outcomes[m["result"]] += 1
        self.assertEqual(outcomes, {"below": 3, "unresolved": 9})
