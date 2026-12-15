"""Exercise the read-only audit using small, synthetic rolling reports."""
from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import collect as c


START = datetime(2026, 12, 14, 22)
DAY = timedelta(days=1)
FIRST = "obs/A/2026-12-14"
SECOND = "obs/A/2026-12-15"
TIME = "2026-12-14T15:00:05"


def report(*values):
    header = ("Report\n\nStation,A\nState,Test\nTown,Test\nLatitude,30\nLongitude,-115\nElevation,5\n\n"
              "Local,Fecha UTC,Rapidez de viento (km/h),Dirección del viento,Rapidez de ráfaga (km/h)\n")
    return (header + "".join("local," + v + "\n" for v in values)).encode()


class ObservationHistory(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.db = c.connect(Path(folder))
        self.addCleanup(self.db.close)
        self.panel = {k: dict(name=k, state="Test", lat=30, lon=-115) for k in ["A", *c.AIRPORTS]}
        with self.db:
            c.record(self.db, "panel", b"panel", "local", START, self.panel)
        self.now = self.enterContext(patch("collect.now", return_value=START))
        self.fetch = self.enterContext(patch("collect.fetch", side_effect=AssertionError("Unexpected fetch")))

    def accept(self, t, data, station="A", fetched=None):
        self.now.return_value = fetched or t
        with patch("collect.fetch", return_value=data):
            c.save_obs(self.db, station, self.panel, t)

    def verify(self):
        changes = self.db.total_changes
        forecasts, counts = c.verify_archive(self.db)
        self.assertEqual(forecasts, (0, 0))
        self.assertEqual(changes, self.db.total_changes)
        return counts

    def reject(self, sql, args, reason):
        try:
            self.assertEqual(self.db.execute(sql, args).rowcount, 1)
            c.verify(self.db)  # The database and receipt hashes still pass.
            with self.assertRaisesRegex(ValueError, reason):
                self.verify()
        finally:
            self.db.rollback()

    def test_replays_unchanged_changed_and_reverted_including_null_and_zero(self):
        data = ["M,10,15", "0,10,15", "0,10,15", "0,12,15", "0,12,M", "M,10,15"]
        for day, values in enumerate(data):
            self.accept(START + day * DAY, report(TIME + "," + values))
        self.assertEqual(self.verify(), dict(receipts=6, first=1, revisions=4, unchanged=1, conflicts=0))
        self.assertEqual(self.db.execute("SELECT speed_kmh,from_deg,gust_kmh FROM latest_observation").fetchone(),
                         (None, 10, 15))
        for field, value, key in [("speed_kmh", 0, FIRST), ("from_deg", 20, SECOND), ("gust_kmh", 0, SECOND)]:
            self.reject(f"UPDATE observation SET {field}=? WHERE source_key=?", (value, key), field + " differs")
        self.reject("DELETE FROM observation WHERE source_key=?", (SECOND,), "missing observation version")
        self.reject("UPDATE observation SET source_key='panel' WHERE source_key=?", (SECOND,), "missing observation")
        self.reject("INSERT INTO observation SELECT station,valid_utc,speed_kmh,from_deg,gust_kmh,? "
                    "FROM observation WHERE source_key=?", ("obs/A/2026-12-16", SECOND), "redundant")
        self.reject("INSERT INTO observation VALUES ('A',?,0,0,0,?)",
                    ("2026-12-14T12:20:00", FIRST), "Unexpected stored")

    def test_delayed_reports_duplicates_and_conflicting_duplicates(self):
        row = TIME + ",1,2,3"
        late = "2026-12-12T04:10:00,4,5,6"
        self.accept(START, report(row, row))
        self.accept(START + DAY, report(row, TIME + ",2,2,3", row, late))
        self.accept(START + 2*DAY, report(late, TIME + ",2,2,3"))
        self.assertEqual(self.verify(), dict(receipts=3, first=2, revisions=1, unchanged=1, conflicts=1))
        self.reject("INSERT INTO observation VALUES ('A',?,1,2,3,?)", (TIME, SECOND), "Unexpected stored")

    def test_airport_overlap_identities_knots_and_clock(self):
        body = b"station,valid,sknt,drct,gust\nMMLP,2026-12-14 21:00,5,40,M\nMMTJ,2026-12-14 21:00,2,0,8\n"
        self.accept(START, body, "IEM")
        self.accept(START + DAY, body.replace(b"40,M", b"40,0"), "IEM")
        self.assertEqual(self.verify(), dict(receipts=2, first=2, revisions=1, unchanged=1, conflicts=0))
        self.assertEqual(self.db.execute("SELECT speed_kmh,gust_kmh FROM latest_observation "
                                         "WHERE station='MMLP'").fetchone(), (5*1.852, 0))
        self.reject("UPDATE raw SET url=replace(url,'UTC','local') WHERE key=?",
                    ("obs/IEM/2026-12-14",), "request mismatch")
        self.reject("UPDATE observation SET station='MMSD' WHERE station='MMTJ'", (), "missing observation")

    def test_midnight_finish_and_impossible_order(self):
        after_midnight = datetime(2026, 12, 15, 0, 4)
        body = report(TIME + ",6,7,9")
        self.accept(START, body, fetched=after_midnight)
        self.accept(after_midnight + timedelta(minutes=3), body)
        self.assertEqual(self.verify()["unchanged"], 1)
        for key, t in [(FIRST, START - DAY), (SECOND, after_midnight - timedelta(seconds=1)),
                       (FIRST, self.now.return_value + DAY)]:
            self.reject("UPDATE raw SET fetched_utc=? WHERE key=?", (c.stamp(t), key), "receipt")

    def test_invalid_metadata_and_url(self):
        self.accept(START, report(TIME + ",3,4,5"))
        self.accept(START + DAY, report(TIME + ",3,4,5"))
        meta = json.loads(self.db.execute("SELECT info FROM raw WHERE key=?", (SECOND,)).fetchone()[0])
        for name, value in [("rows", True), ("latest", None), ("conflicts", 1), ("days_since_fetch", 3)]:
            changed = json.dumps(dict(meta, **{name: value}))
            self.reject("UPDATE raw SET info=? WHERE key=?", (changed, SECOND), "mismatch|sequence")
        self.reject("UPDATE raw SET url=replace(url,'tipo=3','tipo=2') WHERE key=?", (FIRST,), "request mismatch")
        self.reject("UPDATE raw SET url=replace(url,'estacion=A','estacion=B') WHERE key=?",
                    (SECOND,), "request mismatch")
        self.reject("UPDATE observation SET valid_utc='2026-12-14T15:00:00'", (), "missing observation")

    def test_empty_long_report_and_absent_receipt_after_success(self):
        self.accept(START, report(TIME + ",1,2,3"))
        self.now.return_value += DAY
        with patch("collect.fetch", side_effect=[report(), report()]) as fetch:
            c.save_obs(self.db, "A", self.panel, self.now.return_value)
        self.assertIn("tipo=2", fetch.call_args_list[0].args[0])
        self.assertIn("tipo=3", fetch.call_args_list[1].args[0])
        self.assertEqual(self.verify()["receipts"], 2)
        self.reject("UPDATE raw SET url=replace(url,'tipo=3','tipo=2') WHERE key=?", (SECOND,), "empty report")
        with self.db:
            self.db.execute("INSERT INTO events VALUES (?,?,'ok','ok')", (c.stamp(self.now.return_value), SECOND))
        self.reject("DELETE FROM raw WHERE key=?", (SECOND,), "lacks a timely receipt")
        self.reject("UPDATE events SET at_utc=?", (c.stamp(START),), "lacks a timely receipt")

    def test_hold_keeps_history_and_blocks_geographic_use(self):
        data = report(TIME + ",8,11,13")
        self.accept(START, data)
        with self.assertRaises(c.IdentityConflict):
            self.accept(START + DAY, data.replace(b"Latitude,30", b"Latitude,32"))
        self.accept(START + 2*DAY, data)
        self.assertEqual(self.verify()["receipts"], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM quarantine").fetchone()[0], 2)
        self.reject("DELETE FROM station_holds", (), "missing station hold")
        self.reject("UPDATE station_holds SET detected_utc=?", (c.stamp(START - DAY),), "receipt after hold")
        self.db.execute("DROP VIEW located_observation")
        self.db.execute("CREATE VIEW located_observation AS SELECT * FROM latest_observation")
        with self.assertRaisesRegex(ValueError, "held reports available"):
            self.verify()

    def test_old_archive_needs_no_schema_upgrade(self):
        self.accept(START, report(TIME + ",10,11,20"))
        for kind, name in [("VIEW", "located_observation"), ("TABLE", "station_holds"),
                           ("TABLE", "quarantine"), ("TABLE", "quarantine_body")]:
            self.db.execute(f"DROP {kind} {name}")
        before = list(self.db.execute("SELECT sql FROM sqlite_master"))
        self.assertEqual(self.verify()["first"], 1)
        self.assertEqual(before, list(self.db.execute("SELECT sql FROM sqlite_master")))
