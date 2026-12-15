"""Offline station-hour coverage tests with a small disposable archive."""
from contextlib import closing, redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from collect import SCHEMA
from inspect_archive import inspect, show
from quality import AUDIT_SCHEMA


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
