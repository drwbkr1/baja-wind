"""Exercise interrupted collection, quarantine and recovery without a network."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import gzip
import io
import json
import unittest

import collect as c
from inspect_archive import inspect


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.db = c.connect(self.folder)
        self.addCleanup(self.db.close)
        self.init = datetime(2026, 12, 14, 18)
        self.now = self.init + timedelta(hours=7)
        self.panel = {name: dict(name=name, state="Test", lat=30, lon=-115)
                      for name in ("A", "B")}
        with self.db:
            c.record(self.db, "panel", b"panel", "local", self.init, self.panel)
            self.db.execute("CREATE TABLE settings (key TEXT PRIMARY KEY,value TEXT)")
            self.db.execute("INSERT INTO settings VALUES ('first',?)", (c.stamp(self.init),))
        self.clock = patch("collect.now", return_value=self.now)
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def count(self, table):
        return self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def forecast(self, partial):
        times = [(self.init+timedelta(hours=h)).isoformat(timespec="minutes") for h in range(168)]
        cells = []
        for i in range(2):
            hourly = {k:[5]*145+[None]*23 for k in c.FIELDS}
            hourly["time"] = times
            hourly[c.FIELDS[2]][0] = None
            if partial:
                for field in (c.FIELDS[:2] if not i else c.FIELDS[2:]):
                    hourly[field][73:145] = [None]*72
            cells.append(dict(location_id=i, latitude=30, longitude=-115, utc_offset_seconds=0,
                              hourly_units=dict(zip(c.FIELDS, ["km/h","°","km/h"])), hourly=hourly))
        return json.dumps(cells).encode()

    def observation(self, lat):
        header = ("Report\n\nStation,A\nState,Test\nTown,Test\nLatitude,"+str(lat)+
                  "\nLongitude,-115\nElevation,5\n\nLocal,Fecha UTC,Rapidez de viento (km/h),"
                  "Rapidez de ráfaga (km/h),Dirección del viento\n")
        return (header+"local,2026-12-14 20:00:03,12,20,40\n").encode()

    def collect(self, fetch):
        with patch("collect.fetch", side_effect=fetch), redirect_stdout(io.StringIO()):
            result = c.collect(self.db, self.folder)
        return result, json.loads((self.folder/"status.json").read_text())

    def test_partial_run_keeps_all_missing_fields_then_recovers_once(self):
        partial = self.forecast(True)
        self.enterContext(patch("collect.AIRPORTS", ["B"]))
        airport = b"station,valid,sknt,drct,gust\nB,2026-12-15 00:00,4,35,M\n"
        with patch("collect.fetch", side_effect=[self.observation(30), airport]):
            for name in ("A", "IEM"):
                c.save_obs(self.db, name, self.panel, self.now)
        for _ in range(2):
            code, status = self.collect(lambda url: partial)
            self.assertEqual((code, status["forecast_backlog"], status["cycles"]), (1,1,0))
            self.assertIn("B wind_gusts_10m", next(iter(status["errors"].values())))
            self.assertEqual(self.count("forecast"), 0)
        self.assertEqual(self.count("quarantine_body"), 1)
        self.assertEqual(self.count("quarantine"), 2)
        pending = inspect(self.folder, check_only=True)["collection"]
        self.assertEqual((pending["batch"], pending["state"]), ([c.stamp(self.init)], "review"))
        info, body = self.db.execute("""SELECT info,compressed FROM quarantine
                                       JOIN quarantine_body USING (sha256) LIMIT 1""").fetchone()
        self.assertEqual(gzip.decompress(body), partial)
        gaps = json.loads(info)["missing_required_leads"]
        expected = list(range(73,145))
        self.assertEqual(gaps, {"A": {k:expected for k in c.FIELDS[:2]}, "B": {c.FIELDS[2]:expected}})
        with patch("collect.now", return_value=self.now+timedelta(hours=1)):
            code, report = self.collect(lambda url:self.forecast(False))
            self.assertEqual((code,report["forecast_backlog"],report["added"]), (0,0,1))
            self.assertEqual(self.db.execute("SELECT fetched_utc FROM raw WHERE key LIKE 'ifs/%'").fetchone()[0],
                             c.stamp(self.now+timedelta(hours=1)))
            code, report = self.collect(lambda url:self.fail("Fetched an accepted source again"))
            recovered = inspect(self.folder, check_only=True)["collection"]
        self.assertEqual((code,report["added"],self.count("forecast")), (0,0,336))
        self.assertEqual((recovered["due"], recovered["daily"], recovered["state"]), (0, [], "caught_up"))
        self.assertEqual(self.count("quarantine"), 2)
        self.assertEqual([r[0] for r in self.db.execute("SELECT outcome FROM collection_runs ORDER BY id")],
                         ["incomplete","incomplete","ok","ok"])
        with patch("collect.now", return_value=self.now+timedelta(hours=1)):
            forecasts, observations = c.verify_archive(self.db)
            self.assertEqual(forecasts, (1,336))
            self.assertEqual(observations["first"], 2)
        self.db.execute("DELETE FROM forecast")
        with self.assertRaisesRegex(ValueError, "normalized forecast cycle"):
            c.verify(self.db)
        self.db.rollback()
        with self.db:
            self.db.execute("UPDATE quarantine_body SET compressed=?", (gzip.compress(b"changed"),))
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            c.verify(self.db)

    def test_audit_compares_values_including_nulls_without_changing_the_archive(self):
        with patch("collect.fetch", return_value=self.forecast(False)):
            c.save_run(self.db, self.init, self.panel)
        with patch("collect.fetch", side_effect=AssertionError("Audit contacted provider")):
            before = self.db.total_changes
            self.assertEqual(c.verify_archive(self.db)[0], (1,336))
            self.assertEqual(before, self.db.total_changes)
            for column, lead, value in [
                ("speed_kmh",3,4.5), ("from_deg",41,6), ("gust_kmh",0,0),
                ("cell_lat",23,29.99), ("cell_lon",144,-115.01),
                ("valid_utc",30,c.stamp(self.init)), ("speed_kmh",167,0)
            ]:
                with self.subTest(column=column,lead=lead):
                    self.db.execute(f"UPDATE forecast SET {column}=? WHERE station='B' AND lead_h=?",
                                    (value,lead))
                    c.verify(self.db)  # Row counts, primary keys and raw hashes still agree.
                    with self.assertRaisesRegex(ValueError, f"B lead {lead} {column} differs"):
                        c.verify_archive(self.db)
                    self.db.rollback()
            self.assertEqual(c.verify_archive(self.db)[0], (1,336))

    def test_audit_checks_request_order_clock_and_counts_even_for_matching_winds(self):
        with patch("collect.fetch", return_value=self.forecast(False)):
            c.save_run(self.db, self.init, self.panel)
        for column, value, reason in [
            ("info",json.dumps(dict(stations=["B","A"],speed_slots=290)),"station order"),
            ("info",json.dumps(dict(stations=["A","B"],speed_slots=336)),"speed count"),
            ("url",c.forecast_url(self.init,self.panel).replace("land","nearest"),"request mismatch"),
            ("fetched_utc",c.stamp(self.init+timedelta(hours=5)),"receipt time"),
            ("fetched_utc",c.stamp(self.now+timedelta(seconds=1)),"receipt time")
        ]:
            with self.subTest(reason=reason):
                self.db.execute(f"UPDATE raw SET {column}=? WHERE key LIKE 'ifs/%'",(value,))
                with self.assertRaisesRegex(ValueError, reason):
                    c.verify_archive(self.db)
                self.db.rollback()

    def test_audit_counts_only_accepted_runs_and_checks_more_than_the_latest(self):
        with patch("collect.fetch", return_value=self.forecast(True)), self.assertRaises(c.IncompleteForecast):
            c.save_run(self.db, self.init, self.panel)
        self.assertEqual(c.verify_archive(self.db)[0], (0,0))
        for _ in range(2):
            with patch("collect.fetch",return_value=self.forecast(False)), patch("collect.now",return_value=self.now):
                c.save_run(self.db, self.init, self.panel)
            self.init += timedelta(days=1)
            self.now += timedelta(days=1)
        with patch("collect.now",return_value=self.now):
            self.assertEqual(c.verify_archive(self.db)[0], (2,672))
            self.db.execute("UPDATE forecast SET gust_kmh=0 WHERE init_utc=(SELECT min(init_utc) FROM forecast)")
            with self.assertRaisesRegex(ValueError, "2026-12-14.*lead 0 gust_kmh"):
                c.verify_archive(self.db)

    def test_coordinate_conflict_blocks_older_and_later_locations(self):
        with patch("collect.fetch", return_value=self.observation(30)):
            c.save_obs(self.db, "A", self.panel, self.init)
        self.assertEqual(self.count("located_observation"), 1)
        with patch("collect.fetch", return_value=self.observation(30.3)):
            with self.assertRaises(c.IdentityConflict):
                c.save_obs(self.db, "A", self.panel, self.now)
        self.assertEqual(self.count("located_observation"), 0)
        with patch("collect.fetch", return_value=self.observation(30)):
            self.assertEqual(c.save_obs(self.db, "A", self.panel, self.now), "held")
        self.assertEqual(self.count("located_observation"), 0)
        self.assertEqual(self.count("latest_observation"), 1)
        self.assertEqual(self.count("quarantine"), 2)
        self.assertFalse(c.exists(self.db, "obs/A/2026-12-15"))
        c.verify(self.db)

    def test_abort_is_visible_without_a_false_completion(self):
        with patch("collect.setup", side_effect=RuntimeError("Test interruption")):
            with self.assertRaises(RuntimeError):
                c.collect(self.db, self.folder)
        self.assertEqual(self.db.execute("SELECT outcome FROM collection_runs").fetchone(), ("aborted",))
        self.assertFalse((self.folder/"status.json").exists())
        self.assertEqual(self.count("forecast"), 0)

    def test_future_clock_skew_is_not_station_recency(self):
        with self.db:
            self.db.execute("INSERT INTO observation VALUES ('A',?,8,0,6,'panel')",
                            (c.stamp(self.now+timedelta(minutes=2)),))
        self.assertEqual(c.status(self.db,self.now,self.panel)["A"]["status"], "no_recent_speed")

    def test_held_download_is_retained_once_each_day_and_a_core_hold_fails(self):
        with self.db:
            c.record_hold(self.db, "A", c.stamp(self.init), "Unresolved station location")
            for name in ("B","IEM"):
                c.record(self.db, "obs/"+name+"/2026-12-15", b"obs", "local", self.now, {})
        def data(url):
            return self.forecast(False) if url.startswith(c.RUNS) else self.observation(30)
        code, status = self.collect(data)
        self.assertEqual(code, 0)
        self.assertEqual(status["held_sources"], ["obs/A/2026-12-15"])
        self.assertEqual(status["flags"]["A"], "identity_hold")
        with patch("collect.CORE", ["A"]):
            code, status = self.collect(lambda url:self.fail("Repeated a held source"))
        self.assertEqual((code, status["core_flags"]), (1, ["A"]))
        self.assertEqual(self.count("quarantine"), 1)
        self.assertEqual([r[0] for r in self.db.execute("SELECT outcome FROM collection_runs ORDER BY id")],
                         ["held","incomplete"])
