"""Small synthetic forecasts, without the private roster."""
import unittest
from outing_days import count, summarize


class OutingDays(unittest.TestCase):
    def test_first_morning_only_and_no_bridging_across_midnight(self):
        a = [80,80,79.999,80,50,80,80,80]
        b = [86,81,70,70,70,70,70,70]
        self.assertEqual(count([a,b],9),dict(hour=9,days=[2,1,0],split=[0,0,1],hours=8))
        self.assertEqual(count([a,b],12),dict(hour=12,days=[2,1,0],split=[0,0,1],hours=6))
        self.assertEqual(count([a,b],17),dict(hour=17,days=[1,0,0],split=[0,0,0],hours=2))

    def test_enough_total_hours_can_hide_a_lost_day(self):
        here = count([[80]*3+[60]*5,[40]*8],9)
        there = count([[80,50]*4]*2,9)
        r = dict(start=1,origin='start',ranked=[dict(target='end',cells=(1,2))])
        result = summarize([(here,there,r),(here,here,r)],2,1)
        self.assertEqual(result["pairs"],2)
        self.assertEqual(result["enough"],1)
        self.assertEqual(result["split_move"],1)
        self.assertEqual(result["fewer"],1)
        self.assertEqual(result["lost_edge"],1)

    def test_no_missing_hours_or_invalid_setup(self):
        x = [80]*8
        for bad in (8,13.5,18):
            with self.assertRaises(ValueError):
                count([x,x],bad)
        for day in (x[1:],x+[90],[float("nan")]*8,[101]*8):
            with self.assertRaises(ValueError):
                count([x,day],12)
