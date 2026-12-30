"""Public tests use invented five-day comfort series only."""
import unittest

import agreement_study as study


class TravelAgreement(unittest.TestCase):
    def test_road_limit_never_rounds_up(self):
        home = [(55,60,[])]*5
        target = [(75,80,list(range(9,17)))]*5
        limits = study.expected(home,target,40)
        self.assertEqual((limits["km"],limits["setup"]),(100,17))
        self.assertEqual((limits["low"],limits["high"]),(32,40))
        target = [(74.999,80,list(range(9,17)))]*5
        self.assertEqual(study.expected(home,target,40)["km"],99)
        direct = study.expected(home,target,99.8)
        self.assertTrue(direct["wind"])
        self.assertIsNone(direct["km"])
        self.assertEqual(direct["setup"],17)

    def test_setup_skips_uncomfortable_hours_and_respects_other_tests(self):
        home = [(55,60,[9])]*5
        target = [(75,80,[9,11,15])]+[(75,80,[13,14])]*4
        result = study.expected(home,target,80)
        self.assertEqual((result["low"],result["high"]),(3,6))
        self.assertEqual(result["setup"],11)
        self.assertEqual(result["extra"][10],result["extra"][11])
        self.assertEqual(result["extra"][12],4)
        bad = study.expected([(55,79,[9])]*5,target,80)
        self.assertFalse(bad["wind"])
        self.assertIsNone(bad["setup"])
        self.assertIsNone(bad["km"])

    def test_loss_needs_initial_agreement_and_a_remaining_current_pass(self):
        def case(agreed, passes):
            earlier = {"km":60,"setup":12} if agreed else None
            return dict(scope="free",wait=False,index=1,origin="A",target="B",added=75,
                        joint=dict(shared=earlier,previous=earlier,current=dict(km=90,setup=17)),
                        trials=[dict(km=km,hour=hour,current=passes or km is None,
                                     both=agreed and km is None and hour==9)
                                for km in (None,75) for hour in (9,15)])
        rows = [case(True,True),case(True,False),case(False,True)]
        group = list(study.summarize(rows))[3]
        self.assertEqual(group["scenario"],"both")
        self.assertEqual((group["current"],group["joint"],group["lost_agreement"]),(2,0,1))
        self.assertEqual((group["earlier_setup"],group["shorter_road"]),(2,2))
        self.assertEqual(group["moves_drives"],1)


if __name__ == "__main__":
    unittest.main()
