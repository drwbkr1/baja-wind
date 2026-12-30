"""Synthetic interval tests for the fixed December clocks."""
import unittest
from datetime import datetime
from daylight_gap import scenarios, HOUR

DATE = datetime(2026,12,20)


def cases(start, end, missing, west=8):
    return {r["local_hour"]:r for r in scenarios(start,end,missing,"test",west)}


class DaylightTests(unittest.TestCase):
    def test_midnight_utc_cuts_off_last_hour_only_in_north(self):
        start,end = DATE+HOUR, DATE+26*HOUR
        north, south = [cases(start,end,[(start,end)],west) for west in (8,7)]
        self.assertEqual(north["none"]["missing_s"],8*3600)
        self.assertEqual(north[9]["restored_s"],7*3600)
        self.assertEqual(south[9]["restored_s"],8*3600)
        self.assertEqual(north[12]["restored_s"],5*3600)
        # Midnight UTC is still 4 PM on the preceding date in BC.
        self.assertEqual(cases(DATE,end,[(DATE,end)])["none"]["missing_s"],9*3600)

    def test_one_success_can_cover_two_gaps_on_one_date(self):
        gaps = [(DATE+17*HOUR,DATE+18*HOUR),(DATE+19*HOUR,DATE+23*HOUR)]
        rows = cases(DATE,DATE+24*HOUR,gaps)
        self.assertEqual(rows["none"]["affected_dates"],1)
        self.assertEqual(rows[9]["downloads"],1)
        self.assertEqual(rows[9]["missing_s"],0)
        self.assertEqual(rows[12]["restored_s"],3*3600)
        self.assertEqual(rows[12]["longest_gap_daytime_s"],3600)
        self.assertEqual(rows[12]["other_gaps_daytime_s"],3600)

    def test_no_early_download_and_empty_gaps(self):
        end = DATE+21*HOUR
        for gaps in ([], [(DATE+18*HOUR,DATE+20*HOUR)]):
            rows = cases(DATE+17*HOUR,end,gaps)
            self.assertEqual(rows["none"]["daytime_s"],4*3600)
            self.assertTrue(all(r["downloads"]==r["restored_s"]==0 for r in rows.values()))

    def test_dont_count_time_outside_study(self):
        start, end = DATE+19*HOUR,DATE+22*HOUR
        rows = cases(start,end,[(start,end)])
        self.assertEqual(rows[9]["missing_s"],3*3600)
        self.assertEqual(rows[12]["missing_s"],3600)
        self.assertEqual(rows[16]["downloads"],0)
