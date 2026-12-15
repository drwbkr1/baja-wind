"""Offline station-hour coverage tests with a small disposable archive."""
from contextlib import closing, redirect_stdout
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import collect
from collect import SCHEMA
from inspect_archive import gap_pattern, inspect, main, partial_issues, show
from quality import AUDIT_SCHEMA, IncompleteForecast, describe, log_rejection


def utc(hour, minute=0, second=0):
    return f"2026-12-14T{hour:02}:{minute:02}:{second:02}"


class Inspect(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "wind.sqlite3"

    def populate(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(SCHEMA)
            for key, hour in [('panel', 0), ('ifs/1', 8), ('ifs/2', 9), ('obs/1', 13), ('obs/2', 14)]:
                info = dict.fromkeys("ABC", {}) if key == "panel" else {}
                db.execute("INSERT INTO raw VALUES (?,?,'local','abc',X'',?)",
                           (key, utc(hour), json.dumps(info)))
            # Forecast at 08 is never future. At 09 only the first run is future.
            for init, source in [(0, 'ifs/1'), (6, 'ifs/2')]:
                for k, h in [('A', 8), ('A', 9), ('A', 10), ('A', 11), ('A', 12), ('B', 10), ('C', 16)]:
                    db.execute("INSERT INTO forecast VALUES (?,?,?,?,0,0,?,0,0,?)",
                               (utc(init), k, h-init, utc(h), None if h == 12 else 8, source))
            # A10 has one revised timestamp, A11 has two different reports in minute 00.
            db.executemany("INSERT INTO observation VALUES (?,?,?,NULL,NULL,?)", [
                ('A', utc(8), 2, 'obs/1'), ('A', utc(9, 1), 6, 'obs/1'),
                ('A', utc(10, 0, 5), None, 'obs/1'), ('A', utc(10, 0, 5), 5, 'obs/2'),
                ('A', utc(11), 2, 'obs/1'), ('A', utc(11, 0, 59), 4, 'obs/1'),
                ('B', utc(10), 0, 'obs/1'), ('C', utc(10), None, 'obs/1')])

    def test_missing_archive_is_not_created(self):
        with self.assertRaisesRegex(FileNotFoundError, "No station archive"):
            inspect(self.folder)
        self.assertFalse(self.path.exists())

    def test_overlap_revisions_duplicate_hours_and_flags(self):
        self.populate()
        before = self.path.read_bytes()
        data = inspect(self.folder)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(data['flags'], {'A':'recent', 'B':'all_zero', 'C':'no_recent_speed'})
        self.assertEqual([(r['speeds'], r['future']) for r in data['cycles']], [(6,4), (6,5)])
        self.assertEqual(data['all'], dict(forecasts=9, hours=5, elapsed=4, matches=4,
                                          matched_hours=2, ambiguous_hours=1))
        self.assertEqual(data['screened'], dict(forecasts=5, hours=3, elapsed=3, matches=2,
                                               matched_hours=1, ambiguous_hours=1))

    def test_hold_overrides_recent_even_for_earlier_forecasts(self):
        self.populate()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(AUDIT_SCHEMA)
            db.execute("INSERT INTO station_holds VALUES ('A',?, 'identity')", (utc(15),))
        data = inspect(self.folder)
        self.assertEqual(data['all']['matched_hours'], 2)
        self.assertEqual(data['screened']['hours'], 0)
        out = io.StringIO()
        with redirect_stdout(out):
            show(data)
        self.assertIn('identity_hold A', out.getvalue())

    def test_clock_skew_before_forecast_is_not_erased_by_a_later_revision(self):
        self.populate()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE raw SET fetched_utc=? WHERE key='obs/1'", (utc(9,50),))
            db.execute("UPDATE raw SET fetched_utc=? WHERE key='ifs/2'", (utc(9,55),))
        self.assertEqual(inspect(self.folder)["all"]["matched_hours"], 0)

    def test_first_run_failure_remains_visible_without_forecast_data(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(SCHEMA + AUDIT_SCHEMA)
            db.execute("INSERT INTO collection_runs VALUES (1,?,?,'aborted',?)",
                       (utc(1),utc(2),json.dumps({"error":"TimeoutError"})))
        out = io.StringIO()
        with redirect_stdout(out):
            show(inspect(self.folder))
        self.assertIn("TimeoutError", out.getvalue())
        self.assertIn("No accepted forecast cycles", out.getvalue())


class CollectionClock(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "wind.sqlite3"
        self.db = collect.connect(self.folder)
        self.addCleanup(self.db.close)
        self.t = datetime(2026, 12, 14, 6)
        self.first = self.t - timedelta(hours=6)
        panel = dict.fromkeys(["A", "B", *collect.AIRPORTS], {})
        with self.db:
            self.db.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT)")
            self.db.execute("INSERT INTO settings VALUES ('first',?)", (utc(0),))
            collect.record(self.db, "panel", b"panel", "local", self.t, panel)
            collect.record(self.db, "ifs/"+utc(0), b"raw", "local", self.t, {})
            for source in ("IEM", "A"):
                collect.record(self.db, "obs/"+source+"/2026-12-14", b"obs", "local", self.t, {})
            self.db.execute("INSERT INTO station_holds VALUES ('B',?,'location')", (utc(6),))
            self.db.execute("INSERT INTO events VALUES (?, 'obs/B/2026-12-14','held','held')", (utc(6),))
            self.db.execute("INSERT INTO collection_runs VALUES (1,?,?,'held',?)",
                            (utc(6), utc(6), json.dumps({"forecast_backlog": 0})))

    def check(self, when, code):
        output = io.StringIO()
        with patch("collect.now", return_value=when), redirect_stdout(output), \
                patch("collect.fetch", side_effect=AssertionError("Network access")):
            self.assertEqual(main(["--folder", str(self.folder), "--check"]), code, output.getvalue())
            status = inspect(self.folder, check_only=True)["collection"]
        return status, output.getvalue()

    def test_new_cycle_at_exact_boundary_despite_empty_last_report(self):
        before = self.path.read_bytes()
        boundary = self.t + timedelta(hours=6)
        old, _ = self.check(boundary-timedelta(seconds=1), 0)
        self.assertEqual((old["due"], old["next_eligible_utc"]), (0, utc(12)))
        current, message = self.check(boundary, 2)
        self.assertEqual(current["batch"], [utc(6)])
        self.assertEqual(current["next_eligible_utc"], utc(18))
        self.assertIn("Forecast backlog at that attempt 0", message)
        self.assertIn("Forecast cycles due now 1", message)
        self.assertEqual(self.path.read_bytes(), before)

    def reject(self, hour, when, first_missing=73):
        end = 145 if hour in (6,18) else 168
        names = list(collect.roster(self.db))
        missing = {k:{field:list(range(first_missing,end)) for field in collect.FIELDS} for k in names}
        exc = IncompleteForecast(missing)
        log_rejection(self.db, "ifs/"+utc(hour), b"partial", "local", when, exc, stations=names)
        return describe(exc)

    def test_incomplete_cycle_then_acceptance_keeps_both_times_and_exact_error(self):
        key = "ifs/"+utc(6)
        reason = self.reject(6,utc(12,1))
        report = json.dumps({"errors":{key:reason},"forecast_backlog":1})
        with self.db:
            self.db.execute("INSERT INTO collection_runs VALUES (2,?,?,'incomplete',?)",
                            (utc(12),utc(12,2),report))
        before = self.path.read_bytes()
        status, text = self.check(self.t+timedelta(hours=7),2)
        self.assertEqual(status["due"],1)
        self.assertIn("leads 73-144 (72 hours each)",text)
        self.assertIn("No accepted receipt",text)
        self.assertNotIn(reason,text)
        out = io.StringIO()
        with redirect_stdout(out):
            show(inspect(self.folder))
        self.assertEqual(out.getvalue().count(reason),1)
        self.assertEqual(self.path.read_bytes(),before)
        self.reject(6,utc(13,4),121)
        with self.db:
            collect.record(self.db,key,b"complete","local",self.t+timedelta(hours=8),{})
            self.db.execute("INSERT INTO collection_runs VALUES (3,?,?,'held','{}')",(utc(14),utc(14)))
        status, text = self.check(self.t+timedelta(hours=9),0)
        self.assertEqual(status["due"],0)
        self.assertIn("incomplete responses 2 first "+utc(12,1)+" last "+utc(13,4),text)
        self.assertIn("leads 121-144 (24 hours each)",text)
        self.assertIn("Accepted on retry at "+utc(14),text)
        self.assertNotIn("No accepted receipt",text)

    def test_latest_network_failure_or_different_issue_does_not_get_hidden(self):
        self.reject(6,utc(12,5))
        with self.db:
            collect.record(self.db,"ifs/"+utc(12),b"other","local",self.t+timedelta(hours=12),{})
            report = json.dumps({"errors":{"ifs/"+utc(6):"TimeoutError"}})
            self.db.execute("INSERT INTO collection_runs VALUES (2,?,?,'incomplete',?)",
                            (utc(18),utc(18),report))
        status, text = self.check(self.t+timedelta(hours=13),2)
        self.assertEqual(status["batch"],[utc(6)])
        self.assertIn("TimeoutError",text)
        self.assertIn("No accepted receipt",text)
        self.assertNotIn("Accepted on retry",text)

    def test_untrustworthy_clock_and_older_database(self):
        self.reject(6,utc(12,5))
        panel = collect.roster(self.db)
        with self.assertRaisesRegex(ValueError,"clock"):
            partial_issues(self.db,self.t,panel)
        rows = partial_issues(self.db,self.t+timedelta(hours=7),{"different":{}})
        self.assertIsNone(rows[0]["pattern"])
        self.assertIn("IncompleteForecast",rows[0]["reason"])
        with self.db:
            self.db.execute("DROP TABLE quarantine")
        self.assertEqual(partial_issues(self.db,self.t,panel),[])

    def test_three_distinct_issues_ignore_observation_and_other_rejections(self):
        for day in range(4):
            stamp = (self.first-timedelta(days=day+1)).isoformat()
            self.reject(12,utc(18,day))
            with self.db:
                self.db.execute("UPDATE quarantine SET source_key=? WHERE id=?",("ifs/"+stamp,day+1))
        log_rejection(self.db,"obs/A",b"x","local",utc(18,7),ValueError("bad sensor"))
        log_rejection(self.db,"ifs/"+utc(12),b"y","local",utc(18,8),ValueError("bad grid"))
        rows = partial_issues(self.db,self.t+timedelta(hours=13),collect.roster(self.db))
        self.assertEqual([r["first"] for r in rows],[utc(18,3),utc(18,2),utc(18,1)])
        self.assertIn("leads 73-167 (95 hours each)",rows[0]["pattern"])

    def test_gap_behind_newer_acceptance_and_retry_order(self):
        with self.db:
            collect.record(self.db, "ifs/"+utc(12), b"ok", "local", self.t+timedelta(hours=12), {})
            self.db.execute("INSERT INTO events VALUES (?,?,'error','rejected')", (utc(14), "ifs/"+utc(6)))
        s, _ = self.check(self.t+timedelta(hours=12), 2)
        self.assertEqual(s["batch"], [utc(6)])
        s, _ = self.check(self.t+timedelta(days=3), 2)
        self.assertEqual((s["due"], s["deferred"], len(s["batch"])), (11, 3, 8))
        self.assertEqual(s["batch"][0], "2026-12-17T00:00:00")
        self.assertNotIn(utc(6), s["batch"])

    def test_daily_batch_and_hold_reset_on_utc_date(self):
        s, _ = self.check(self.t, 0)
        self.assertEqual((s["held"], s["daily"]), (["B"], []))
        s, _ = self.check(self.t+timedelta(hours=18), 2)
        self.assertEqual(s["daily"], ["IEM", "A", "B"])
        self.assertEqual(s["held"], [])
        self.assertEqual(s["batch"], [utc(18), utc(12), utc(6)])
        with self.db:
            self.db.execute("DELETE FROM raw WHERE key='obs/A/2026-12-14'")
        s, _ = self.check(self.t, 2)
        self.assertEqual((s["daily"], s["due"]), (["A"], 0))

    def test_unfinished_aborted_and_core_failure_are_not_clear(self):
        with self.db:
            self.db.execute("INSERT INTO collection_runs VALUES (2,?,NULL,'started',NULL)", (utc(6),))
        s, message = self.check(self.t, 2)
        self.assertEqual(s["state"], "review")
        self.assertIn("Check the collector process", message)
        for state, report, expected in (("aborted", {"error": "TimeoutError"}, "TimeoutError"),
                                         ("incomplete", {"core_flags": ["A"]}, "Core station flags A")):
            with self.db:
                self.db.execute("UPDATE collection_runs SET outcome=?,finished_utc=?,report=? WHERE id=2",
                                (state, utc(6), json.dumps(report)))
            self.assertIn(expected, self.check(self.t, 2)[1])

    def test_legacy_clock_and_future_receipt_do_not_give_false_zero(self):
        with self.db:
            self.db.execute("UPDATE raw SET fetched_utc=? WHERE key='panel'", (utc(7),))
        self.assertIn("beyond the current UTC clock", self.check(self.t, 1)[1])
        with self.db:
            self.db.execute("UPDATE settings SET value=? WHERE key='first'", (utc(1),))
        self.assertIn("first initialization", self.check(self.t+timedelta(hours=1), 1)[1])
        with self.db:
            self.db.execute("DROP TABLE settings")
        s, message = self.check(self.t, 1)
        self.assertEqual(s["state"], "unknown")
        self.assertNotIn("cycles due now 0", message)
        self.assertFalse(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='settings'").fetchone())


class GapSummary(unittest.TestCase):
    def test_missing_leads_are_validated_individually_and_compared_with_exact_error(self):
        def explain(missing, reason=None):
            info = dict(stations=["A","B"],missing_required_leads=missing)
            return gap_pattern(info, reason or describe(IncompleteForecast(missing)),datetime(2026,12,14))
        for wrong in [[-1],[168],[3,3],[22,1],[True]]:
            self.assertIsNone(explain({"A":{collect.FIELDS[0]:wrong}}))
        self.assertIsNone(explain({"A":{collect.FIELDS[2]:[0]}}))
        self.assertIsNone(explain({"C":{collect.FIELDS[0]:[1]}}))
        self.assertIsNone(explain({"A":{"unknown":[3]}}))
        self.assertIsNone(explain({"A":{collect.FIELDS[0]:[1]}},"different error"))
        self.assertIsNone(gap_pattern({},"missing",datetime(2026,12,14)))

    def test_partial_coverage_never_infers_a_common_tail_from_first_gap_and_count(self):
        for missing in [
            {"A":{key:[166,167] for key in collect.FIELDS}},
            {s:{collect.FIELDS[0]:[166,167]} for s in "AB"},
            {s:{key:[165,167] for key in collect.FIELDS} for s in "AB"},
            {s:{key:([165,166] if s=="A" else [165,167]) for key in collect.FIELDS} for s in "AB"}
        ]:
            info = dict(stations=["A","B"],missing_required_leads=missing)
            note = gap_pattern(info,describe(IncompleteForecast(missing)),datetime(2026,12,14))
            self.assertIn("field and lead patterns",note)
            self.assertNotIn("hours each",note)
