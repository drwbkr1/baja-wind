"""Synthetic cross-state clocks for the morning comparison, with no atlas files."""
from datetime import datetime, timedelta
import unittest

from morning import HOUR, compare, effects, slots


class Morning(unittest.TestCase):
    def setUp(self):
        self.date = datetime(2026,12,21)
        self.now = self.date+timedelta(hours=18,minutes=30)
        self.origin = dict(id="a",state="BC")
        self.target = dict(id="b",state="BCS")

        def issue(day, hour):
            def series(lon):
                return dict(lat=0, lon=lon, speed=[5*1.609344]*216, gust=[15*1.609344]*216)
            return dict(init=f"2026-12-{day}T{hour}:00:00Z", fetched=f"2026-12-{day}T{hour}:30:00Z",
                        data={"a":series(0),"b":series(1)}, hours=216)

        self.old = issue(20, "12")
        self.new = issue(21, "00")
        # The current 10 AM sample has already started. At 11 AM at the origin
        # and noon at the destination it is 19 UTC. The 80 threshold is inclusive.
        self.new["data"]["a"]["speed"][18] = 20*1.609344
        self.new["data"]["a"]["speed"][19] = 9*1.609344
        self.new["data"]["b"]["speed"][19:21] = [10*1.609344]*2
        self.row = dict(cells=["0,0","0,1"], first=[11,12], elapsed=2, counts=[40,37,38,38,35],
                        change=dict(hour=12,initial=-3,remaining=-1,updated=-3,revision=-2))

    def check(self, **changes):
        return compare({**self.row,**changes}, self.origin, self.target,
                       self.old, self.new, self.date, self.now)

    def test_intervals_and_units(self):
        k, counts = self.check()
        self.assertEqual(k[-2:], (self.date+17*HOUR, self.date+19*HOUR))
        self.assertEqual(effects({k:counts})["cancel"],1)
        day = slots(self.new,self.origin,self.date,9,(0,0))
        self.assertEqual(day[self.date+19*HOUR],80)
        self.assertNotIn(self.date+25*HOUR, day)

    def test_alignment_and_receipt_guards(self):
        for changes in [dict(cells=["0,0","0,0"]), dict(first=[11,11]), dict(elapsed=1),
                        dict(counts=[40,37,38,38,36]), dict(change={})]:
            with self.assertRaises(ValueError):
                self.check(**changes)
        self.new["fetched"] = "2026-12-21T18:30:01Z"
        with self.assertRaises(ValueError):
            self.check()
        self.new["fetched"] = "2026-12-21T18:30:00Z"
        self.check()
        self.new["data"]["b"]["lon"] = 2
        with self.assertRaises(ValueError):
            self.check()

    def test_time_and_wind_can_cross_the_threshold_in_opposite_directions(self):
        results = effects({1:(6,10,5,6,10),2:(6,10,6,5,10),3:(6,10,5,5,10)})
        self.assertEqual(results,dict(time_up=2,time_same=1,wind_up=1,wind_same=1,
                                      wind_down=1,opposite=1,cancel=1,time_cross=2,
                                      wind_cross_up=1,wind_cross_down=1))
