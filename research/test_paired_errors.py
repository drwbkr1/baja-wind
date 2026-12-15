"""Offline synthetic and public aggregate checks for the autumn paired-error study."""
import csv
from datetime import timedelta
import json
from statistics import mean
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import paired_chart as figure
import paired_errors as p

PAIR = ("LA_PAZ","TODOSSANTOS_EMA",80.)
WEEK = p.WEEK
START = p.FIRST
NEXT = START+5*WEEK


def series():
    train = []
    for i in range(4):
        for k in PAIR[:2]:
            init = START+i*WEEK
            for d in range(7):
                for h in range(16,24):
                    valid = init+timedelta(days=d,hours=h)
                    # The first lead window has shared errors. Only A errs on days 4-6.
                    error = i if d<3 else 4 if k==PAIR[0] else 0
                    train.append(dict(init=init,station=k,valid=valid,speed=10.,observed=10.+error))
    speeds = {(k,NEXT+timedelta(days=d,hours=h)):9. if k==PAIR[0] else 10.
              for k in PAIR[:2] for d in range(6) for h in range(16,24)}
    xy = {PAIR[0]:(24.,-110.),PAIR[1]:(24.,-111.)}
    return train,speeds,xy


def predict(train,speeds,xy):
    return p.freeze(train,[NEXT],speeds,xy,[PAIR])


class PairedStudy(unittest.TestCase):
    def test_pairing_preserves_center_and_can_cancel_all_shared_error(self):
        fit,forecasts = predict(*series())
        self.assertEqual(len(fit),8)
        a,b = [r["predicted"] for r,_ in forecasts]
        self.assertEqual(a["paired"],[-1]*4)
        self.assertEqual([len(a["crossed"]),min(a["crossed"]),max(a["crossed"])],[16,-4,2])
        self.assertEqual(mean(a["crossed"]),a["center"][0])
        self.assertEqual(a["history"],[0]*4)
        self.assertEqual(b["paired"],[3]*4)
        self.assertEqual(set(b["crossed"]),{3})

    def test_event_ties_and_gap_scores_are_different_questions(self):
        s = p.verify_gap([-1,1],2)
        self.assertEqual(s["crps"],1.5)
        self.assertEqual((s["prob_a"],s["brier"]),(.5,.25))
        self.assertEqual((s["outcome"],s["missed"]),("forecast_tie",1.))
        self.assertEqual(p.verify_gap([-1,0],-2)["prob_a"],.75)
        self.assertEqual(p.verify_gap([3],-2)["crps"],5)
        self.assertEqual(p.verify_gap([3],-2)["missed"],2)
        self.assertIsNone(p.verify_gap([-1],0)["brier"])
        self.assertEqual(p.verify_gap([0],0)["outcome"],"both_tie")
        self.assertEqual(p.verify_gap([-4,-4,1],2)["crps"],p.verify_gap([4,4,-1],-2)["crps"])

    def test_equal_size_followup_averages_losses_per_case_including_identity(self):
        train,speeds,xy = series()
        train[0]["observed"] = None
        fit,forecasts = predict(train,speeds,xy)
        checks = p.verify(forecasts,speeds)
        shuffled = p.rearrange(fit,checks)
        self.assertEqual([len(v) for v in shuffled],[6,24])
        for trials,r in zip(shuffled,checks):
            self.assertEqual(trials[0],r["scores"]["paired"])
            self.assertEqual(len({s["mean_gap"] for s in trials}),1)
            self.assertAlmostEqual(mean(s["prob_a"] for s in trials),r["scores"]["crossed"]["prob_a"])
        row = next(csv.DictReader(p.followup(dict(checks=checks,rearrangements=shuffled)).splitlines()))
        target = mean(mean(x["crps"] for x in trial) for trial in shuffled)
        self.assertAlmostEqual(float(row["permuted_crps"]),target,delta=.000001)
        self.assertNotAlmostEqual(float(row["crossed_crps"]),target)
        self.assertEqual(p.rearrange(fit,p.verify(forecasts,{})),[None,None])

    def test_common_hours_and_equal_day_weights_preserve_forecasts(self):
        train,speeds,xy = series()
        fit,forecasts = predict(train,speeds,xy)
        before = [r["predicted"].copy() for r,_ in forecasts]
        obs = dict(speeds)
        for h in range(16,24):
            obs[PAIR[0],NEXT+timedelta(hours=h)] = 0
        del obs[PAIR[1],NEXT+timedelta(hours=16)]
        del obs[PAIR[0],NEXT+timedelta(hours=17)]
        a,b = p.verify(forecasts,obs)
        self.assertEqual(a["common"],[6,8,8])
        self.assertEqual(a["observed"],[6,10])
        self.assertEqual(a["scores"]["raw"]["mae"],3)
        self.assertEqual([a["predicted"],b["predicted"]],before)
        none = p.verify(forecasts,{})
        self.assertEqual([r["predicted"] for r in none],before)
        self.assertTrue(all(r["loss"]=="observations" and not r["scores"] for r in none))
        report = dict(fit=fit,checks=[a,b])
        rows = [r for r in p.summary(report) if r["group"]=="all" and r["method"]=="paired"]
        self.assertEqual([(r["n"],r["missing_obs"]) for r in rows],[(1,1),(2,0)])
        with TemporaryDirectory() as folder:
            path = p.save(report,p.Path(folder))
            copy = json.loads(path.read_bytes())
            self.assertEqual(p.save(copy,p.Path(folder)),path)
            self.assertEqual(p.table(p.summary(copy)),p.table(p.summary(report)))
            self.assertEqual(p.diagnostics(copy),p.diagnostics(report))

    def test_missing_forecasts_and_missing_training_are_separate(self):
        train,speeds,xy = series()
        for r in train:
            if r["init"]!=START and r["valid"]==r["init"]+timedelta(hours=16):
                r["observed"] = None
        speeds[PAIR[1],NEXT+timedelta(days=3,hours=23)] = None
        fit,forecasts = predict(train,speeds,xy)
        self.assertEqual(sum(r["loss"]=="observations" for r in fit),3)
        checks = p.verify(forecasts,{})
        self.assertEqual([r["loss"] for r in checks],["training","forecast"])
        self.assertFalse(any(r["predicted"] for r in checks))
        row = p.summary({"checks":checks})[0]
        self.assertEqual((row["short_fit"],row["missing_forecast"],row["missing_obs"]),(1,1,0))
        self.assertIsNone(row["crps_mph"])

    def test_reject_duplicate_hours_and_overlapping_phases(self):
        train,speeds,xy = series()
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            predict(train+[train[0]],speeds,xy)
        with self.assertRaisesRegex(ValueError,"separation"):
            p.freeze(train,[NEXT-WEEK],speeds,xy,[PAIR])
        with self.assertRaisesRegex(ValueError,"Unexpected|unexpected"):
            p.experiment(train,xy)


class PublicResults(unittest.TestCase):
    def test_every_score_row_balances_and_crossing_preserves_decisions(self):
        with (figure.SUMMARY/"paired_scores.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),2*14*len(p.METHODS))
        index = {(r["support"],r["group"],r["method"]):r for r in rows}
        self.assertEqual(len(index),len(rows))
        for (support,group,method),row in index.items():
            losses = sum(int(row[k]) for k in ("missing_obs","missing_baseline","short_fit","missing_forecast"))
            self.assertEqual(int(row["possible"]),losses+int(row["n"]))
            self.assertEqual(int(row["n"]),sum(int(row[k]) for k in ("correct","reversed","ties")))
            if method in ("crossed","center"):
                other = index[support,group,"paired"]
                for k in ("correct","reversed","ties","gap_mae_mph","missed_mph"):
                    self.assertEqual(row[k],other[k])
        for support in ("complete","six_per_day"):
            prefix = support,"all"
            for m in p.METHODS:
                r = index[*prefix,m]
                weeks = [v for (s,g,k),v in index.items() if s==support and k==m and g.startswith("issue_")]
                self.assertEqual(sum(int(v["n"]) for v in weeks),int(r["n"]))
                weighted = sum(int(v["n"])*float(v["crps_mph"]) for v in weeks)/int(r["n"])
                self.assertAlmostEqual(weighted,float(r["crps_mph"]),delta=1.01e-6)

    def test_figure_uses_complete_counts_and_regenerates_without_private_data(self):
        with (figure.SUMMARY/"paired_errors.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            self.assertEqual(int(r["complete"]),sum(int(r[k]) for k in ("same_sign","opposite_sign","zero")))
        data = figure.pairs(rows)
        self.assertEqual(sum(r[1] for r in data),16)
        svg = figure.draw(data)
        self.assertEqual(svg,(figure.SUMMARY/"paired_errors.svg").read_text(encoding="utf-8"))
        marks = ET.fromstring(svg).findall("{*}rect")[1:]
        self.assertEqual(len(marks),8)
        for r,rect in zip((x for row in data for x in row[2:]),marks):
            self.assertAlmostEqual(float(rect.attrib["width"])/38,r,delta=.00002)
        with self.assertRaisesRegex(ValueError,"Repeated"):
            figure.pairs(rows+[rows[-1]])
