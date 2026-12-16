"""Small fixtures and consistency checks, without a station archive or network."""
import csv
from datetime import timedelta
import unittest
from unittest.mock import patch

import loreto as r
import loreto_chart as chart


def read(key):
    with (chart.ROOT/("loreto_"+key+".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Loreto(unittest.TestCase):
    t = r.TARGETS[0]

    def test_delayed_report_retains_station_and_minute_checks(self):
        text = "METAR MMLT 091600Z RTD 32011KT"
        self.assertEqual(r.reporting.decode(text, self.t, r.AIR), ((11, 320, None), False))
        with self.assertRaises(ValueError):
            r.reporting.decode(text, self.t)
        with self.assertRaises(ValueError):
            r.reporting.decode(text, self.t+timedelta(minutes=1), r.AIR)

    def test_match_by_time_before_speed_and_availability(self):
        a = self.t - timedelta(minutes=5)
        m = self.t - timedelta(minutes=10)
        index = {self.t: {-5: {(0, 0, None)}}}
        stations = {r.SYN: {self.t: {"speed": 2}}, r.BAY: {m: {"speed": 0}}}
        with patch.object(r, "TARGETS", (self.t,)):
            rows = r.match(index, stations, {a: 0}, {a})
            self.assertIsNone(rows[self.t]["syn"])
            self.assertEqual(rows[self.t]["bay"]["speed"], 0)
            self.assertEqual(r.subset(rows,"scheduled"), rows)
            for clock in ("exact", "no_halfway", "no_delay"):
                self.assertFalse(r.subset(rows,clock))
            with self.assertRaises(ValueError):
                r.match(index, stations, {a: 1}, set())

    def test_triple_and_common_membership(self):
        t, u = r.TARGETS[:2]
        row = dict(knots=2, syn=dict(speed=1), bay=dict(speed=5))
        test = {t:dict(report=dict(reason="matched", minutes=5, a=0, b=2)),
                u:dict(report=dict(reason="outside"))}
        rows = {t:row, u:dict(row, bay=None)}
        p = r.paired(rows, test, "scheduled")
        self.assertEqual(set(p["loreto"]), {t,u})
        for k in ("triple_esma","triple_ema","ema_minus_esma","common_loreto","common_paz"):
            self.assertEqual(set(p[k]), {t})
        self.assertFalse(r.paired(rows, test, "exact")["common_loreto"])
        self.assertAlmostEqual(p["triple_esma"][t][0].center-p["triple_ema"][t][0].center,
                               p["ema_minus_esma"][t][0].center)

    def test_equal_days_all_predictions_and_no_incomplete_window(self):
        times = r.TARGETS[:24]
        samples = {t: (r.reporting.Gap(*([float(i//8)]*3)), False)
                   for i,t in enumerate(times) if i >= 2}
        pred = {t:dict.fromkeys(r.METHODS, i) for i,t in enumerate(times)}
        [(gap, _, estimates)] = r.windows(samples, pred, r.study.TEST)
        self.assertAlmostEqual(gap.center, 1)
        self.assertAlmostEqual(estimates["hour"], 11.5)
        del samples[times[2]]
        self.assertEqual(r.windows(samples, pred, r.study.TEST), [])
        self.assertEqual(r.score([], "hour")["mae"], "")

    def test_followup_matches_minutes_and_preserves_missing_gusts(self):
        t, u = r.TARGETS[:2]

        def obs(t, speed, seconds, gust=None):
            return dict(valid=t.replace(second=seconds).isoformat(), speed=speed, gust=gust)

        syn = {t:obs(t, 1, 4, 2), u:obs(u, 1, 3)}
        bay = {t:obs(t, 3, 0), u:obs(u, 1, 0)}
        rows = {t:dict(mark=t.isoformat(), syn=syn[t], bay=bay[t], knots=1)}
        small, all_times = r.station_check({r.SYN:syn, r.BAY:bay}, rows)
        self.assertEqual(small["airport_between"],1)
        self.assertEqual(all_times["airport_between"],"")
        self.assertEqual(all_times["ties"],1)
        self.assertEqual(all_times["syn_gusts"],1)
        self.assertEqual(all_times["bay_above_syn_gust"],1)
        self.assertEqual(all_times["min_seconds"],3)
        self.assertEqual(all_times["max_seconds"],4)

    def test_public_denominators_and_weighted_error_chart(self):
        coverage = read("coverage")
        gaps = read("gaps")
        errors = read("errors")
        self.assertEqual(len(errors),len(coverage)*30)
        self.assertEqual(len(gaps),len(coverage)*12)
        for row in gaps:
            self.assertEqual(int(row["n"]),sum(int(row[k]) for k in ("positive","negative","ties")))
        for row in errors:
            n = int(row["n"])
            self.assertEqual(n,sum(int(row[k]) for k in ("right","reversed","either_tied")))
            self.assertEqual(bool(n),bool(row["mae"]))
            for k in ("difference","mae"):
                if n:
                    self.assertLessEqual(float(row[k+"_low"]),float(row[k]))
                    self.assertLessEqual(float(row[k]),float(row[k+"_high"]))
        weeks = chart.series()
        self.assertEqual([x[1] for x in weeks],[9,48,47,104])
        self.assertEqual(int(read("check")[0]["n"]),weeks[-1][1])
        for i in (2,3):
            self.assertAlmostEqual(sum(w[1]*w[i] for w in weeks[:-1])/weeks[-1][1],
                                   weeks[-1][i],delta=1e-6)
        self.assertLess(weeks[-1][2],0)
        self.assertGreater(weeks[-1][3],0)
        self.assertEqual((chart.ROOT/"loreto.svg").read_text(encoding="utf-8"),chart.figure())
