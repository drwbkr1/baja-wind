"""Offline checks for the continuous collector and private catalog."""
import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import collect as c
import sites


class Archive(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.db = c.connect(self.path)
        self.addCleanup(self.db.close)
        self.t = datetime(2026, 12, 14, 22)

    def test_catch_up_on_clock_boundary(self):
        cycles, remaining = c.due_cycles(self.t, None, set())
        self.assertEqual([t.hour for t in cycles], [12,6,0,18])
        saved = set(map(c.stamp, cycles))
        self.assertEqual(c.due_cycles(self.t, cycles[-1], saved), ([],0))
        self.assertEqual(c.due_cycles(self.t+timedelta(hours=2), cycles[-1], saved),
                         ([self.t.replace(hour=18)],0))
        self.assertEqual(remaining, 0)

    def test_failing_backlog_rotates(self):
        first = self.t.replace(hour=0)-3*timedelta(days=1)
        tries, extra = c.due_cycles(self.t, first, set())
        self.assertGreater(extra, 0)
        failures = {c.stamp(x): c.stamp(self.t) for x in tries}
        next_tries, _ = c.due_cycles(self.t, first, set(), failures)
        self.assertEqual(next_tries[0], tries[0])
        self.assertIn(first, next_tries)

    def test_short_cycles_and_rejection(self):
        init = self.t.replace(hour=6)
        panel = {"station":dict(lat=25, lon=-111)}
        h = dict(time=[(init+timedelta(hours=i)).isoformat(timespec="minutes") for i in range(168)])
        h.update({f:[5]*145+[None]*23 for f in c.FIELDS})
        h[c.FIELDS[2]][0] = None
        cell = dict(latitude=25, longitude=-111, utc_offset_seconds=0,
                    hourly_units=dict(zip(c.FIELDS, ["km/h","°","km/h"])),hourly=h)
        rows = c.parse_run(json.dumps([cell]), init, panel)
        self.assertEqual(len(rows), 168)
        self.assertIsNone(rows[145][6])
        h[c.FIELDS[0]][10] = None
        with self.assertRaises(ValueError):
            c.parse_run(json.dumps([cell]), init, panel)

    def test_repeated_records_and_revisions(self):
        sample = b"station,valid,sknt,drct,gust\nMMLT,2026-12-14 01:41,5,110,M\n"
        with patch.object(c, "fetch", side_effect=[sample,sample,sample.replace(b",5,",b",7,")]):
            for day in range(3):
                c.save_obs(self.db, "IEM", {}, self.t+timedelta(days=day))
        self.assertEqual(3, self.db.execute("SELECT count(*) FROM raw").fetchone()[0])
        self.assertEqual(2, self.db.execute("SELECT count(*) FROM observation").fetchone()[0])
        speed, gust = self.db.execute("SELECT speed_kmh,gust_kmh FROM latest_observation").fetchone()
        self.assertAlmostEqual(speed, 7*1.852)
        self.assertIsNone(gust)
        c.verify(self.db)
        self.db.execute("UPDATE raw SET sha256='bad'")
        with self.assertRaises(ValueError):
            c.verify(self.db)

    def test_conflicting_duplicates(self):
        a = ("test", c.stamp(self.t), 3, None, None)
        self.assertEqual(c.clean([a,a],self.t), ([a],0))
        self.assertEqual(c.clean([a,a[:2]+(7,None,None)],self.t), ([],1))

    def test_no_record_on_failed_response(self):
        with patch.object(c, "fetch", return_value=b"<html>No data</html>"):
            with self.assertRaises(ValueError):
                c.save_obs(self.db, "IEM", {}, self.t)
        self.assertEqual(0, self.db.execute("SELECT count(*) FROM raw").fetchone()[0])


class Sites(unittest.TestCase):
    def test_catalog(self):
        row = dict(id="bc-demo",state="BC",coast="Gulf",lat="31",lon="-115",kind="dispersed",
                   name="Demo",precision="area",review="hold",fee_status="unknown",region="Test",
                   fee_detail="Unconfirmed",access_notes="Check access",overnight_evidence="Reported",
                   source_date="undated",source_url="https://example.org",check_url="",checked_on="2026-12-14")
        sites.validate(row)
        sites.validate(row | dict(forecast_point="rounded"))
        sites.validate(row | dict(shore="beach"))
        sites.validate(row | dict(access_alert="Confirm the gate before driving."))
        for change in [dict(forecast_point="exact"),dict(state="bc"),dict(shore="Gulf"),
                       dict(access_alert="A"*91),dict(access_alert="A\nB"),dict(access_alert=None),
                       dict(precision="exact"),dict(lon="31",lat="-115"),dict(fee_status="free"),
                       dict(source_url=""),dict(check_url="file:///invalid"),dict(overnight_evidence="")]:
            with self.assertRaises(ValueError):
                sites.validate(row | change)


if __name__ == "__main__":
    unittest.main()
