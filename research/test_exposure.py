"""Synthetic exposures, transfer boundaries, and paired coverage. No downloads."""
import copy
import csv
from datetime import timedelta
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import exposure as g
import exposure_sources as src
import exposure_study as study

HAVE_NUMPY = find_spec("numpy") is not None


class Geography(unittest.TestCase):
    def test_input_receipt_rejects_corruption_or_wrong_source(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"t.tif"
            path.write_bytes(b"123")
            record = dict(url="mock",source=src.SOURCES["surface"],bytes=3,sha256=src.sha(path),
                          retrieved_utc="2026-01-01T00:00:00+00:00")
            path.with_suffix(".json").write_text(json.dumps(record))
            self.assertEqual(src.verify(path,"mock","surface"),record)
            with self.assertRaisesRegex(ValueError,"Unexpected"):
                src.verify(path,"changed","surface")
            path.write_bytes(b"456")
            with self.assertRaisesRegex(ValueError,"Changed"):
                src.verify(path,"mock","surface")

    def test_postings_assign_shared_boundaries_once(self):
        self.assertEqual(g.posting(31,-116),((30,-116),0,0))
        self.assertEqual(g.posting(30.9999,-116.0001),((30,-116),0,0))
        self.assertEqual(g.posting(31.001,-116.001),((31,-117),1199,1199))
        with self.assertRaisesRegex(ValueError,"tile missing"):
            g.height({},31,-116)

    def test_rays_and_direction_wrap(self):
        self.assertEqual([g.sector(x) for x in (0,360,348.75,11.25,90,180,270)],[0,0,0,1,4,8,12])
        with self.assertRaises(ValueError):
            g.sector(-1)
        y,x = g.project(30,-114,90,10000)
        self.assertAlmostEqual(study.pilot.distance((30,-114),(y,x)),10.,places=7)
        self.assertGreater(x,-114)
        self.assertLess(g.project(30,-114,180,500)[0],30)

    @unittest.skipUnless(HAVE_NUMPY and find_spec("shapely"),"Optional spatial environment")
    def test_land_to_the_west_hill_to_the_north(self):
        import numpy as np
        import shapely
        # All points lie in one tile. The upper half has an abrupt rise north of the site.
        tile = np.zeros((1200,1200))
        tile[:590,:] = 100.
        mask = shapely.box(-115,30,-114.5,31)
        p = g.profile(30.5,-114.5,{(30,-115):tile},mask)
        self.assertTrue(p["land"])
        self.assertEqual(p["ocean"][4],1.)
        self.assertEqual(p["ocean"][12],0.)
        self.assertGreater(p["horizon"][0],4)
        self.assertEqual(p["horizon"][8],0.)

    def test_missing_direction_is_not_north_and_calm_has_no_exposure_term(self):
        panel = dict(horizon=list(range(16)),ocean=[0]*8+[1]*8)
        r = dict(speed=7,angle=None,init=study.FIRST,valid=study.FIRST+timedelta(hours=16))
        self.assertIsNone(study.features(r,panel))
        x = study.features(dict(r,angle=90),panel)
        self.assertAlmostEqual(x["east"],-7)
        self.assertAlmostEqual(x["north"],0)
        self.assertEqual(x["sea"],-3.5)
        self.assertEqual(x["reverse_sea"],3.5)
        for angle in [0,180]:
            self.assertEqual(study.features(dict(r,angle=angle,speed=0),panel)["hill"],0)

    @unittest.skipUnless(find_spec("PIL") and HAVE_NUMPY,"Optional spatial environment")
    def test_arbitrary_grayscale_tiff_cannot_pass_as_a_georeferenced_tile(self):
        from PIL import Image
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"wrong.tif"
            Image.new("F",(1200,1200)).save(path)
            with self.assertRaises((KeyError,ValueError)):
                src.tile(path,30,-115)


class Diagnostics(unittest.TestCase):
    def test_swaps_require_an_unambiguous_local_order_and_common_case(self):
        def pair(typical,one,two,km=175):
            return dict(km=km,outcome=dict(station_hour=typical,one=one,two=two))
        rows = [pair("correct","reversed","correct"),pair("reversed","correct","forecast_tie"),
                pair("observed_tie","observed_tie","observed_tie"),pair(None,"correct","correct"),
                pair("correct","correct",None),pair("reversed","reversed","correct",201)]
        result = study.reversal_counts(rows,("one","two"))
        self.assertEqual(result["one"],dict(reversals=1,detected=1,usual=1,false_reversals=1))
        self.assertEqual(result["two"],dict(reversals=1,detected=0,usual=1,false_reversals=0))

    def test_public_totals_and_per_region_breakdown(self):
        with (Path(__file__).parent/"summary"/"exposure.csv").open(encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        index = {(r["panel"],r["scope"],r["method"],r["group"]):r for r in rows}
        self.assertEqual(len(index),len(rows))
        for panel,hours,n in [("six",993,22),("omit_cabo_pulmo",825,11)]:
            for scope,methods in [("transfer",study.TRANSFER),("known",study.LOCAL)]:
                for m in methods:
                    overall,north,south = [index[panel,scope,m,k] for k in ("all","north","south")]
                    self.assertEqual((int(overall["hours"]),int(overall["pairs_200km"])),(hours,n))
                    for field in ("hours","pairs_200km","correct_200km","reversed_200km","ties_200km",
                                  "pairs_100km","correct_100km","observed_reversals","detected",
                                  "usual_order","false_reversals"):
                        self.assertEqual(int(overall[field]),int(north[field])+int(south[field]))
                    self.assertEqual(sum(int(overall[k]) for k in ("correct_200km","reversed_200km","ties_200km")),n)
                    for field in ("mae_mph","bias_mph"):
                        pooled = sum(float(r[field])*int(r["hours"]) for r in (north,south))/hours
                        self.assertAlmostEqual(pooled,float(overall[field]),delta=.000101)


@unittest.skipUnless(HAVE_NUMPY,"Optional NumPy regression")
class Models(unittest.TestCase):
    def setUp(self):
        self.xy = {k:(32-i/4 if s=="north" else 24-i/4,-114.)
                   for i,(k,s) in enumerate(study.CENTERS.items())}
        self.rows = []
        panel = dict(horizon=[0,4]*8,ocean=[.5]*16)
        for w in (0,1,2,3,5,6,7):
            init = study.FIRST+w*study.WEEK
            for j,k in enumerate(study.CENTERS):
                for d in range(7):
                    for h in study.base.HOURS:
                        t = init+timedelta(days=d,hours=h)
                        r = dict(station=k,init=init,valid=t,speed=3+j+h/4+d/3,angle=(d+h)*15%360,
                                 observed=7+j/2+d/3)
                        self.rows.append(dict(r,x=study.features(r,panel)))

    def test_ridge_intercept_analytic_slope_and_constant(self):
        data = [dict(speed=x,observed=x+2*x+1,x=dict(speed=x,flat=7)) for x in (1,3)]
        fit = study.ridge(data,("speed","flat"))
        self.assertAlmostEqual(fit["coef"]["speed"],2/1.1)
        self.assertEqual(fit["coef"]["flat"],0.)
        self.assertAlmostEqual(study.predict(fit,dict(speed=2,flat=7)),7)
        self.assertIsNone(study.predict(fit,None))

    def test_transfer_ignores_local_history_and_all_future_outcomes(self):
        first = study.experiment(self.rows,self.xy)
        shifted = [dict(r,observed=r["observed"]+30)
                   if study.CENTERS[r["station"]]=="north" or r["init"]>=study.FIRST+5*study.WEEK
                   else r for r in self.rows]
        second = study.experiment(shifted,self.xy)
        self.assertEqual(first["folds"]["north"],second["folds"]["north"])
        for a,b in zip(first["hours"],second["hours"],strict=True):
            if study.CENTERS[a["station"]]=="north":
                for m in study.TRANSFER:
                    self.assertEqual(a["predicted"][m],b["predicted"][m])
                self.assertNotEqual(a["predicted"]["offset"],b["predicted"]["offset"])

    def test_gap_scores_freeze_across_missing_labels_and_keep_attrition(self):
        a = study.experiment(self.rows,self.xy)
        start = study.FIRST+5*study.WEEK
        partial = [dict(r,observed=None) if r["station"]=="CABOPULMO" and
                   start<=r["valid"]<start+timedelta(hours=19) else r for r in self.rows]
        b = study.experiment(partial,self.xy)
        self.assertEqual(a["folds"],b["folds"])
        self.assertEqual([r["predicted_gap"] for r in a["decisions"]],[r["predicted_gap"] for r in b["decisions"]])
        self.assertEqual(b["groups"]["all"]["losses"]["hours"],{"observation":3})
        self.assertEqual(b["groups"]["all"]["losses"]["pairs"],{"observation":2})

    def test_omitted_site_cannot_enter_training_or_test(self):
        r = study.experiment(self.rows,self.xy,["CABOPULMO"])
        self.assertEqual(len(r["folds"]["north"]["donors"]),2)
        self.assertNotIn("CABOPULMO",r["folds"]["north"]["donors"])
        self.assertFalse(any(h["station"]=="CABOPULMO" for h in r["hours"]))
        self.assertFalse(any("CABOPULMO" in (d["a"],d["b"]) for d in r["decisions"]))

    def test_no_silent_fallback_if_too_few_donors(self):
        partial = [dict(r,observed=None) if r["station"] in ("CABOPULMO","LA_PAZ")
                   and r["init"]<study.FIRST+4*study.WEEK else r for r in self.rows]
        r = study.experiment(partial,self.xy)
        self.assertIsNone(r["folds"]["north"]["models"]["both"])
        self.assertEqual(r["groups"]["north"]["speed"]["both"]["n"],0)
        self.assertEqual(r["groups"]["north"]["losses"]["hours"],{"prediction":504})

    def test_missing_direction_prevents_full_pair_prediction(self):
        t = study.FIRST+timedelta(weeks=5,hours=16)
        data = [dict(r,x=None,angle=None) if r["station"]=="LA_PAZ" and r["valid"]==t else r
                for r in self.rows]
        r = study.experiment(data,self.xy)
        self.assertEqual(r["groups"]["all"]["losses"]["hours"],{"prediction":1})
        self.assertEqual(r["groups"]["all"]["losses"]["pairs"],{"prediction":2})

    def test_reject_embargo_and_missing_week(self):
        extra = copy.copy(self.rows[0])
        extra.update(init=study.FIRST+study.WEEK*4,valid=study.FIRST+study.WEEK*4+timedelta(hours=16))
        for bad in (self.rows+[extra],self.rows[1:]):
            with self.assertRaises(ValueError):
                study.experiment(bad,self.xy)
