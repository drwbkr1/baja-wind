"""Offline checks of an exploratory station comparison. No private observations required."""
import csv
from datetime import datetime
import unittest

import start_update as s


def read(name):
    with (s.HERE/"summary"/name).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


class StartUpdate(unittest.TestCase):
    def test_before_means_strictly_before_and_stale_does_not_count(self):
        t = datetime(2026,12,15)
        old = t-12*s.HOUR
        runs = {old:(t-4*s.HOUR,None),t:(t+10*s.HOUR,None)}
        self.assertEqual(s.available(runs,t+10*s.HOUR),old)
        self.assertEqual(s.available(runs,t+11*s.HOUR),t)
        runs[t] = t+5*s.HOUR,None
        self.assertIsNone(s.available(runs,t+12*s.HOUR))

    def test_evening_and_morning_use_local_clocks(self):
        d = datetime(2026,12,18)
        for k,offset in (("SANQUINTIN",8),("LA_PAZ",7)):
            self.assertEqual(s.dates(d,k),tuple(d+(offset+h)*s.HOUR for h in (-5,8,9)))
        with self.assertRaises(ValueError):
            s.dates(s.LOCK,"SANQUINTIN")
        self.assertEqual(len(s.DATES),25)
        self.assertLess(max(s.DATES)+7*s.DAY,s.LOCK)

    def test_clipping_before_pairing_and_earliest_ties(self):
        for bits in range(256):
            values = [9 if bits & (1<<i) else 9.001 for i in range(8)]
            for setup in (9,12):
                choices = s.starts(values,setup)
                pairs = [h for h in range(setup,16) if all(v<=9 for v in values[h-9:h-7])]
                self.assertEqual(choices,pairs)
                spans = [(end-start,-start) for start in range(setup,16) for end in range(start+2,18)
                         if max(values[start-9:end-9])<=9]
                self.assertEqual(s.pick(choices),-max(spans)[1] if spans else None)

    def test_change_only_when_the_original_time_is_gone(self):
        old,new = [5]*3+[10]*5,[5]*2+[10]*2+[5]*4
        c = s.choices(old,new,9)
        self.assertEqual((c["keep"],c["replan"],c["retain"]),(9,13,9))
        c = s.choices(old,new,12)
        self.assertEqual((c["keep"],c["replan"],c["retain"]),(None,13,13))
        self.assertEqual(s.choices(old,[11]*8,9)["retain"],None)

    def test_observation_corrections_and_duplicate_minutes(self):
        a,b = s.LIVE[:2]
        self.assertEqual(s.resolve([(a,[19]),(b,[9*s.KMH])]),1)
        self.assertEqual(s.resolve([(a,[0]),(b,[22])]),0)
        self.assertIsNone(s.resolve([(a,[1]),(b,[1,1])]))
        self.assertIsNone(s.resolve([(a,[2]),(b,[2]),(b,[6])]))
        self.assertIsNone(s.resolve([(a,[1]),(b,[None])]))
        self.assertIsNone(s.resolve([]))

    def test_shifts_omissions_and_bounds_for_one_unresolved_choice(self):
        def row(a,b):
            return dict(samples=[None]*48,labels=[0,1,None,0,0,0,0],choices={
                "9":dict(keep=a,retain=b,before=[],after=[])})
        group = [row(9,10),row(10,9),row(11,11),row(None,10),row(10,None),row(9,11)]
        got = s.assess(group,9,"retain")
        self.assertEqual([got[k] for k in ["helped","hurt","uncertain","rescued"]],[1,1,1,1])
        self.assertEqual((got["added_good"],got["lost_good"]),(1,1))
        self.assertEqual((got["gain_low"],got["gain_high"]),(0,1))
        self.assertEqual(s.assess([row(11,11)],9,"retain")["gain_high"],0)

    def test_public_accounting_and_old_results(self):
        s.check_design()
        rows = read("start_update.csv")
        self.assertEqual(len(rows),13*3*2*3)
        old = {(r["period"],r["issue"],r["sector"]):r for r in read("two_hours_blocks.csv")
               if r["method"]=="raw" and r["donors"]=="all"}
        for r in rows:
            n = lambda k:int(r[k])
            def total(keys):
                return sum(n(k) for k in keys.split())
            self.assertEqual(n("days"),total("missing_evening missing_morning missing_both same_run paired"))
            self.assertEqual(n("paired"),total("same neither shifted added withdrawn"))
            self.assertEqual(n("offered"),total("same shifted added"))
            self.assertEqual(n("offered"),total("met failed unknown"))
            self.assertEqual(n("shifted"),total("helped hurt tied uncertain"))
            self.assertEqual(n("added"),total("added_good added_bad added_unknown"))
            self.assertEqual(n("withdrawn"),total("lost_good avoided_bad lost_unknown"))
            self.assertLessEqual(n("old_errors"),n("complete"))
            self.assertLessEqual(n("new_errors"),n("complete"))
            self.assertLessEqual(n("gain_low"),n("gain_high"))
            self.assertLessEqual(n("rescued"),n("failed_with_option"))
            if r["method"]=="keep" and r["setup"]=="9" and r["period"]!="receipt":
                baseline = old[r["period"],r["issue"],r["sector"]]
                for k in ["days","offered","met","failed","unknown","complete"]:
                    self.assertEqual(r[k],baseline[k])
                self.assertEqual(r["failed_with_option"],baseline["other_time"])
                self.assertAlmostEqual(n("old_errors")/n("complete"),float(baseline["brier"]),places=6)


if __name__=="__main__":
    unittest.main()
