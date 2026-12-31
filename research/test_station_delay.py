"""Public tests use invented timestamps, conflicts and reports."""
import csv
import unittest
from datetime import timedelta
from unittest.mock import patch

import station_delay as audit


class DelayedReports(unittest.TestCase):
    def test_filter_dates_before_reading_wind(self):
        t = audit.FIRST
        source = "\n".join(["header"]*10+["a,2026-12-17T00:40:00,wanted",
            "b,2026-12-17T02:40:00,other","c,2026-12-21T00:40:00,excluded"])
        with patch.object(audit.collect,"parse_sivea",return_value=[]) as parse:
            list(audit.select_reports(source.encode(),"s",{},{t}))
            body = parse.call_args.args[0]
            self.assertIn(b"wanted",body)
            self.assertNotIn(b"other",body)
            self.assertNotIn(b"excluded",body)
            with self.assertRaises(ValueError):
                list(audit.select_reports(source.encode(),"s",{},{audit.meter.CUTOFF}))

    def test_strict_cutoff_and_late_correction(self):
        hour = audit.FIRST
        valid = hour+timedelta(minutes=40)
        a,b,c = audit.CUTOFFS[:3]
        copies = [(a,(0,0,None)),(b,(None,0,None)),(c,(4,0,None)),(c,(2,0,None))]
        def result(cutoff):
            return audit.assess([hour],{hour:{40:{valid:copies}}},cutoff)[0]["reason"]
        self.assertEqual(result(a),"absent")
        self.assertEqual(result(b),"matched")
        self.assertEqual(result(c),"missing_speed")
        self.assertEqual(result(c+audit.HOUR),"ambiguous")

    def test_malformed_or_tied_reports_are_not_missing_timestamps(self):
        hour = audit.FIRST
        def reason(minutes):
            reports = {}
            for m,s in minutes:
                t = hour+timedelta(minutes=m,seconds=s)
                reports.setdefault(m,{})[t]=[(hour+audit.HOUR,(5,20,None))]
            return audit.assess([hour],{hour:reports},audit.CUTOFFS[0])[0]["reason"]
        self.assertEqual(reason([(39,0),(41,0)]),"equidistant")
        self.assertEqual(reason([(40,10),(40,11)]),"ambiguous")
        self.assertEqual(reason([(33,0)]),"outside")

    def test_changes_and_six_every_day(self):
        times = [audit.FIRST+i*audit.HOUR for i in range(40)]
        def row(i,minute):
            return dict(minute=minute,hour=times[i],reported=int(minute is not None),
                        reason="matched" if minute is not None else "absent")
        original = [row(i,None if i==9 else 40) for i in range(40)]
        updated = [row(i,None if i<3 else 45 if i==8 else 40) for i in range(40)]
        total = audit.summary("test",audit.CUTOFFS[0],updated,original)
        self.assertEqual((total["gained"],total["lost"],total["shifted"]),(1,3,1))
        self.assertEqual((total["six_daily"],total["passed"]),(4,0))
        with self.assertRaises(ValueError):
            audit.summary("test",audit.CUTOFFS[0],updated,original[::-1])

    def test_grouped_tables(self):
        def read(label):
            path = audit.HERE/"summary"/("station_delay_"+label+".csv")
            with path.open(encoding="utf8",newline="") as f:
                return list(csv.DictReader(f))
        trials = read("availability")
        self.assertEqual(len(trials),24)
        for r in trials:
            self.assertEqual(sum(int(r[k]) for k in ("absent",*audit.meter.REASONS)),int(r["hours"]))
            self.assertEqual(int(r["gained"])+int(r["lost"])+int(r["shifted"]),0)
            if r["reference"]=="gap":
                self.assertEqual((r["hours"],r["minutes"],r["absent"]),("24","0","24"))
        downloads = read("downloads")
        self.assertEqual(len(downloads),10)
        self.assertTrue(all(r["successes"]=="1" and r["errors"]=="0" for r in downloads))
        self.assertTrue(all(r["target_hours"]=="0" for r in downloads if r["reference"]=="same"))


if __name__=="__main__":
    unittest.main()
