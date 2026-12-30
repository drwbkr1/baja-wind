"""Synthetic checks for the December display replay. No atlas required."""
from datetime import datetime
import unittest

from early_wind import active, compare, first_pair, HOUR


class EarlyWind(unittest.TestCase):
    def test_latest_usable_receipt(self):
        earlier = dict(init="2026-12-19T00:00:00Z", fetched="2026-12-19T07:30:00Z")
        later = dict(init="2026-12-19T12:00:00Z", fetched="2026-12-19T20:03:00Z")
        files = [later, None, earlier]
        self.assertIsNone(active(files, datetime(2026, 12, 19, 7)))
        self.assertIs(active(files, datetime(2026, 12, 19, 20)), earlier)
        self.assertIs(active(files, datetime(2026, 12, 19, 20, 3)), later)
        self.assertIsNone(active(files, datetime(2026, 12, 20, 12)))

    def test_no_rounding_or_skipping(self):
        values = [dict(score=x) for x in [75, 80, 79.99, 79.98, 50]]
        self.assertIsNone(first_pair(values[:3]))
        self.assertIs(first_pair(values), values[2])

    def test_earliest_peak_and_a_pair_crossing_the_end_of_daytime(self):
        now = datetime(2026, 12, 19, 20)
        init = "2026-12-19T12:00:00Z"
        series = dict(lat=0, lon=1, speed=[0]*216, gust=[0]*216)
        # The visible 21 samples are indices 8 to 28. Ignore both neighbors.
        for i in (7, 29):
            series["gust"][i] = 60*1.609344
        series["speed"][12:14] = [10*1.609344]*2
        series["gust"][13:15] = [25*1.609344]*2
        raw = dict(init=init, hours=216, data={"b":series})
        low = dict(time="2026-12-20T00:00:00Z", speed=10, gust=0, score=75)
        peak = dict(time="2026-12-20T01:00:00Z", speed=10, gust=25, score=65)
        row = dict(init=init, target="b", cell="0,1", count=21, dayMax=0,
                   until="2026-12-20T17:00:00Z", daytime=None, low=low, peak=peak)
        key, (values, day_pair, full_pair, higher) = compare(row, raw, now)
        self.assertEqual(key, ((0,1), init, now))
        self.assertEqual((len(values), day_pair, full_pair, higher), (21, False, True, True))
        for changes in [dict(cell="1,0"), dict(daytime=low), dict(peak=values[6]), dict(low=None)]:
            with self.assertRaises(ValueError):
                compare({**row, **changes}, raw, now)
        with self.assertRaises(ValueError):
            compare(row, raw, now+HOUR)
