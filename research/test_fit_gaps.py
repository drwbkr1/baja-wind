"""Public aggregates and synthetic receipts only. Never open an operational archive."""
from collections import Counter
import csv
from datetime import timedelta
import sqlite3
import unittest
from unittest.mock import patch

import benchmark
import collect
import fit_gaps as g
import fit_gaps_chart
import test_fit_coverage as fixture

S = g.study
T = S.FIRST
H = timedelta(hours=1)
M = timedelta(minutes=1)
D = 24*H
K = g.FOCUS


class MinuteAudit(unittest.TestCase):
    def test_raw_utc_first_minute_bounds_and_limits(self):
        header = "row,Fecha UTC,Rapidez de viento (km/h)"
        lines = ["information"]*9+[header]
        for t,v in [(T-M,5),(T,0),(T+M,150),(T+2*M,-1),(T+3*M,151),
                    (T+4*M,"NaN"),(T+5*M,""),(g.END,7)]:
            lines.append(f"x,{t.isoformat()},{v}")
        body = "\n".join(lines).encode("utf-8-sig")
        self.assertEqual([s for _,s in g.read_csv(body)],[0,150,None,None,None,None])
        with self.assertRaises(ValueError):
            list(g.read_csv(body.replace(b"km/h",b"m/s")))

    def test_nearby_readings_are_not_substituted(self):
        target = T+16*H
        before,after = target-10*M,target+10*M
        index = g.history([(T+D,[(before,0),(after,9)])])
        gap = g.diagnose(target,"gap",index)
        self.assertEqual(gap["span_seconds"],1200)
        self.assertTrue(gap["adjacent"])
        with self.assertRaisesRegex(ValueError,"disagree"):
            g.diagnose(target,"matched",index)
        with self.assertRaisesRegex(ValueError,"single receipt"):
            g.diagnose(target,"gap",g.history([(T+D,[(before,0)]),(T+2*D,[(after,9)])]))

    def test_revisions_conflicting_ties_and_early_timestamps(self):
        t = T+16*H
        target = t+timedelta(seconds=5)
        files = [(T+D,[(target-H,1),(target+H,3)]),(T+2*D,[(target,0)])]
        self.assertTrue(g.diagnose(t,"matched",g.history(files))["late"])
        files.append((T+3*D,[(target,None)]))
        self.assertTrue(g.diagnose(t,"missing_speed",g.history(files))["late"])
        files.append((T+3*D,[(target,6)]))
        g.diagnose(t,"ambiguous",g.history(files))
        files.append((T+4*D,[(target,0),(target,0)]))
        g.diagnose(t,"matched",g.history(files))
        files.insert(0,(t,[(target,0)]))
        g.diagnose(t,"early_receipt",g.history(files))
        files.append((T+5*D,[(target+timedelta(seconds=1),6)]))
        g.diagnose(t,"ambiguous",g.history(files))

    def test_one_break_can_cover_several_hours_and_files(self):
        a,b = T+15*H,T+19*H
        data = [(a,4),(b,0)]
        index = g.history([(T+D,data),(T+D+H,data),(T+2*D,data)])
        entries = [g.diagnose(a+i*H,"gap",index) for i in (1,2,3)]
        summary = g.summarize(K,entries,[],Counter(),3)
        self.assertEqual((entries[0]["files"],entries[0]["receipt_days"]),(3,2))
        self.assertEqual((summary["gap"],summary["intervals"],summary["over_hour"]),(3,1,3))
        self.assertEqual(summary["repeat_days"],3)

    def test_awaiting_tail_early_neighbor_and_delayed_long_file(self):
        t = T+16*H
        # A timestamp received before it occurred cannot be a bracketing neighbor.
        index = g.history([(t+5*M,[(t-H,5),(t+10*M,3)])])
        self.assertEqual(g.diagnose(t,"awaiting",index)["files"],0)
        with self.assertRaises(ValueError):
            g.diagnose(t,"gap",index)
        slot = dict(station=K,valid=g.stamp(t),reason="gap")
        follow = g.follow([slot],[dict(slot,reason="missing_speed")])
        g.trace_long(follow,K,T+12*D,[(t-H,4),(t,None),(t+H,6)])
        g.trace_long(follow,K,T+13*D,[(t-H,4)])
        g.trace_long(follow,"SANQUINTIN",T+13*D,[(t,5)])
        self.assertEqual(follow[0],dict(station=K,valid=g.stamp(t),now="missing_speed",
                                        long_files=2,spanned=1,present=1))
        with self.assertRaises(ValueError):
            g.follow([slot],[])


class Archive(unittest.TestCase):
    def setUp(self):
        self.case = fixture.FitCoverage()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.db = self.case.db
        self.case.issue()
        self.case.reports(T+D,[(T+15*H,8),(T+17*H,9)])
        self.frozen = g.fit.fingerprint(g.fit.audit(self.db,g.SNAPSHOT))

    def test_follow_only_accepted_as_of_and_no_holdout_or_normalized_rows(self):
        later = T+11*D+H
        self.case.reports(later,[(T+15*H,4),(T+16*H,0),(T+17*H,9)])
        for t in (T+4*S.WEEK,S.FIT_LOCK,S.SCORE_LOCK):
            collect.record(self.db,"ifs/"+g.stamp(t),b"unused","fixture",t,{})
        collect.record(self.db,"obs/"+K+"/"+S.FIT_LOCK.date().isoformat(),b"unused","fixture",S.FIT_LOCK,{})
        self.db.execute("UPDATE raw SET compressed=x'00' WHERE url='fixture' AND key<>'panel'")
        self.db.set_authorizer(lambda op,table,*args: sqlite3.SQLITE_DENY
                               if table in ("observation","latest_observation") else sqlite3.SQLITE_OK)
        with patch.object(g,"FROZEN",self.frozen),patch.object(benchmark,"evaluate",side_effect=AssertionError):
            a = g.audit(self.db,later)
            b = g.audit(self.db,later+M)
            self.assertEqual((a["follow"][0]["now"],a["follow"][0]["long_files"]),("gap",0))
            self.assertEqual((b["follow"][0]["now"],b["follow"][0]["present"]),("matched",1))
            self.assertEqual(g.audit(self.db,S.FIT_LOCK)["follow"],b["follow"])
            with self.assertRaises(ValueError):
                g.audit(self.db,S.FIT_LOCK+M)
            with self.assertRaises(ValueError):
                g.artifacts(b)

    def test_damage_or_receipt_change_cannot_pass(self):
        with patch.object(g,"FROZEN",self.frozen):
            self.db.execute("UPDATE raw SET fetched_utc=? WHERE key LIKE 'obs/%'",(g.stamp(T+D+M),))
            with self.assertRaisesRegex(ValueError,"history"):
                g.audit(self.db,g.SNAPSHOT)
            self.db.execute("UPDATE raw SET sha256='0' WHERE key LIKE 'obs/%'")
            with self.assertRaisesRegex(ValueError,"digest"):
                g.audit(self.db,g.SNAPSHOT)


class Public(unittest.TestCase):
    def test_figure_and_gap_totals(self):
        folder = g.HERE/"summary"
        with (folder/"fit_lapaz.csv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        with (folder/"fit_gaps.csv").open(encoding="utf8") as f:
            all_sites = list(csv.DictReader(f))
        self.assertEqual(fit_gaps_chart.draw(rows),(folder/"fit_lapaz.svg").read_text(encoding="utf8"))
        self.assertEqual({r["station"] for r in all_sites},set(S.SECTORS))
        for r in all_sites:
            self.assertEqual(sum(int(r[k]) for k in ("matched","gap","awaiting","uncovered","excluded")),
                             int(r["elapsed"]))
            self.assertEqual(r["gap"],r["same_file"])
        focus = next(r for r in all_sites if r["station"]==K)
        self.assertEqual(sum(int(d["gaps"]) for d in rows),int(focus["gap"]))
        self.assertEqual(sum(int(d["gaps"])>0 for d in rows),int(focus["dates_with_gap"]))
        with self.assertRaises(ValueError):
            fit_gaps_chart.draw(rows[:-1])
        with self.assertRaises(ValueError):
            fit_gaps_chart.draw(rows+[rows[0]])
        with self.assertRaises(ValueError):
            fit_gaps_chart.draw([dict(rows[0],h16="matched"),*rows[1:]])

    def test_pair_support_against_the_benchmark_with_constant_synthetic_wind(self):
        with (g.HERE/"summary"/"fit_lapaz.csv").open(encoding="utf8") as f:
            days = list(csv.DictReader(f))
        # Synthetic coordinates reproduce the two radius counts only.
        xy = dict(zip(sorted(S.SECTORS),[(24,-111.2),(24,-110),(32,-117),
                                        (30,-115),(30,-113.8),(24,-110.6)],strict=True))
        pairs = S.pairs(xy)
        slots,train,test = [],[],[]
        for k in S.SECTORS:
            for i in range(28):
                for h in benchmark.HOURS:
                    t = T+i*D+h*H
                    reason = "upcoming" if i>=10 else days[i]["h"+str(h)] if k==K else "matched"
                    slots.append(dict(station=k,valid=g.stamp(t),reason=reason))
                    train.append(dict(station=k,valid=t,init=T+(i//7)*S.WEEK,
                                      speed=6,observed=None if reason=="gap" else 5))
                    if i<7:
                        test.append(dict(station=k,valid=t+5*S.WEEK,init=S.FIT_LOCK,speed=4,observed=3))
        scenarios = g.coverage(dict(hours=g.fit.summarize(slots),holds={}),pairs)
        self.assertEqual(len(scenarios),6)
        for n in range(3):
            losses = {T+i*D+16*H for i in range(10,10+n)}
            data = [dict(x,observed=None) if x["station"]==K and x["valid"] in losses else x for x in train]
            ref = benchmark.evaluate(data,test,pairs,S.SECTORS,xy)
            self.assertEqual(ref["training_counts"][K]["16"],21-n)
            for scenario in (row for row in scenarios if row["losses"]==n):
                radius = str(scenario["radius_km"])
                self.assertEqual(scenario["all_methods"]*2,ref["ranking"][radius]["raw"]["n"])
                self.assertEqual(scenario["transfer"],scenario["pairs"])
                self.assertEqual(scenario["all_methods"],(2 if radius=="100" else 4)//(2 if n==2 else 1))
