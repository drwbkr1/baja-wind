"""Synthetic checks for timing, missing receipts and paired follow-ups."""
from datetime import date
import unittest

from repeat_study import counts, days, triplets


class Repeat(unittest.TestCase):
    def test_missing_cycle_cannot_be_skipped_or_replaced(self):
        a,b,c,d,e,f = [dict(fetched=str(n)) for n in range(6)]
        self.assertEqual(triplets([a,b,c,None,d,e,f]),[1,5])
        self.assertEqual(triplets([a,None,c]),[])
        with self.assertRaises(ValueError):
            triplets([a,c,b])

    def test_local_midnight_and_shifted_window(self):
        grid = dict(speed=[0]*216,gust=[0]*216)
        run = dict(init="2026-12-31T12:00:00Z",fetched="2027-01-01T07:00:00Z",hours=216,data={"a":grid})
        first = date(2027,1,1)
        grid["speed"][29] = 45  # 09:00 BC on the travel date.
        self.assertIsNone(days(run,dict(id="a",state="BCS"),first))
        result = days(run,dict(id="a",state="BC"),first)
        self.assertEqual(len(result),5)
        self.assertEqual(result[0][2],list(range(10,17)))
        self.assertEqual(result[1][0],100)

    def test_paired_losses_are_distinct_from_unavailable(self):
        def row(a,b,early,late):
            return dict(kind="move",origin=a,target=b,previous={"pass":early},
                        next={"pass":late} if late is not None else {"unavailable":"late"})
        data = [row("a","b",True,True),row("a","b",True,False),row("b","a",False,False),
                row("b","a",False,True),row("a","c",True,None),dict(kind="stay"),dict(kind="watch")]
        out = counts(data)
        self.assertEqual((out["moves"],out["drives"],out["comparable"],out["comparable_drives"]),(5,3,4,2))
        self.assertEqual((out["unavailable"],out["next_late"]),(1,1))
        for key in ("repeat","new"):
            self.assertEqual((out[key],out[key+"_drives"],out[key+"_retained"],out[key+"_lost"]),(2,1,1,1))
