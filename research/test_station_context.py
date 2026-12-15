"""Checks for the optional offline station layer."""
from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import collect
from collect import stamp
from station_context import last_speed, overlay


class TestContext(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = collect.connect(self.folder)
        self.addCleanup(self.db.close)
        self.init = datetime(2026, 10, 5)
        self.checked = self.init + timedelta(hours=12)
        self.s = dict(name="Test", lat=25, lon=-110, agency="SMN")
        self.panel = {"A": self.s}
        collect.record(self.db, "panel", b"[]", "local", self.init, self.panel)
        self.rid = collect.start_run(self.db, stamp(self.init))
        self.report = dict(run_id=self.rid, started_utc=stamp(self.init), finished_utc=stamp(self.checked),
                           stations={"A": {"status": "recent"}}, identity_holds={})
        self.finish()

    def finish(self):
        collect.finish_run(self.db, self.rid, stamp(self.checked), "ok", self.report)

    def sample(self, hours, speed, tag, fetched=1, source="A"):
        key = "obs/"+source+"/"+tag
        collect.record(self.db, key, b"[]", "local", self.checked-timedelta(hours=fetched), {})
        self.db.execute("INSERT INTO observation VALUES (?,?,?,?,?,?)",
                        ("A", stamp(self.checked-timedelta(hours=hours)), speed, None, None, key))
        self.db.commit()

    def read(self, issue=None):
        with patch.object(collect, "now", return_value=self.checked):
            return overlay(self.folder, issue)

    def test_wind_time_is_neither_latest_empty_row_nor_check_time(self):
        self.sample(20, 4, "first", 18)
        self.sample(12, 5, "second", 10)
        self.sample(12, None, "correction", 2)
        self.sample(3, None, "latest")
        self.sample(2, 9, "after_check", -1)
        check, stations = self.read()
        self.assertEqual(check, stamp(self.checked))
        self.assertEqual(stations["A"], dict(self.s, report_utc="2026-10-04T16:00:00Z",
                                              receipt_utc="2026-10-04T18:00:00Z"))

    def test_all_zero_stale_future_and_conflicting_are_excluded(self):
        self.sample(25, 6, "previous")
        self.assertFalse(self.read()[1])
        self.sample(24, 0, "zero")
        self.assertIn("A", self.read()[1])
        self.sample(24, 7, "conflict")
        self.assertFalse(self.read()[1])
        self.db.execute("DELETE FROM observation")
        self.sample(6, 0, "flat")
        self.assertFalse(self.read()[1])
        self.sample(1, 4, "invalid_clock", 2)
        self.assertFalse(self.read()[1])

    def test_latest_hold_or_unfinished_check_beats_old_status_file(self):
        self.sample(6, 8, "a")
        (self.folder/"status.json").write_text(json.dumps(self.report))
        self.assertIn("A", self.read()[1])
        collect.record_hold(self.db, "A", stamp(self.checked), "Location conflict")
        self.db.commit()
        self.assertFalse(self.read()[1])
        collect.start_run(self.db, stamp(self.checked))
        self.assertEqual(self.read(), ("", {}))

    def test_check_and_station_id_must_agree(self):
        self.sample(5, 7, "source", source="other")
        self.assertFalse(self.read()[1])
        self.report["run_id"] = 2
        self.finish()
        self.assertEqual(self.read(), ("", {}))
        self.assertEqual(overlay(self.folder/"missing"), ("", {}))
        self.assertFalse((self.folder/"missing").exists())

    def test_airport_uses_group_receipt(self):
        self.sample(10, 11, "batch", 9, "IEM")
        self.assertIsNotNone(last_speed(self.db, "A", dict(self.s, agency="IEM"), self.checked))
        self.assertIsNone(last_speed(self.db, "A", self.s, self.checked))

    def test_grid_requires_same_validated_issue(self):
        self.sample(10, 5, "wind")
        hours = dict(time=[(self.init+timedelta(hours=i)).isoformat(timespec="minutes") for i in range(168)])
        hours.update({f: [10]*168 for f in collect.FIELDS})
        data = [dict(latitude=25.01, longitude=-110, utc_offset_seconds=0, hourly=hours,
                     hourly_units=dict(zip(collect.FIELDS, ["km/h", "°", "km/h"])))]
        key = "ifs/"+stamp(self.init)
        issue = stamp(self.init)+"Z"
        collect.record(self.db, key, json.dumps(data).encode(), collect.forecast_url(self.init, self.panel),
                       self.checked, {"stations": ["A"]})
        self.db.commit()
        station = self.read(issue)[1]["A"]
        self.assertEqual(station["point"], [25.01, -110])
        self.assertEqual(station["init"], issue)
        self.assertNotIn("point", self.read(stamp(self.init-timedelta(hours=12))+"Z")[1]["A"])
        self.db.execute("UPDATE raw SET sha256='bad' WHERE key=?", (key,))
        self.db.commit()
        self.assertNotIn("point", self.read(issue)[1]["A"])
