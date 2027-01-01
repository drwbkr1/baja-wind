"""Invented whole-hour comparisons, without campsite or forecast files."""
import unittest

from home_hours import classify, summarize, TIMES


class HomeHoursTest(unittest.TestCase):
    def test_cutoff_includes_last_passing_time(self):
        times = [(12,10),(13,9),(14,8),(15,7),(16,7),(17,6)]
        row = classify(7,times)
        self.assertEqual((row["state"],row["cutoff"],row["least"],row["best"]),
                         ("conditional",12,-1,3))
        self.assertEqual(classify(7,times[1:])["state"],"short")
        self.assertEqual(classify(3,times)["state"],"enough")

    def test_same_total_can_hide_different_plans(self):
        good = classify(4,[(12,7),(17,5)])
        short = classify(5,[(12,7),(17,5)])
        rows = summarize([None,[dict(good,state="daytime"),good,good,short,short],
                          [short,short,short,good,good]])
        self.assertEqual(len(rows),len(TIMES))
        for r in rows:
            self.assertEqual((r["warnings"],r["conditional"],r["short"]),(1,1,1))
        self.assertEqual(rows[0]["daytime_short"],1)
        self.assertEqual(rows[0]["daytime_short_with_hours"],1)
        self.assertIsNone(rows[0]["lost"])
        self.assertIsNone(rows[1]["daytime_short"])
        self.assertEqual((rows[3]["lost"],rows[3]["gained"],rows[3]["rose"],rows[3]["fell"]),
                         (1,1,1,1))
