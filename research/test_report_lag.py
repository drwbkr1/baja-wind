"""Report clock boundaries, collector behavior and the public comparison."""
from contextlib import closing, redirect_stdout
import csv
from datetime import datetime,timedelta
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import collect
import inspect_archive
import report_clock as clock
import report_lag as study


class ReportClock(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,17,19)

    def file(self,lag,days=0):
        t = self.now-timedelta(days=days)
        data = dict(rows=1,latest=collect.stamp(t-timedelta(seconds=lag)))
        return ("obs/A/"+t.date().isoformat(),collect.stamp(t),json.dumps(data))

    def test_lag_belongs_to_the_file(self):
        current = self.file(21600)
        self.assertEqual(clock.inspect_file([current],self.now+timedelta(days=2))["state"],"within")
        crossed = clock.inspect_file([self.file(21601)],self.now)
        self.assertEqual(crossed["state"],"delayed")
        self.assertIsNone(crossed["advance"])
        self.assertIn("Lag 6h 00m 01s"," ".join(clock.lines({"A":crossed})))

    def test_stalled_or_advanced_is_separate_from_age(self):
        for now,change in ((23500,"later"),(86460,"unchanged"),(86500,"earlier")):
            record = clock.inspect_file([self.file(now),self.file(60,1)],self.now)
            self.assertEqual((record["state"],record["advance"]),("delayed",change))
        self.assertEqual(clock.inspect_file([self.file(0),self.file(30)],self.now)["state"],"invalid")

    def test_clock_quality_and_holds(self):
        def case(data):
            record = (*self.file(0)[:2],data)
            return clock.inspect_file([record],self.now)["state"]
        for data in ("not JSON","[]",'{"rows":1,"latest":null}',
                     '{"rows":0,"latest":"2026-12-17T17:00:00"}',
                     '{"rows":1,"latest":"2026-12-17T17:00:00Z"}'):
            self.assertEqual(case(data),"invalid")
        self.assertEqual(case('{"rows":0,"latest":null}'),"empty")
        self.assertEqual(clock.inspect_file([],self.now)["state"],"missing")
        self.assertEqual(clock.inspect_file([self.file(-1)],self.now)["state"],"future")
        self.assertEqual(clock.inspect_file([self.file(0)],self.now-study.HOUR)["state"],"invalid")
        results = clock.snapshot(None,["A"],{"A":{}},{"A"},self.now)
        self.assertEqual(results,{"A":{"state":"held"}})
        self.assertFalse(clock.advisories(results))
        with sqlite3.connect(":memory:") as db:
            self.assertEqual(clock.snapshot(db,["A"],{"A":{}},{},self.now)["A"]["state"],"invalid")
        db.close()

    def test_advisory_does_not_force_an_error_or_duplicate_request(self):
        with TemporaryDirectory() as tmp, closing(collect.connect(Path(tmp))) as db:
            folder = Path(tmp)
            source = dict(name="A",state="BC",lat=30,lon=-115)
            with db:
                collect.record(db,"panel",b"panel","local",self.now,{"A":source})
                db.execute("CREATE TABLE settings (key TEXT PRIMARY KEY,value TEXT)")
                db.execute("INSERT INTO settings VALUES ('first','2026-12-17T12:00:00')")
                collect.record(db,"ifs/2026-12-17T12:00:00",b"test","local",self.now,{})
                collect.record(db,"obs/IEM/2026-12-17",b"test","local",self.now,{})
            body = ("Report\n\nStation,A\nState,BC\nTown,Test\nLatitude,30\nLongitude,-115\nElevation,5\n\n"
                    "Local,Fecha UTC,Rapidez de viento (km/h),Rapidez de ráfaga (km/h),Dirección del viento\n"
                    "local,2026-12-17 12:00:00,5,12,20\n").encode()
            log = io.StringIO()
            with patch.object(collect,"CORE",["A"]),patch.object(collect,"AIRPORTS",[]), \
                 patch.object(collect,"now",return_value=self.now),redirect_stdout(log), \
                 patch.object(collect,"fetch",return_value=body) as fetch:
                self.assertEqual(collect.collect(db,folder),0)
                self.assertEqual(collect.collect(db,folder),0)
                status = json.loads((folder/"status.json").read_bytes())
                self.assertEqual(status["core_flags"],[])
                self.assertEqual(status["core_report_advisories"]["A"]["lag_seconds"],25200)
                self.assertEqual(json.loads(log.getvalue().splitlines()[-1])["core_report_advisories"],
                                 status["core_report_advisories"])
                before = db.total_changes
                self.assertEqual(inspect_archive.main(["--check","--folder",tmp]),0)
                self.assertIn("1 over 6 h behind",log.getvalue())
                self.assertEqual(db.total_changes,before)
                self.assertEqual(fetch.call_count,1)

    def test_newer_accepted_file_clears_delay_and_hold_overrides_it(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(collect.SCHEMA)
            def add(file):
                db.execute("INSERT INTO raw(key,fetched_utc,info,url,compressed,sha256) VALUES (?,?,?,'',X'00','')",file)
            def view(blocked=()):
                return clock.snapshot(db,["A"],{"A":{}},blocked,self.now)
            add(self.file(7*3600,1))
            self.assertEqual(clock.advisories(view())["A"]["state"],"delayed")
            self.assertEqual(view(["A"])["A"]["state"],"held")
            add(self.file(30))
            self.assertEqual(view()["A"]["advance"],"later")
            self.assertFalse(clock.advisories(view()))

    def test_current_speed_coverage_changes_between_downloads(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(collect.SCHEMA)
            boundary = collect.stamp(self.now-24*study.HOUR)
            now = collect.stamp(self.now)
            future = collect.stamp(self.now+study.HOUR)
            db.executemany("INSERT INTO observation VALUES (?,?,?,NULL,NULL,?)",[
                ("A",boundary,0,"v1"),("B",now,7,"v1"),("B",now,None,"v2"),
                ("C",future,9,"v1"),("D",now,9,"v1"),("E",now,9,"v1")])
            def view(t):
                return inspect_archive.current_speed_times(db,"ABCD","ABCDE",{"D"},t)
            self.assertEqual(view(self.now),{"A":boundary,"B":None,"C":None})
            self.assertIsNone(view(self.now+timedelta(seconds=1))["A"])
            self.assertEqual(view(self.now+study.HOUR)["C"],future)


class LagReplay(unittest.TestCase):
    def test_follow_up_must_exist(self):
        t = datetime(2026,12,14,23,59)
        slots = study.window(t)
        self.assertEqual(slots[0],datetime(2026,12,15))
        self.assertEqual(study.window(slots[0])[0],slots[1])
        end = slots[-1]+study.HOUR
        for values,expected in ((set(),"empty"),(set(slots[1:]),"partial"),(set(slots),"full")):
            self.assertEqual(study.follow(t,end,values),expected)
            self.assertEqual(study.follow(t,end-timedelta(seconds=1),values),"unresolved")

    def test_conflict_invalidates_only_that_minute(self):
        t = datetime(2026,12,15)
        fetched = t+study.HOUR
        ok = (0,None,None)
        events = {t:{t:{fetched:{ok},fetched+study.HOUR:{(None,0,None)}}}}
        self.assertFalse(study.usable_hours(events))
        events[t][t] = {fetched:{ok,(1,None,None)}}
        self.assertFalse(study.usable_hours(events))
        events[t][t] = {t-timedelta(seconds=1):{ok},fetched:{ok}}
        self.assertFalse(study.usable_hours(events))
        t2 = t+timedelta(minutes=20)
        events[t2] = {t2:{fetched:{ok}}}
        self.assertEqual(study.usable_hours(events),{t})
        events[t2][t2+timedelta(seconds=1)] = {fetched:{ok}}
        self.assertFalse(study.usable_hours(events))

    def test_status_and_report_are_different_clocks(self):
        t = datetime(2026,12,18)
        speeds = {t:None,t-24*study.HOUR:0,t-48*study.HOUR:1}
        self.assertEqual(study.status(speeds,t)["status"],"recent")
        self.assertEqual(study.status(speeds,t+timedelta(seconds=1))["status"],"no_recent_speed")
        del speeds[t-48*study.HOUR]
        self.assertEqual(study.status(speeds,t)["status"],"all_zero")

    def test_public_denominators(self):
        def read(key):
            with (study.HERE/"summary"/("report_lag_"+key+".csv")).open(encoding="utf8",newline="") as f:
                return list(csv.DictReader(f))
        rows = read("windows")
        self.assertEqual(len(rows),90)
        for row in rows:
            self.assertEqual(sum(int(row[k]) for k in ("empty","partial","full","unresolved")),
                             int(row["downloads"]))
        for sample,n in (("same",7),("different",7),("other",28),("without_gap",35),("all",42)):
            for rule in study.RULES:
                selected = [r for r in rows if (r["sample"],r["rule"])==(sample,rule)]
                self.assertEqual(sum(int(r["downloads"]) for r in selected),n)
        results = {r["rule"]:r for r in read("detection")}
        self.assertEqual(int(results["over_6h"]["lead_seconds"]),73126)
        self.assertEqual(int(results["no_advance"]["lead_seconds"]),0)
        self.assertEqual(int(results["over_6h"]["before"]),1)


if __name__=="__main__":
    unittest.main()
