"""Exercise the entire prospective protocol on an artificial station archive."""
from datetime import datetime, timedelta
import json
import sqlite3
import unittest
from unittest.mock import patch

import collect as c
import prospective as study
from quality import AUDIT_SCHEMA


class Prospective(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(c.SCHEMA+AUDIT_SCHEMA)
        # Same sector sizes as the protocol. Coordinates and measurements are synthetic.
        self.xy = dict(zip(study.SECTORS, [(32.,-115.),(30.,-115.),(30.,-114.),
                                            (24.,-112.),(24.,-111.3),(24.,-111.)]))
        panel = {k:dict(lat=lat,lon=lon,name=k,state="Demo") for k,(lat,lon) in self.xy.items()}
        c.record(self.db, "panel", b"panel", "synthetic",study.FIRST-timedelta(days=1),panel)
        frozen = patch.multiple(study, STATIONS=study.digest(self.xy), CELLS=study.digest(self.xy))
        frozen.start()
        self.addCleanup(frozen.stop)

    def reports(self, station, key, fetched, samples):
        lat,lon = self.xy[station]
        header = ["0","1","name,"+station,"state,Demo","4",f"lat,{lat}",f"lon,{lon}","7","8",
                  "id,fecha utc,rapidez de viento (km/h),dirección del viento,rapidez de ráfaga (km/h)"]
        raw = header + [f"1,{c.stamp(t)},{speed},20,25" for t,speed in samples]
        c.record(self.db,key,"\n".join(raw).encode(),"synthetic",fetched,{})

    def add_week(self, init, delay=7):
        key = "ifs/"+c.stamp(init)
        times = [init+timedelta(hours=lead) for lead in range(168)]
        cells = []
        for i,(station,(lat,lon)) in enumerate(self.xy.items()):
            hourly = {field:[value]*168 for field,value in zip(c.FIELDS,[12+i,20,25])}
            hourly["time"] = [t.isoformat(timespec="minutes") for t in times]
            cells.append(dict(location_id=i,utc_offset_seconds=0,latitude=lat,longitude=lon,
                              hourly_units=dict(zip(c.FIELDS,["km/h","°","km/h"])),hourly=hourly))
            obs_key = "obs/"+station+"/"+init.date().isoformat()
            self.reports(station,obs_key,init+study.WEEK,[(t+timedelta(seconds=4),11+i) for t in times])
        body = json.dumps(cells).encode()
        c.record(self.db,key,body,"synthetic",init+timedelta(hours=delay),{})
        self.db.executemany("INSERT INTO forecast VALUES(?,?,?,?,?,?,?,?,?,?)",
            (r+(key,) for r in c.parse_run(body,init,c.roster(self.db))))

    def test_enrollment_cutoffs_holdout_and_no_observation_reads(self):
        self.add_week(study.FIRST)
        self.add_week(study.FIRST+study.WEEK,delay=12)
        self.add_week(study.FIRST+2*study.WEEK)
        self.db.execute("UPDATE forecast SET cell_lat=27 WHERE init_utc=? AND lead_h=0",
                        (c.stamp(study.FIRST+2*study.WEEK),))
        self.db.set_authorizer(lambda op, table, *args:
            sqlite3.SQLITE_DENY if table=="observation" else sqlite3.SQLITE_OK)
        schedule = study.inventory(self.db,study.FIT_LOCK)
        self.assertEqual([x["status"] for x in schedule],
            ["eligible","late","grid_change","missing","excluded","pending","pending","pending","pending"])
        self.assertEqual(schedule[4]["init"],"2027-01-18T00:00:00")
        self.assertEqual(study.SCORE_LOCK,datetime(2027,3,1))
        with self.assertRaisesRegex(ValueError, "sealed"):
            study.score(self.db,schedule,self.xy,study.SCORE_LOCK-timedelta(seconds=1))
        with self.assertRaisesRegex(ValueError, "Refresh"):
            study.score(self.db,schedule,self.xy,study.SCORE_LOCK)

    def test_complete_run_including_one_missed_issue_and_late_revisions(self):
        for init, phase in study.calendar():
            if phase != "embargo":
                self.add_week(init, 13 if init==study.FIT_LOCK else 7)
        station = next(iter(study.SECTORS))
        for i,(init,lock) in enumerate(((study.FIRST,study.FIT_LOCK),
                                       (study.FIT_LOCK+study.WEEK,study.SCORE_LOCK))):
            key = f"obs/{station}/revision{i}"
            self.reports(station,key,lock,[(init+timedelta(hours=16,seconds=4),99)])
        now = study.SCORE_LOCK+timedelta(days=1)
        schedule = study.inventory(self.db,now)
        out = study.score(self.db,schedule,study.locations(self.db),now)
        json.dumps(out, default=c.stamp, allow_nan=False)
        self.assertEqual(len(out["training"]),1344)
        self.assertEqual(len(out["testing"]),1344)
        self.assertEqual(out["testing"][0]["observation_status"],"issue_late")
        self.assertAlmostEqual(out["training"][0]["observed"],11/study.KMH)
        self.assertAlmostEqual(out["testing"][336]["observed"],11/study.KMH)
        self.assertEqual(out["results"]["speed"]["raw"]["n"],1008)
        self.assertEqual(out["results"]["ranking"]["200"]["raw"]["n"],24)
        self.assertEqual(out["results"]["exclusions"]["decisions"],{"missing_forecast":8})
        self.assertEqual(out["transfer"]["north"]["comparisons"],6)
        self.assertEqual(out["reversals"]["usual_order"],24)
        self.assertEqual(out["transfer"]["south"]["comparisons"],18)
        self.assertEqual(len(out["transfer"]["north"]["issues"]),4)

    def test_latest_conflict_and_later_hold_cannot_reweight_transferred_predictions(self):
        for init, phase in study.calendar():
            if phase != "embargo":
                self.add_week(init)
        now = study.SCORE_LOCK+timedelta(days=1)
        t = study.FIT_LOCK+timedelta(hours=16,seconds=4)
        station = next(iter(study.SECTORS))
        self.reports(station,"obs/"+station+"/conflict",study.SCORE_LOCK-timedelta(days=1),
                     [(t,12),(t,13)])
        self.reports(station,"obs/"+station+"/after",study.SCORE_LOCK,[(t,12)])
        schedule = study.inventory(self.db,now)
        first = study.score(self.db,schedule,self.xy,now)
        self.assertEqual(first["testing"][0]["observation_status"],"ambiguous")
        self.assertEqual(first["transfer"]["north"]["comparisons"],8)
        self.db.execute("INSERT INTO station_holds VALUES ('LA_PAZ',?,'conflict')",(c.stamp(now),))
        rerun = study.score(self.db,schedule,self.xy,now)
        self.assertEqual(rerun["blocked_donor_sectors"],["south"])
        self.assertEqual(rerun["transfer"]["north"]["comparisons"],0)
        self.assertEqual(rerun["transfer"]["south"]["comparisons"],8)
        self.assertEqual(rerun["results"]["local"]["ranking"]["200"]["raw"]["n"],16)
        self.assertEqual(rerun["reversals"]["usual_order"],16)

    def test_transfer_needs_no_local_observation_history(self):
        for init, phase in study.calendar():
            if phase != "embargo":
                self.add_week(init)
        now = study.SCORE_LOCK
        self.reports("LA_PAZ","obs/LA_PAZ/after",now,[])
        self.db.execute("DELETE FROM raw WHERE key GLOB 'obs/SANQUINTIN/*' AND fetched_utc<?",
                        (c.stamp(study.FIT_LOCK),))
        out = study.score(self.db,study.inventory(self.db,now),self.xy,now)
        self.assertNotIn("SANQUINTIN",out["results"]["eligible"])
        self.assertEqual(out["results"]["ranking"]["200"]["raw"]["n"],24)
        self.assertEqual(out["transfer"]["north"]["hours"],672)
        self.assertEqual(out["transfer"]["north"]["comparisons"],8)

    def test_normalization_drift_and_future_refresh(self):
        self.add_week(study.FIRST)
        now = study.SCORE_LOCK
        schedule = study.inventory(self.db,now)
        self.reports("LA_PAZ","obs/LA_PAZ/later",now+timedelta(seconds=1),[])
        with self.assertRaisesRegex(ValueError,"Refresh"):
            study.score(self.db,schedule,self.xy,now)
        self.db.execute("UPDATE forecast SET speed_kmh=speed_kmh+1 WHERE lead_h=17")
        with self.assertRaisesRegex(ValueError,"archived response"):
            study.score(self.db,schedule,self.xy,now+timedelta(seconds=1))

    def test_changed_roster_is_unavailable(self):
        self.db.execute("UPDATE raw SET info=replace(info, '32.0', '31.9') WHERE key='panel'")
        with self.assertRaisesRegex(ValueError,"coordinates"):
            study.locations(self.db)
