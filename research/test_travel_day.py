"""Portable travel date checks using synthetic hours and public counts."""
import csv
from itertools import product
import unittest

import travel_day as study


def days(*slots):
    return [(0,0,values) for values in slots]


class TravelDay(unittest.TestCase):
    def test_hold_calendar_and_reset_at_tie(self):
        home = days([9,10],[],[11],[])
        away = days([9,12],[9,10],[],[14])
        self.assertEqual(study.trial(home,away,12),[-1,1,4])
        self.assertEqual(study.trial(home,away,17),[-2,0,0])
        self.assertEqual(study.trial(home,away,9),[0,2,2])

    def test_gains_include_setup_hour_and_no_earlier_slot(self):
        hours = range(9,17)
        home,away = days(hours,[]),days(hours,hours)
        for h in range(9,18):
            self.assertEqual(study.trial(home,away,h),[9-h,17-h,2 if h<17 else 0])
        for bad in (8,18,9.5):
            with self.assertRaises(ValueError):
                study.trial(home,away,bad)

    def test_public_coverage_and_signs(self):
        with study.OUTPUT.open(encoding="utf8",newline="") as f:
            rows = [{k:v if k=="kind" else int(v) for k,v in r.items()} for r in csv.DictReader(f)]
        self.assertEqual(len(rows),216)
        seen = {}
        for r in rows:
            key = tuple(r[k] for k in ("days","first","kind","setup"))
            self.assertNotIn(key,seen)
            seen[key] = r
            self.assertLessEqual(r["behind"]+r["tied"],r["positive"])
            self.assertLessEqual(r["positive"],r["comparisons"])
            self.assertLessEqual(r["behind_enough"],min(r["enough"],r["behind"]))
            self.assertLessEqual(r["enough"],r["positive"])
            self.assertTrue(0<=r["cells"]<=r["routes"]<=r["behind"])
            self.assertLessEqual(r["dates"],r["behind"])
            self.assertLessEqual(r["lead_day_two"],r["behind"])
            self.assertLessEqual(r["lead_last"],r["behind"])
        for n,first in product(study.LENGTHS,(0,1)):
            for kind in ("stay","move"):
                seq = [seen[n,first,kind,h] for h in study.HOURS]
                self.assertEqual(len({s["comparisons"] for s in seq}),1)
                for col in ("positive","enough"):
                    counts = [s[col] for s in seq]
                    self.assertEqual(counts,sorted(counts,reverse=True))
            for h in study.HOURS:
                self.assertEqual(sum(seen[n,first,k,h]["comparisons"] for k in ("stay","move")),
                                 288 if first else 480)
        noon = seen[5,0,"move",12]
        self.assertEqual([noon[k] for k in ("comparisons","behind","tied","enough")],[33,12,16,33])


if __name__=="__main__":
    unittest.main()
