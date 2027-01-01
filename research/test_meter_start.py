"""Synthetic comparisons with a fixed station chosen before setup."""
from datetime import datetime
import unittest

from meter_camps import HOUR, MINUTE
from meter_start import paired, summarize


class MeterStartTest(unittest.TestCase):
    def test_later_match_is_for_the_original_station(self):
        h = datetime(2026,12,15,20)
        panel = {"a":{"agency":"SEMAR"}, "b":{"agency":"SMN"}}
        row = dict(camp=0, hour=h, auto=45, first="a", km=8, coastal=False,
                   other="b", other_km=25, blocked=False)
        index = {("a",h):{45:"usable"}, ("b",h+HOUR):{40:"usable",50:"usable"}}
        first = {(k,t,m):t+HOUR for (k,t),reports in index.items() for m in reports}
        auto, ref = summarize([{"state":"BC"}], panel, [row,dict(row,blocked=True)], index, first)
        self.assertEqual((auto["minute"],auto["neither"],auto["offered"]),(45,1,1))
        self.assertEqual((ref["minute"],ref["later_only"],ref["paired"]),(40,1,1))

    def test_utc_midnight_does_not_extend_the_local_window(self):
        # Same UTC hour. A southern 4 PM plan must stop here, a northern 3 PM can shift.
        h = datetime(2026,12,15,23)
        row = dict(camp=0, hour=h, auto=40, first="a", km=8, coastal=True,
                   other=None, blocked=False)
        index = {("a",h):{40:"usable"}, ("a",h+HOUR):{40:"usable"}}
        first = {("a",t,40):t+HOUR for _,t in index}
        for r in summarize([{"state":"BC"},{"state":"BCS"}], {"a":{"agency":"SMN"}},
                           [row,dict(row,camp=1)], index, first):
            self.assertEqual((r["offered"],r["paired"],r["both"]),(2,1,1))
            self.assertEqual((r["last_hour"],r["last_matched"]),(1,1))
            self.assertEqual(r["shared_station_hours"],0)

    def test_overlap_and_receipts_do_not_count_camps_as_stations(self):
        h = datetime(2026,12,15,17)
        group = [("a",h,9), ("a",h,9), ("a",h+HOUR,10), ("a",h+2*HOUR,11)]
        index = {("a",h):{40:"usable"}, ("a",h+HOUR):{40:"usable"}}
        first = {("a",h,40):h+6*HOUR+40*MINUTE, ("a",h+HOUR,40):h+7*HOUR+41*MINUTE}
        r = paired(index,first,group,40)
        self.assertEqual((r["both"],r["earlier_only"],r["neither"]),(2,1,1))
        self.assertEqual((r["earlier_by_six"],r["later_by_six"]),(2,0))
        self.assertEqual((r["earlier_station_hours"],r["later_station_hours"],
                          r["shared_station_hours"]),(2,1,1))
