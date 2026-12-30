"""In-memory station files, fake clocks and synthetic winds. Never open the field archive."""
import csv
from datetime import timedelta
import json
import sqlite3
import unittest
from unittest.mock import patch

import benchmark
import collect as c
import fit_chart
import fit_coverage as fit
import prospective as p

H = timedelta(hours=1)
DAY = 24 * H
T = p.FIRST
K = "LA_PAZ"


class PublicFigure(unittest.TestCase):
    def test_snapshot_rebuild_and_counts(self):
        folder = fit_chart.SUMMARY
        with (folder/"fit_hours.csv").open(encoding="utf8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(fit_chart.draw(rows), (folder/"fit_hours.svg").read_text(encoding="utf8"))
        self.assertEqual(sum(int(r["matched"]) for r in rows), 420)
        for r in rows:
            self.assertEqual(int(r["margin"]), int(r["matched"])+int(r["remaining"])-20)
            self.assertEqual(sum(int(r[name]) for name in fit.REASONS), 28)
        with self.assertRaises(ValueError):
            fit_chart.draw(rows[:-1])
        with self.assertRaises(ValueError):
            fit_chart.draw(rows + rows[:1])


class FitCoverage(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(c.SCHEMA + c.AUDIT_SCHEMA)
        self.xy = dict(zip(p.SECTORS, [(32.,-115.), (30.,-115.), (30.,-114.),
                                      (24.,-112.), (24.,-111.3), (24.,-110.8)]))
        self.panel = {k:dict(lat=x, lon=y, name=k, state="Demo") for k,(x,y) in self.xy.items()}
        c.record(self.db, "panel", b"synthetic", "fixture", T-DAY, self.panel)
        frozen = patch.multiple(p, STATIONS=p.digest(self.xy), CELLS=p.digest(self.xy))
        frozen.start()
        self.addCleanup(frozen.stop)

    def issue(self, init=T, delay=7, shift=0):
        cells = []
        for i, (x,y) in enumerate(self.xy.values()):
            series = {f:[v]*168 for f,v in zip(c.FIELDS,[12,20,26])}
            series["time"] = [(init+h*H).isoformat(timespec="minutes") for h in range(168)]
            cells.append(dict(location_id=i, latitude=x+shift, longitude=y, utc_offset_seconds=0,
                              hourly=series, hourly_units=dict(zip(c.FIELDS, ["km/h","°","km/h"]))))
        with patch.object(c, "fetch", return_value=json.dumps(cells).encode()), \
             patch.object(c, "now", return_value=init+delay*H):
            c.save_run(self.db, init, self.panel)

    def reports(self, receipt, samples):
        x, y = self.xy[K]
        data = ["0","1","name,"+K,"state,Demo","4",f"lat,{x}",f"lon,{y}","7","8",
                "id,fecha utc,rapidez de viento (km/h),dirección del viento,rapidez de ráfaga (km/h)"]
        data += [f"1,{c.stamp(t)},{speed},20,25" for t,speed in samples]
        with patch.object(c, "fetch", return_value="\n".join(data).encode()), \
             patch.object(c, "now", return_value=receipt):
            c.save_obs(self.db, K, self.panel, receipt)

    def first_day(self, cutoff):
        return [s["reason"] for s in fit.audit(self.db, cutoff)["slots"]
                if s["station"] == K and s["valid"] < c.stamp(T+DAY)]

    def test_gaps_clock_missing_zero_and_strict_revision_boundary(self):
        self.issue()
        self.reports(T+DAY, [(T+16*H,0), (T+18*H,""), (T+19*H,9), (T+19*H,12),
                             (T+20*H,8), (T+20*H+timedelta(seconds=5),8), (T+21*H,4)])
        self.reports(T+2*DAY, [(T+16*H,""), (T+17*H,3), (T+18*H,0)])
        self.assertEqual(self.first_day(T+DAY), ["awaiting"]*8)
        self.assertEqual(self.first_day(T+2*DAY),
                         ["matched","gap","missing_speed","ambiguous","ambiguous","matched","awaiting","awaiting"])
        self.assertEqual(self.first_day(T+2*DAY+H)[:3], ["missing_speed","matched","matched"])
        self.assertEqual(self.first_day(p.FIT_LOCK)[-1], "uncovered")

    def test_incomplete_minute_and_first_receipt_before_timestamp(self):
        self.issue()
        target = T+16*H+timedelta(seconds=4)
        self.reports(T+16*H, [(target,12)])
        self.reports(T+DAY, [(target,10)])
        self.assertEqual(self.first_day(T+16*H+timedelta(seconds=20)), ["upcoming"]*8)
        self.assertEqual(self.first_day(T+DAY+H)[0], "early_receipt")

    def test_uncovered_is_distinct_from_a_gap_in_one_file(self):
        self.issue()
        self.reports(T+DAY, [(T+15*H,4)])
        self.reports(T+2*DAY, [(T+17*H,6), (T+19*H,0)])
        self.assertEqual(self.first_day(T+3*DAY)[:4], ["uncovered","matched","gap","matched"])

    def test_loss_of_whole_weeks_and_identity_holds(self):
        self.issue(T, delay=12)
        self.issue(T+p.WEEK, shift=.01)
        self.issue(T+2*p.WEEK)
        self.db.execute("INSERT INTO station_holds VALUES(?,?,'conflict')", (K, c.stamp(p.FIT_LOCK)))
        result = fit.audit(self.db, p.FIT_LOCK)
        self.assertEqual([s["status"] for s in result["schedule"]], ["late","grid_change","eligible","missing"])
        for row in result["hours"]:
            if row["station"] == K:
                self.assertEqual(row["identity_hold"], 28)
            else:
                self.assertEqual([row[k] for k in ("issue_late","issue_grid_change","issue_missing","uncovered")],
                                 [7]*4)
            self.assertEqual(row["remaining"], 0)
        self.assertEqual(len(result["scenarios"]), 2)

    def test_no_holdout_normalized_labels_or_future_revisions(self):
        self.issue()
        self.reports(T+DAY, [(T+16*H,1)])
        expected = fit.audit(self.db, T+2*DAY)
        # Poison everything outside the allowed inputs. Even decompressing these fails.
        for week in (4,5,8):
            c.record(self.db, "ifs/"+c.stamp(T+week*p.WEEK), b"x", "fixture", T+week*p.WEEK, {})
        for t in (T+2*DAY, p.FIT_LOCK, p.SCORE_LOCK):
            c.record(self.db, "obs/"+K+"/"+t.date().isoformat(), b"x", "fixture", t, {})
        self.db.execute("UPDATE raw SET compressed=x'00' WHERE url='fixture' AND key<>'panel'")
        self.db.set_authorizer(lambda op, table, *args:
            sqlite3.SQLITE_DENY if table in ("observation","latest_observation") else sqlite3.SQLITE_OK)
        with patch.object(benchmark, "evaluate", side_effect=AssertionError("scored")):
            self.assertEqual(fit.audit(self.db, T+2*DAY), expected)
        with self.assertRaises(ValueError):
            fit.audit(self.db, p.FIT_LOCK+H)

    def test_receipt_change_with_equal_totals(self):
        self.issue()
        self.reports(T+DAY, [(T+16*H,0)])
        a = fit.audit(self.db, T+2*DAY)
        self.db.execute("UPDATE raw SET fetched_utc=? WHERE key LIKE 'obs/%'", (c.stamp(T+DAY+H),))
        b = fit.audit(self.db, T+2*DAY)
        self.assertEqual(a["hours"], b["hours"])
        self.assertNotEqual(fit.fingerprint(a), fit.fingerprint(b))

    def test_source_damage_and_forecast_drift(self):
        self.issue()
        self.reports(T+DAY, [(T+16*H,0)])
        self.db.execute("UPDATE forecast SET speed_kmh=0 WHERE station=? AND lead_h=25", (K,))
        with self.assertRaisesRegex(ValueError, "differs from receipt"):
            fit.audit(self.db, T+2*DAY)
        self.db.execute("UPDATE forecast SET speed_kmh=12 WHERE station=? AND lead_h=25", (K,))
        self.db.execute("UPDATE raw SET sha256='bad' WHERE key LIKE 'obs/%'")
        with self.assertRaisesRegex(ValueError, "digest"):
            fit.audit(self.db, T+2*DAY)

    def test_counts_match_official_fit_with_synthetic_data(self):
        # Exactly 20 matches per clock hour at five stations. One station has 19 at 16 UTC.
        slots, train, test = [], [], []
        for k in p.SECTORS:
            for day in range(28):
                for h in benchmark.HOURS:
                    t = T+day*DAY+h*H
                    present = day < 20 - int(k == K and h == 16)
                    slots.append(dict(station=k, valid=c.stamp(t), reason="matched" if present else "gap"))
                    train.append(dict(station=k, init=T+(day//7)*p.WEEK, valid=t,
                                      speed=2, observed=1 if present else None))
                    if day < 7:
                        test.append(dict(station=k, init=p.FIT_LOCK, valid=t+5*p.WEEK, speed=2, observed=1))
        pairs = p.pairs(self.xy)
        ref = benchmark.evaluate(train, test, pairs, p.SECTORS, self.xy)
        for s in fit.capacity(fit.summarize(slots), pairs, {}):
            limit = str(s["radius_km"])
            self.assertEqual(s["excluded_from_fit"], K)
            self.assertEqual(s["stations"], len(ref["eligible"]))
            self.assertEqual(s["all_methods"]*2, ref["ranking"][limit]["raw"]["n"])
            self.assertEqual(s["local"]*2, ref["local"]["ranking"][limit]["raw"]["n"])
            self.assertEqual(s["transfer"], s["pairs"])
        with self.assertRaises(ValueError):
            fit.summarize(slots[:-1])
        with self.assertRaises(ValueError):
            fit.summarize(slots + slots[:1])

    def test_missed_pending_issue_costs_seven_dates_at_every_hour(self):
        self.issue()
        self.issue(T+p.WEEK)
        # Six missing dates at 16 UTC, one missing date at 17 UTC.
        samples = [(T+d*DAY+h*H, 0) for d in range(9) for h in range(15,24)
                   if not (h == 16 and d < 6 or h == 17 and d == 0)]
        self.reports(T+9*DAY, samples)
        out = fit.audit(self.db, T+9*DAY+H)
        counts = [r for r in out["hours"] if r["station"] == K]
        self.assertEqual([r["margin"] for r in counts], [2,7]+[8]*6)
        self.assertEqual([r["remaining"] for r in counts], [19]*8)
        for scenario in out["scenarios"]:
            missed = scenario["scenario"] == "miss_one_pending_issue"
            self.assertEqual(scenario["stations"], 5 if missed else 6)
            self.assertEqual(scenario["excluded_from_fit"], K if missed else "")
            self.assertEqual(scenario["transfer"], scenario["pairs"])
        # After fit lock a station hold also blocks the entire donor sector.
        self.db.execute("INSERT INTO station_holds VALUES(?,?,'conflict')", (K, c.stamp(p.FIT_LOCK)))
        result = fit.audit(self.db, T+9*DAY+H)
        self.assertLess(result["scenarios"][1]["transfer"], result["scenarios"][1]["pairs"])


if __name__ == "__main__":
    unittest.main()
