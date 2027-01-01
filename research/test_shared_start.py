"""Public checks for three-hour choices. Requires no station or campsite files."""
import csv
import unittest

from shared_start import choices, METHODS, OUTPUT, score, starts, summarize


class SharedStart(unittest.TestCase):
    def test_all_patterns_and_last_eligible_hour(self):
        for mask in range(256):
            wind = [9 if mask & (1<<i) else 9.001 for i in range(8)]
            for ready in (9,12):
                expected = [h for h in range(ready,15) if mask >> (h-9) & 7 == 7]
                self.assertEqual(starts(wind,ready),expected)
        for bad in ([9]*7,[9]*9,[float("nan")]*8,[-1]*8):
            with self.assertRaises(ValueError):
                starts(bad,9)

    def test_losing_the_morning_and_an_unresolved_end(self):
        old = [6,6,6,10,6,6,6,6]
        new = [11,11,11,11,11,9,9,9]
        plan = dict(setup=9,**choices(old,new,9))
        self.assertEqual((plan["monday"],plan["latest"],plan["shared"]),(9,14,[14]))
        readings = [1]*47+[None]
        d = score(plan,readings)
        self.assertIsNone(d["outcomes"]["both"]["met"])
        summary = summarize([d],"both")
        self.assertEqual((summary["unknown"],summary["low"],summary["high"]),(1,0,0))
        readings[30] = 0
        summary = summarize([score(plan,readings)],"both")
        self.assertEqual((summary["incomplete_failure"],summary["other_success"]),(1,1))
        with self.assertRaises(ValueError):
            score(plan,readings[:-1])

    def test_withdrawal_and_shift_count_successes_on_the_same_dates(self):
        late = [12]*5+[9]*3
        early = late[::-1]
        plan = lambda a,b: dict(setup=9,**choices(a,b,9))
        all_day = [9]*8
        rows = [score(plan(late,early),[1]*48),
                score(plan(late,all_day),[0]+[1]*47),
                score(plan(late,early),[None]*48),
                score(plan(all_day,all_day),[0]+[1]*47)]
        r = summarize(rows,"both")
        self.assertEqual((r["withdrawn"],r["shifted"],r["unchanged"]),(2,1,1))
        self.assertEqual((r["helped"],r["hurt"],r["unresolved"]),(1,1,1))
        self.assertEqual((r["low"],r["high"]),(-1,0))
        self.assertEqual((r["other_success"],r["other_shared_success"]),(1,1))

    def test_public_rows_and_margins(self):
        with OUTPUT.open(encoding="utf8",newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows),152)
        for period,n in (("development",90),("extension",60)):
            for h in ("9","12"):
                for method in METHODS:
                    group = [r for r in rows if (r["period"],r["setup"],r["method"])==(period,h,method)]
                    pooled, = [r for r in group if r["issue"]==r["station"]=="all"]
                    self.assertEqual(int(pooled["days"]),n)
                    for field in ("station","issue"):
                        parts = [r for r in group if r[field]!="all"]
                        self.assertEqual(len(parts),6 if field=="station" else n//30)
                        for key in list(pooled)[5:]:
                            self.assertEqual(sum(int(r[key]) for r in parts),int(pooled[key]))
                    if method=="both":
                        self.assertEqual(int(pooled["added"]),0)
                    if method=="latest":
                        self.assertEqual(int(pooled["unchanged"]),n)
