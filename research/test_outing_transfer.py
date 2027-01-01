"""Offline checks for the autumn station transfer comparison."""
import hashlib
from unittest import TestCase, mock

import margin_view as view
import outing_transfer as t


class OutingTransfer(TestCase):
    def test_profiles_use_target_bearings_and_reverse_control(self):
        def profile(north,south):
            ocean = [0.5]*16
            ocean[0],ocean[8] = north,south
            return dict(horizon=[7]*16,ocean=ocean)
        p = dict(a=profile(1,1),b=profile(0,1),c=profile(1,0))
        def pick(rotation,angles=(0,360,359)):
            return t.profile_source(p,"a",[(3,"c"),(1,"b")],angles,rotation)
        self.assertEqual(pick(0),"c")
        self.assertEqual(pick(180),"b")
        self.assertEqual(pick(0,[0,180,0]),"c")
        self.assertEqual(pick(0,[0,180,180]),"b")
        self.assertEqual(pick(0,[90,90,90]),"b")
        p["b"] = p["c"] = profile(.5,.5)
        self.assertEqual(pick(0),"b")
        for bearings in ([180],[-1,0,0],[361,0,0],[float("nan")]*3):
            with self.assertRaises(ValueError):
                pick(0,bearings)
        p["c"]["horizon"][1] = -1
        with self.assertRaises(ValueError):
            pick(0)

    def test_scale_is_set_by_the_two_candidates(self):
        def profile(x,y):
            return dict(ocean=[x]+[0]*15,horizon=[y]+[0]*15)
        p = dict(a=profile(.9,11),b=profile(.9,0),c=profile(.1,10))
        pair = [(1,"b"),(2,"c")]
        self.assertEqual(t.profile_source(p,"a",pair,[0]*3,0),"c")
        # An unused target peak must leave the horizon distance unchanged.
        p["a"]["horizon"][4] = 80
        self.assertEqual(t.profile_source(p,"a",pair,[0]*3,0),"c")
        with self.assertRaises(ValueError):
            t.profile_source(p,"a",[(2,"b"),(4,"a")],[0]*3,0)

    def test_matching_clock_counts_only_known_offers(self):
        rows = [dict(hours=dict(first=h),outcomes=dict(first=met))
                for h,met in [(9,0),(10,1),(9,None),(None,None),(10,1)]]
        self.assertEqual(t.estimate(rows,9,False),(.4,3))
        self.assertEqual(t.estimate(rows,9,True),(.5,1))
        self.assertEqual(t.estimate(rows,14,True),(.4,0))
        with self.assertRaises(ValueError):
            t.estimate(rows[2:4],9,True)

    def test_geographic_folds_and_time_separation(self):
        group = t.lh.SECTORS
        a,b,c = [k for k in group if group[k]=="south"]
        train = [dict(period="development",date=f"2026-11-{day:02d}",setup=9,station=k,
                      hours=dict(first=9),outcomes=dict(first=int(k!=b)))
                 for k in group for day in range(1,16)]
        case = dict(period="extension",date="2026-12-01",setup=9,station=a,hours=dict(first=9),
                    estimates=dict(history=[1/17,15],station_base=[16/77,75],sector_base=[1/47,45]))
        profiles = {k:dict(horizon=[1]*16,ocean=[.5]*16) for k in (a,b,c)}
        def fit(p):
            return t.predict(train,p,[(1,b),(2,c)],profiles,[40]*3)["rates"]
        rates = fit(case)
        self.assertEqual(rates["region"],(.5,30))
        self.assertEqual(rates["nearest"],(16/17,15))
        self.assertEqual(rates["farther"],(1/17,15))
        self.assertEqual(rates["upwind"],rates["nearest"])
        self.assertEqual(fit(dict(case,hours=dict(first=None))),{})
        # Flip all target outcomes. Only the local fits are allowed to move.
        for r in train:
            if r["station"]==a:
                r["outcomes"]["first"] = 0
        case["estimates"]["history"] = [16/17,15]
        changed = fit(case)
        self.assertEqual({k for k in rates if changed[k]!=rates[k]},{"local","local_clock"})
        with self.assertRaises(ValueError):
            fit(dict(case,outcomes={}))
        train[0]["date"] = case["date"]
        with self.assertRaises(ValueError):
            fit(case)

    def test_diagnostic_uses_strict_threshold_and_same_missing_truth(self):
        def item(p,met):
            return dict(rates=dict(nearest=(p,1),region=(.5,1)),outcomes=dict(first=met))
        rows = [item(.5,0),item(.75,0),item(.75,1),item(.75,None),dict(rates={})]
        r = t.score(rows,"nearest")
        self.assertEqual([r[k] for k in ("days","offers","resolved","flags","caught",
                         "false_flags","missed","flag_unknown")],[5,4,3,3,1,1,1,1])
        self.assertEqual(t.bounds([rows[3]],"nearest","region"),(-.1875,.3125))
        self.assertEqual(t.bounds([rows[3]],"nearest","nearest"),(0,0))
        self.assertIsNone(t.score(rows[-1:],"nearest")["brier"])

    def test_reviewed_tables_and_display(self):
        design = (t.HERE/"outing_transfer_design.md").read_text(encoding="utf8")
        self.assertEqual(hashlib.sha256(design.encode()).hexdigest(),t.DESIGN)
        result = view.build()
        rows = list(view.read("outing_transfer"))
        index = {(r["setup"],r["group"],r["member"],r["method"]):r for r in rows}
        self.assertEqual(len(index),360)
        self.assertEqual(len(list(view.read("outing_neighbors"))),12)
        for key,groups in result.items():
            for sample,point in groups.items():
                if key.startswith("development"):
                    self.assertNotIn("history",point)
                    continue
                setup = key[len("extension"):]
                kind = "station" if sample in t.lh.SECTORS else "week" if sample!="all" else "all"
                for m in t.METHODS:
                    r = index[setup,kind,sample,m]
                    self.assertEqual(int(r["offers"]),point["first"]["offers"])
                    if m in point["history"]:
                        self.assertEqual(point["history"][m],float(r["brier"]))
                    self.assertLessEqual(float(r["low"]),float(r["high"]))
                    self.assertEqual(int(r["flags"]),sum(int(r[k]) for k in
                                     ("caught","false_flags","flag_unknown")))
                    if kind=="station":
                        omitted = index[setup,"omit",sample,m]
                        total = index[setup,"all","all",m]
                        for col in ("days","offers","resolved","flags","caught","false_flags",
                                    "missed","flag_unknown","empty"):
                            self.assertEqual(int(r[col])+int(omitted[col]),int(total[col]))
        with mock.patch.dict(view.DIGESTS,outing_transfer=""):
            with self.assertRaises(ValueError):
                view.build()
