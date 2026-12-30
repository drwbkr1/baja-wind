"""Synthetic gust labels and independent local clocks, without the private archive."""
from datetime import datetime, timezone
from itertools import product
import unittest

from gust_timing import contrast, measure, overnight


class GustTiming(unittest.TestCase):
    def test_exact_rolling_maxima_never_trigger(self):
        # Five underlying hours suffice to build three consecutive maxima.
        for raw in product([0, 7.6, 18], repeat=5):
            values = [max(raw[i:i+3]) for i in range(3)]
            self.assertEqual(contrast(values, 1), (False, False))

    def test_uses_both_sides_and_exact_mph_boundary(self):
        self.assertEqual(contrast([12, 13, 12], 1), (True, False))
        self.assertEqual(contrast([10, 13.609344, 12], 1), (True, True))
        self.assertEqual(contrast([12, 13.609343, 10], 1), (True, False))
        self.assertEqual(contrast([12, 12, 0], 1), (False, False))
        self.assertEqual(contrast([0, 12, 12], 1), (False, False))

    def test_absent_or_invalid_samples_are_not_zero(self):
        for values, h in (([0, 5, 1], 0), ([0, 5, 1], 2), ([0, 1, None], 1),
                          ([-1, 0, 1], 1), ([0, True, 0], 1), ([0, float("nan"), 1], 1)):
            with self.assertRaises(ValueError):
                contrast(values, h)

    def test_morning_rollover_and_earliest_tie(self):
        local = datetime(2026, 12, 28)
        gusts = [0]*216
        gusts[9] = gusts[17] = gusts[34] = 50
        gusts[18] = gusts[33] = 40
        self.assertEqual(overnight(gusts, local, 8), (9, 1, 1))
        self.assertEqual(overnight(gusts, local, 9), (18, 16, 2))
        self.assertEqual(overnight(gusts, local, 17), (18, 16, 2))
        self.assertEqual(overnight(gusts, local, 18), (33, 15, 1))
        gusts[19] = None
        with self.assertRaises(ValueError):
            overnight(gusts, local, 18)

    def example(self):
        sites = [dict(id=k, state="BCS" if k == "c" else "BC") for k in "abc"]
        gusts = [None]+[0]*215
        for h in (2, 4, 13, 22, 89, 91):
            gusts[h] = 20 if h == 13 else 10
        run = dict(init="2026-12-20T12:00:00Z", fetched="2026-12-20T18:45:10Z",
                   data={k:dict(lat=25, lon=-110, gust=gusts.copy()) for k in "abc"})
        epoch = int(datetime(2026, 12, 20, 12, tzinfo=timezone.utc).timestamp())*1000
        rows = [[epoch+h*3600000, gusts[h]/1.609344, 16, 1] for h in (22, 22, 13)]
        return sites, run, rows

    def test_one_grid_and_two_clocks_with_lead_boundaries(self):
        sites, run, rows = self.example()
        summary, grids, affected = measure(sites, run, rows)
        self.assertEqual(grids, affected)
        self.assertEqual(summary, dict(points=1, affected=1, hours=86, peaks=4, margin=4,
                                       nights=2, tied=0, night_peaks=2, night_margin=2))
        # Shared coordinates must also agree outside the selected night.
        run["data"]["a"]["gust"][13] = 0
        with self.assertRaisesRegex(ValueError, "Grid conflict"):
            measure(sites, run, rows)

    def test_endpoint_peak_has_a_neighbor_outside_the_night(self):
        sites, run, rows = self.example()
        run["data"]["c"]["gust"][12] = 21
        summary, _, _ = measure(sites[2:], run, rows[2:])
        self.assertEqual(summary["night_peaks"], 0)

    def test_reject_changed_browser_time_value_length_or_tie_count(self):
        for field in range(4):
            sites, run, rows = self.example()
            rows[0][field] += 1
            with self.assertRaisesRegex(ValueError, "shortcut disagrees"):
                measure(sites, run, rows)


if __name__ == "__main__":
    unittest.main()
