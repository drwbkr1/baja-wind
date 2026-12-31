"""Public synthetic cases and aggregate checks for simultaneous station evidence."""
from collections import Counter
import csv
import unittest

import gain_evidence as study
import gain_evidence_chart as chart


def public(key):
    with (chart.ROOT/("evidence_"+key+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


def row(drive,group,gains,other):
    return dict(drive=drive,group=group,counts=Counter(gain=gains,calm=other,open=6-gains-other))


class Evidence(unittest.TestCase):
    def test_threshold_and_direction(self):
        self.assertEqual(study.evidence(9.01,9),"gain")
        self.assertEqual(study.evidence(9,9.01),"loss")
        self.assertEqual(study.evidence(9,9),"calm")
        self.assertEqual(study.evidence(12,10),"windy")
        self.assertTrue(study.near(8,12))
        self.assertTrue(study.near(12,10))
        self.assertFalse(study.near(7.99,10.01))
        self.assertEqual([study.label(a,b) for a in [1,0] for b in [1,0]],list(study.GROUPS))

    def test_missing_values_do_not_slide_the_clock(self):
        slots = {("a",1):[13,None,9,None,14,2],("b",1):[None,4,None,13,4,2]}
        x = dict(origin="a",target="b",valid=1)
        joined = study.match([x],slots)
        r = study.totals(joined)
        self.assertEqual([r[k] for k in ("matched","unknown","ruled_out","gains","losses","both_calm")],
                         [2,2,2,1,0,1])
        self.assertEqual(r["gain_rate"],.5)
        self.assertEqual((r["low"],r["high"]),(1/6,.5))
        self.assertEqual(study.evidence(None,None),"open")
        slots["b",1].pop()
        with self.assertRaises(ValueError):
            study.match([x],slots)

    def test_clear_pairs_only(self):
        slots = {("a",1):[8,10,7,14,11,5],("b",1):[1,9,None,6,10,12]}
        x = study.match([dict(origin="a",target="b",valid=1)],slots)
        self.assertEqual(x[0]["far"],{"gain":1,"loss":1})
        self.assertEqual(study.totals(x,"far")["net"],0)
        self.assertEqual(study.totals(x)["calm_rate"],3/5)

    def test_equal_drive_filters_empty_categories_and_weights_each_drive_once(self):
        rows = [row(0,"both",6,0),row(0,"monday",0,6),row(1,"both",0,1),row(1,"monday",1,0),
                row(2,"both",1,5),row(2,"monday",0,0)]
        r = study.contrast(rows,"monday",True)
        self.assertEqual(r,dict(used=2,both=.5,single=.5,difference=0))
        self.assertAlmostEqual(study.contrast(rows,"monday")["difference"],7/13-1/7)
        self.assertEqual(study.contrast(rows,"tuesday",True)["difference"],"")
        self.assertEqual(study.totals([])["gain_rate"],"")

    def test_signed_error_is_per_minute_and_ignores_missing(self):
        counts = Counter(gain=2,loss=1,windy=1,calm=1,open=1)
        for diff in (-1,-.6,0,.2,1):
            self.assertAlmostEqual(study.squared(counts,diff),sum((x-diff)**2 for x in [1,1,-1,0,0]))

    def test_public_denominators(self):
        rows = public("groups")
        def select(sample,view):
            return {r["group"]:r for r in rows if r["sample"]==sample and r["view"]==view}
        for sample,starts in (("moves",14),("all",40)):
            subset = select(sample,"pooled")
            self.assertEqual(set(subset),set(study.GROUPS))
            self.assertEqual(sum(int(r["slots"]) for r in subset.values()),starts*37*6)
        for r in rows:
            self.assertEqual(int(r["matched"]),sum(int(r[k]) for k in chart.COLUMNS))
            self.assertEqual(int(r["slots"]),sum(int(r[k]) for k in ("matched","unknown","ruled_out")))
            self.assertAlmostEqual(float(r["gain_rate"]),int(r["gains"])/int(r["matched"]),places=6)
            self.assertAlmostEqual(float(r["high"]),(int(r["gains"])+int(r["unknown"]))/int(r["slots"]),places=6)
        for key,r in select("moves","pooled").items():
            for k in ("hours","matched","slots",*chart.COLUMNS):
                self.assertEqual(sum(int(select("moves",v)[key][k]) for v in ("near","far")),int(r[k]))
        self.assertEqual(chart.render(),chart.OUTPUT.read_text(encoding="utf8"))

    def test_signed_reference_and_checks(self):
        results = public("models")
        self.assertEqual(len({(r["sample"],r["donors"],r["method"]) for r in results}),36)
        for sample in ("moves","all"):
            rows = [r for r in public("groups") if r["sample"]==sample and r["view"]=="pooled"]
            n = sum(int(r["matched"]) for r in rows)
            zero = sum(int(r["gains"])+int(r["losses"]) for r in rows)/n
            for r in results:
                if r["sample"]!=sample:
                    continue
                self.assertEqual(int(r["matched"]),n)
                if r["method"]=="donor_rate":
                    self.assertAlmostEqual(float(r["monday"]),zero,places=6)
                if r["method"] in ("local_rate","donor_rate"):
                    self.assertEqual(r["monday"],r["tuesday"])
        for r in public("checks"):
            self.assertAlmostEqual(float(r["difference"]),float(r["both"])-float(r["single"]),delta=1.1e-6)


if __name__=="__main__":
    unittest.main()
