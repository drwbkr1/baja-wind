import unittest

from backup_study import classify, OUTCOMES, summarize


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.choices = [dict(cell=k,id=i) for i,k in enumerate(("x","x","y"))]
        self.good = dict(status="pass",km=90,net=8)
        self.lead = dict(self.good,km=100)
        self.failed = dict(status="distance",km=100,net=14)
        self.gap = dict(status="endpoint")

    def classify(self,*drives):
        chosen,out = classify(self.choices[:len(drives)],list(drives))
        self.assertEqual(set(out),set(OUTCOMES))
        return chosen,out

    def test_only_known_failure_counts_as_a_rescue(self):
        for status in ("endpoint","disconnected"):
            _,out = self.classify(dict(status=status),self.good)
            self.assertTrue(out["lead_unknown"])
            self.assertFalse(out["rescue"] or out["comparable"])
        for status in ("distance","setup"):
            _,out = self.classify(dict(self.failed,status=status),self.gap,self.good)
            self.assertTrue(out["rescue"] and out["partial"])
            self.assertFalse(out["unresolved"] or out["shared"])
        _,out = self.classify(self.failed,self.failed,self.gap)
        self.assertTrue(out["lead_fail"] and out["unresolved"])
        self.assertFalse(out["rescue"] or out["all_over"])
        self.assertTrue(self.classify(self.failed,self.failed)[1]["all_over"])

    def test_freeze_shortest_passing_backup_then_compare_hours(self):
        chosen,out = self.classify(self.lead,self.good,self.good)
        self.assertEqual(chosen,1)
        self.assertTrue(out["saves_ten"] and out["shared"])
        chosen,out = self.classify(self.lead,self.good,dict(self.good,km=87,net=7))
        self.assertEqual(chosen,2)
        self.assertFalse(out["shared"] or out["saves_ten"])
        self.assertFalse(self.classify(self.lead,dict(self.good,km=91))[1]["saves_ten"])

    def test_multiple_trials_do_not_pad_the_denominator(self):
        def row(index,follow):
            trials = [dict(drives=[self.failed,self.good,self.good],chosen=1,follow=follow)]
            return dict(group="mon",index=index,origin=7,kind="move",choices=self.choices,trials=trials)
        rows = [row(0,"pass"),row(1,"missing"),row(2,"late"),row(3,"fail")]
        rows += [dict(group="mon",index=0,kind="stay",choices=[])]
        data = summarize(rows,"mon",0)
        self.assertEqual((data["openings"],data["multiple"],data["chosen_drives"]),(5,4,1))
        self.assertEqual((data["rescue"],data["rescue_repeat"]),(4,1))
        self.assertEqual([data[k] for k in ("pass","fail","missing","late")],[1,1,1,1])
