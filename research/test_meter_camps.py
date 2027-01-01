"""Synthetic station references and report clocks, with no personal observations."""
from datetime import datetime
import unittest

from meter_camps import HOUR, MINUTE, END, assign, calendar, match, summarize


class TestCampTiming(unittest.TestCase):
    def setUp(self):
        self.row = dict(camp=0,hour=datetime(2026,12,15,16),auto=45,blocked=False,
                        first="a",km=8,coastal=False,other="b",other_km=25)
        self.hour = self.row["hour"]
        self.index = {("b",self.hour):{40:"usable",50:"usable"}}
        self.first = {("b",self.hour,m):self.hour+m*MINUTE+6*HOUR for m in (40,50)}

    def test_clock_across_utc_midnight(self):
        north,south = (list(calendar(state)) for state in ("BC","BCS"))
        self.assertEqual(len(north),40)
        self.assertEqual(north[-1][1],datetime(2026,12,20))
        self.assertEqual(south[-1][1],north[-1][1]-HOUR)
        self.assertEqual(north[-1][0],south[-1][0])

    def test_reservation_precedes_all_choices(self):
        for mode in ("nearest","card","extra"):
            self.assertEqual(assign(dict(self.row,blocked=True),50,mode),(None,"reserved"))

    def test_qualification_is_before_matching(self):
        self.assertEqual(assign(self.row,25,"nearest"),(None,"flagged"))
        self.assertEqual(assign(self.row,25,"card"),("b","alternative"))
        row = dict(self.row,coastal=True,other_km=25.001)
        self.assertEqual(assign(row,25,"card"),("a","nearest"))
        self.assertEqual(assign(row,25,"extra"),(None,"not_offered"))
        self.assertEqual(assign(row,50,"card"),("b","alternative"))

    def test_ties_and_invalid_reports_never_expose_a_farther_match(self):
        r = match(self.index,self.first,"b",self.hour,45)
        self.assertTrue(r["equidistant"] and not r["matched"])
        for reason in ("ambiguous","missing_speed"):
            self.index["b",self.hour][45] = reason
            self.assertTrue(match(self.index,self.first,"b",self.hour,45)[reason])

    def test_delivery_clock_and_incomplete_followup(self):
        r = match(self.index,self.first,"b",self.hour,40)
        self.assertTrue(r["by_six"] and r["by_day"] and r["exact"] and r["stable"])
        self.first["b",self.hour,40] += MINUTE
        r = match(self.index,self.first,"b",self.hour,40)
        self.assertTrue(r["by_day"] and not r["by_six"])
        h = END-24*HOUR
        r = match({("a",h):{40:"usable"}},{("a",h,40):h+HOUR},"a",h,40)
        self.assertTrue(r["by_six"] and not r["full_day"] and not r["by_day"])

    def test_same_report_at_two_camps_is_one_station_hour(self):
        data = summarize({"b":{"agency":"SMN"}},[self.row,dict(self.row,camp=1)],self.index,self.first)
        pick = next(r for r in data["matches"] if r["radius_km"]==25 and r["mode"]=="card"
                    and r["rule"]=="reference")
        self.assertEqual((pick["matched"],pick["gained"],pick["lost"]),(2,2,0))
        self.assertEqual((pick["matched_camps"],pick["matched_station_hours"]),(2,1))
