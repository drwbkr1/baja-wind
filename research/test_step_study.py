"""Forecast spacing, sensitivity and pairing checks without the private archive."""
from datetime import date, timedelta
import unittest

from step_study import at, changes, checked, day, differences, GAPS, interpolate, longest


def grid():
    return dict(lat=26, lon=-112, speed=[0]*216, gust=[0]*216, direction=[0]*216)


class StepStudy(unittest.TestCase):
    def test_boundaries_and_missing_final_anchor(self):
        self.assertEqual(GAPS[91], (90,93))
        self.assertEqual(GAPS[143], (141,144))
        self.assertEqual(GAPS[145], (144,150))
        self.assertEqual(GAPS[209], (204,210))
        for h in (0,89,90,93,144,150,210):
            self.assertNotIn(h, GAPS)
        for h in (0,211,215):
            with self.assertRaises(ValueError):
                at(grid(), h, "gust")

    def test_chord_curve_overshoot_and_zero_floor(self):
        self.assertEqual(interpolate(0,3,6,9,.5), (4.5,4.5))
        self.assertEqual(interpolate(0,8,8,0,.5), (8,9))
        self.assertEqual(interpolate(12,0,0,12,.5), (0,0))
        self.assertEqual(list(differences([0,1,2,3,4,5,6], 0,6,2)), [(0,0,False)])

    def test_exact_half_kmh_counts_as_within_tolerance(self):
        # The corresponding subtraction in binary floats can exceed one half.
        values = [4.4,0,0,4.4,3.9,4.9,4.4,0,0,4.4]
        self.assertEqual(list(differences(values,0,9,3)), [(.5,.5,True),(.5,.5,True)])

    def test_vector_turn_uses_direction_wrap_and_cancellation(self):
        g = grid()
        g["speed"][144] = g["speed"][150] = 20
        g["direction"][150] = 180
        g["gust"][144],g["gust"][150] = 10,22
        self.assertEqual(at(g,147,"vector"), (0,16))
        g["direction"][144],g["direction"][150] = 350,10
        self.assertAlmostEqual(at(g,147,"vector")[0], 19.696155, places=5)
        self.assertEqual(at(g,147,"gust"), (0,16))
        self.assertEqual(at(g,147,"original"), (0,0))
        self.assertEqual(at(g,144,"vector"), (20,10))

    def test_slot_cutoff_and_tie(self):
        g = grid()
        g["gust"][154] = 36*1.609344
        main, general, slots = day(g,144,"original")
        self.assertAlmostEqual(main, 100-21/8)
        self.assertAlmostEqual(general, 100-.75*21/8)
        self.assertNotIn(10, slots)
        self.assertIn(10, day(g,144,"gust")[2])
        self.assertEqual(longest([9,10,13,14]), dict(start=9,end=11))
        self.assertIsNone(longest([]))

    def test_combines_only_matching_horizons(self):
        a,b = (26,"BC",0),(26,"BC",5)
        plans = {(5,1):("move",2), (5,2):("stay",2), (7,1):("watch",1)}
        other = {(5,1):("move",3), (5,2):("move",1), (7,1):("watch",1)}
        base = ({a:(96,[9,10]), b:(190,[11])}, plans)
        later = ({a:(96,[10,11]), b:(190,[])}, other)
        r = changes(base,later,5)
        self.assertEqual([r[k] for k in ("dates","gained","lost","stretch","switched","added")],
                         [1,1,1,1,1,1])
        self.assertEqual(changes(base,later,7)["lost"],2)
        with self.assertRaises(ValueError):
            changes(base, ({a:(96,[])},other), 5)

    def test_local_dates_and_plan_targets_are_checked(self):
        # 07:30 UTC is still the previous day in northern Baja in December.
        run = dict(init="2026-12-20T00:00:00Z", fetched="2026-12-20T07:30:00Z", data={"a":grid()})
        pool = {"a":dict(state="BC",lat=26,lon=-112,fee_status="free_reported")}
        dates = [(date(2026,12,20)+timedelta(days=i)).strftime("%b %d, %Y") for i in range(7)]
        days = [[8+24*i,100,100,8,dict(start=9,end=17)] for i in range(7)]
        plans = [[dates[:n], [], "watch", "a"] for n in (5,7)]
        rows = [dict(id="a",days=days,plans=plans)]
        self.assertEqual(checked(run,pool,"original",rows)[1][7,"a"], ("watch","a"))
        plans[0][-1] = "b"
        with self.assertRaisesRegex(ValueError,"search or drive"):
            checked(run,pool,"original",rows)
        pool["a"]["state"] = "BCS"
        with self.assertRaisesRegex(ValueError,"daily scores"):
            checked(run,pool,"original",rows)


if __name__ == "__main__":
    unittest.main()
