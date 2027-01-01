"""Public, synthetic setup arithmetic. No archive required."""
import unittest

import setup_range as study


def days(*hours):
    return [(0,0,list(h)) for h in hours]


class SetupRangeTests(unittest.TestCase):
    def test_delay_discards_only_first_day_destination_hours(self):
        r = study.expected(days([9],[]),days(range(9,15),[10,11]))
        self.assertEqual((r["stay"],r["low"],r["high"],r["full"]),(1,3,8,[2,8]))
        self.assertEqual((r["cutoff"],r["later"]),(14,1))
        self.assertEqual([t["move"] for t in r["trials"]],[8,7,6,5,4,3,2,2,2])

    def test_later_days_can_cover_minimum_even_at_17(self):
        r = study.expected(days([9],[]),days([9,16],[9,10,12]))
        self.assertIsNone(r["cutoff"])
        self.assertEqual([r["low"],r["high"]],r["full"])
        self.assertTrue(all(t["pass"] for t in r["trials"]))

    def test_distinguish_late_loss_from_tie_and_repeated_drives(self):
        def case(home,later):
            r = study.expected(days(home,[]),days([9,11,16],later))
            return dict(days=2,index=1,dates=["a","b"],origin="x",target="y",**r)
        group = [case([9],[]),case([],[]),case([],[10]),case([],[10,11])]
        r = study.summarize(2,group)
        self.assertEqual([r[k] for k in ("affected","issues","starts","routes")],[3,1,1,1])
        self.assertEqual([r[k] for k in ("late_loss","late_tie","late_positive","one_gain")],[1,1,1,1])
        self.assertEqual(r["passes"]+r["fails"],36)
        self.assertEqual(study.summarize(5,group)["moves"],0)
