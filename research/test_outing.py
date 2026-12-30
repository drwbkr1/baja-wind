"""Synthetic checks for clock-specific five-day comparisons."""
from unittest import TestCase

from outing import METHODS, dates_available, effect, summarize, weights


def trip(a="a", b="b", *, flexible=False, fixed=True, start=12):
    return dict(init=0,origin=a,target=b,start=start,
                flexible=dict(raw=flexible,stay=False,direction=False),
                fixed=dict(raw=fixed,stay=False,direction=False))


class Outings(TestCase):
    def test_start_time_is_local_and_day_one_is_only_removed_for_early_travel(self):
        scores = {m:[1,0,.499,.5,0,0,1] for m in METHODS[2:]}
        dates = [dict(day=d,results={"all":dict(scores=scores)}) for d in range(1,6)]
        self.assertEqual(dates_available(dates,9,True)["raw"],4)
        self.assertEqual(dates_available(dates,9,False)["raw"],5)
        self.assertEqual(dates_available(dates,11,True)["raw"],0)
        self.assertEqual(dates_available(dates,12,True)["raw"],5)
        self.assertEqual(dates_available(dates,15,True)["raw"],5)
        for group,start in [(dates[:-1],9),(dates,16),(dates[::-1],12)]:
            with self.assertRaises(ValueError):
                dates_available(group,start,True)
        dates[0]["readings"] = []
        with self.assertRaises(ValueError):
            dates_available(dates,9,True)

    def test_shared_gaps_cancel_and_multiple_uses_add_weight(self):
        a,b = trip(),trip("b","c")
        obs = {k:None if k[1]=="b" else int(k[1]=="c") for c in (a,b) for k in weights(c)}
        self.assertEqual(effect([a,b],obs,"raw","fixed"),(5,5))
        self.assertEqual(effect([a,a],obs,"raw","fixed"),(0,10))
        self.assertEqual(effect([a],obs,"raw","fixed","raw","fixed"),(0,0))
        with self.assertRaises(ValueError):
            effect([a,trip(start=9)],obs,"raw","fixed")

    def test_setup_makes_reverse_drives_asymmetric(self):
        a,b = trip(start=11),trip("b","a",start=11)
        obs = dict.fromkeys(set(weights(a))|set(weights(b)),1)
        self.assertEqual(len(weights(a)),9)
        self.assertEqual(effect([a,b],obs,"raw","fixed"),(-2,-2))
        self.assertEqual(effect([a,b],dict.fromkeys(obs), "raw","fixed"),(-2,0))

    def test_added_and_removed_directions_can_both_improve_a_result(self):
        group=[trip(),trip("b","a",fixed=False,flexible=True)]
        obs={k:int(k[1]=="b") for k in weights(group[0])}
        row=summarize(group,obs,"raw")
        self.assertEqual([row[k] for k in ("added","removed","fixed_met","flexible_lost")],[1,1,1,1])
        self.assertEqual((row["change_low"],row["change_high"]),(10,10))

    def test_tie_or_loss_is_separate_from_an_uncertain_win(self):
        a=trip()
        obs=dict.fromkeys(weights(a),0)
        obs[0,"a",2,12]=None
        self.assertEqual(summarize([a],obs,"raw")["fixed_tie_or_loss"],1)
        obs[0,"b",2,12]=None
        self.assertEqual(summarize([a],obs,"raw")["fixed_unknown"],1)
        obs[0,"b",2,12]=2
        with self.assertRaises(ValueError):
            summarize([a],obs,"raw")
