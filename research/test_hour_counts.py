"""Small examples use synthetic scores only."""
import unittest
from hour_counts import measure, summarize


class HourCounts(unittest.TestCase):
    def test_no_rounding_before_count_or_mean(self):
        r = measure([79.999]*16,[80]*16)
        self.assertEqual(r["counts"],[[16,16],[0,16],[0,0]])
        self.assertAlmostEqual(r["averages"][0],79.999)
        self.assertEqual(r["noon"],13)
        self.assertTrue(r["loose"] and r["strict"])

    def test_only_first_morning_at_destination_is_lost(self):
        r = measure([80,80]+[65]*14, [81,60,81,81,60,60,60,60]*2)
        self.assertEqual((r["gain"],r["noon"]),(4,2))
        self.assertFalse(r["loose"])
        self.assertTrue(r["strict"])
        self.assertFalse(measure([50]*16,[81]+[40]*15)["strict"])

    def test_more_hours_can_have_a_lower_average(self):
        r = measure([79]*16,[80]*8+[50]*8)
        self.assertGreater(r["averages"][0],r["averages"][1])
        self.assertEqual(r["gain"],8)
        example = dict(days=2,kind="stay",route=(1,2),cells=(1,3),start=0,
                       misses=["daytime"],first=True,**r)
        rows = [example,dict(example,first=False),dict(example,misses=["general"]),
                dict(days=2,kind="watch",first=True)]
        both,first = summarize(rows)[:2]
        self.assertEqual((both["positive"],both["explained"],both["flat_or_lower"]),(3,2,2))
        self.assertEqual((both["dates"],both["routes"],both["cells"]),(1,1,1))
        self.assertEqual((first["explained"],first["either"],first["watch"]),(1,1,1))

    def test_invalid_slots_cannot_enter(self):
        for invalid in (None, -1,101,float("nan"),float("inf")):
            with self.assertRaises((ValueError, TypeError)):
                measure([invalid]+[70]*15,[80]*16)
        for n in (0,8,15,17,64):
            with self.assertRaises(ValueError):
                measure([70]*n,[80]*n)
        with self.assertRaises(ValueError):
            measure([70]*16,[80]*24)
