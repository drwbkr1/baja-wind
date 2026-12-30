"""Tests of the station replay with synthetic inputs and public results."""
import csv
from datetime import timedelta
from importlib.util import find_spec
import unittest
import xml.etree.ElementTree as ET

import two_hours as t
import two_hours_chart as chart


def read(name):
    with (chart.SUMMARY/("two_hours_"+name+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


def inputs(weeks):
    for issue in weeks:
        for k,sector in t.lh.SECTORS.items():
            for day,hour,utc in t.lh.targets(issue,sector):
                x = {name:0 for name in ("east","north","hill","sea","reverse_hill","reverse_sea")}
                yield dict(init=issue,valid=utc,hour=hour,day=day,station=k,sector=sector,
                           x=x,speed=5+hour%6)


class TwoHours(unittest.TestCase):
    def test_missing_reports_never_imply_success(self):
        self.assertEqual(t.event([1]*12),1)
        self.assertEqual(t.event([1]*10+[0,None]),0)
        self.assertIsNone(t.event([None]+[1]*11))
        self.assertIsNone(t.opportunity([0,None,0]))
        self.assertEqual(t.opportunity([0,None,1]),1)
        self.assertEqual(t.opportunity([0,0]),0)
        with self.assertRaises(ValueError):
            t.event([1]*11)

    def test_no_cross_day_or_duplicate_pairs(self):
        group = list(inputs(t.TEST[:1]))
        self.assertEqual(len(list(t.days(group,t.TEST[:1]))),30)
        for broken in (group[:-1],group+[group[0]],group[1:]+[dict(group[0],valid=group[1]["valid"])]):
            with self.assertRaises(ValueError):
                list(t.days(broken,t.TEST[:1]))
        for second in (group[8],group[41],dict(group[1],valid=group[1]["valid"]+timedelta(hours=1))):
            with self.assertRaises(ValueError):
                t.features(group[0],second)

    def test_first_longest_quietest_and_probability_ties(self):
        peaks = [7,8,12,9,5,10,12]
        flags = [int(x<=9) for x in peaks]
        self.assertEqual(t.choose(flags,peaks,"raw"),[0,3])
        self.assertEqual(t.choose(flags,peaks,"quietest"),[4,2])
        self.assertEqual(t.choose([0,.5,.5,0,0,0,0],peaks,"direction"),[1,2])
        self.assertIsNone(t.choose([.49]*7,peaks,"clock"))
        self.assertEqual(t.choose([1]*7,peaks,"local_offset"),[0,8])

    def test_posthoc_timing_keeps_date_and_window_distinct(self):
        def row(labels):
            data = dict(scores={"raw":[1,1,1,0,0,1,0]},picks={"raw":[0,4]})
            return dict(labels=labels,results={"all":data})
        rows = [row([0,1,1,0,0,1,0]),row([0,1,0,0,0,0,0]),
                row([0,0,0,1,0,0,0]),row([0,0,0,1,0,None,0])]
        counts = t.timing(rows)
        for k in ("same_stretch","separate","outside","uncertain"):
            self.assertEqual(counts[k],1)
        self.assertEqual(counts["other_time"],4)
        self.assertEqual(counts["second_failed"],2)

    def test_setup_only_limits_destination_day_one(self):
        group = [dict(labels=[1,None,0,0,0,0,0]) for _ in range(5)]
        self.assertEqual(t.bounds(group,9),(5,5))
        self.assertEqual(t.bounds(group,10),(4,5))
        self.assertEqual(t.bounds(group,12),(4,4))
        group[0]["labels"][-1] = 1
        self.assertEqual(t.bounds(group,15),(5,5))

    @unittest.skipUnless(find_spec("numpy"),"Logistic fit needs NumPy")
    def test_only_opposite_sector_and_prior_issues_can_train_models(self):
        train = [dict(r,n=6,mean=r["speed"],passed=6 if r["day"]%2 else 4)
                 for r in inputs(t.lh.TRAIN)]
        model = t.fit(train)
        day = list(inputs(t.TEST[:1]))[:8]
        prediction = t.predict(day,model)
        self.assertEqual(len(prediction["results"]["all"]["scores"]["geography"]),7)
        with self.assertRaises(ValueError):
            t.fit(train+[day[0]])
        with self.assertRaises(ValueError):
            t.predict([dict(day[0],n=6)]+day[1:],model)
        model["folds"][day[0]["sector"]]["all"]["donors"].append(day[0]["station"])
        with self.assertRaises(ValueError):
            t.predict(day,model)

    def test_published_skill_and_timing(self):
        blocks = read("blocks")
        self.assertEqual(len(blocks),7*3*2*len(t.METHODS))
        index = {(r["period"],r["issue"],r["sector"],r["donors"],r["method"]):r for r in blocks}
        self.assertEqual(len(index),len(blocks))
        for key,r in index.items():
            self.assertEqual(int(r["scheduled"]),int(r["days"])*7)
            self.assertLessEqual(int(r["complete"]),int(r["scheduled"]))
            self.assertTrue(0<=float(r["brier"])<=1)
            for prefix in ("","whole_"):
                self.assertEqual(int(r["offered"]),sum(int(r[prefix+k]) for k in ("met","failed","unknown")))
            self.assertLessEqual(int(r["whole_met"]),int(r["met"]))
            if r["sector"]=="south" and r["donors"]!="all":
                self.assertEqual(dict(r,donors="all"),index[(*key[:3],"all",key[-1])])
        for r in read("timing"):
            raw = index[r["period"],r["issue"],r["sector"],"all","raw"]
            self.assertEqual((r["offered"],r["first_failed"],r["other_time"]),
                             (raw["offered"],raw["failed"],raw["other_time"]))
            self.assertEqual(int(r["other_time"]),sum(int(r[k]) for k in
                             ("separate","same_stretch","outside","uncertain")))
            self.assertEqual(int(r["multiple"]),sum(int(r["second_"+k]) for k in ("met","failed","unknown")))

    def test_public_trip_denominators_and_bounds(self):
        rows = read("drives")
        self.assertEqual(len(rows),7*3*2*3*len(t.DRIVES))
        def key(r):
            return tuple(r[k] for k in ("period","issue","sector","donors","method"))
        early = {key(r):r for r in rows if r["setup"]=="9"}
        for r in rows:
            n = int(r["starts"])
            self.assertEqual(int(r["calls"]),sum(int(r[k]) for k in ("met","short","unknown")))
            self.assertEqual(int(r["met"])+int(r["missed"]),int(r["opportunities"]))
            self.assertLessEqual(int(r["loss"]),int(r["short"]))
            self.assertTrue(-5<=float(r["gain_low"])<=float(r["gain_high"])<=5)
            self.assertLessEqual(int(r["lost_to_setup"]),int(r["lost_first_day"]))
            self.assertEqual(int(r["calls"])+int(r["withdrawn"]),int(early[key(r)]["calls"]))
            if r["method"]=="raw":
                self.assertEqual(int(r["changed_vs_raw"]),0)
            if r["setup"]=="9":
                self.assertEqual(int(r["lost_first_day"]),0)
            if r["method"] in ("stay","switch"):
                self.assertEqual(int(r["calls"]),n if r["method"]=="switch" else 0)

    def test_public_figure(self):
        source = chart.chart()
        ET.fromstring(source)
        self.assertEqual(chart.OUTPUT.read_text(encoding="utf8"),source)


if __name__=="__main__":
    unittest.main()
