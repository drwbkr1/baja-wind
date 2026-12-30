"""Synthetic area checks. No private coordinates or optional geography modules required."""
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import lead_area as a


def camp(x,**fields):
    return dict(point=[x,27],kind="camp_group",status="unverified",camp_positions=4,
                radius_km=1,span_km=1.6,**fields)


def ray(digits):
    return dict(rays=[digits.ljust(40,"0")]+["0"*40]*15)


class LeadArea(unittest.TestCase):
    def test_center_then_inner_and_outer_bearings(self):
        group = camp(-113)
        values = list(a.samples(group))
        self.assertEqual(len(set(values)),33)
        self.assertEqual(values[0],(27,-113))
        self.assertGreater(values[1][0],27)
        self.assertGreater(values[5][1],-113)
        self.assertLess(values[9][0],27)
        self.assertLess(values[13][1],-113)
        for i,p in enumerate(values[1:]):
            self.assertAlmostEqual(a.distance(values[0],p),1 if i>=16 else .5)

    def test_same_extremes_must_be_shared_on_both_maps(self):
        high,low = ray("3330"),ray("3000")
        self.assertEqual(a.contrasts([(high,high),(low,low)],4),[0])
        self.assertEqual(a.contrasts([(high,low),(low,high)],4),[])
        self.assertEqual(a.contrasts([(high,high),(low,ray("3100"))],4),[])
        self.assertEqual(a.contrasts([(high,high),(low,low)],40),[])
        self.assertEqual(a.contrasts([(high,high)],4),[])
        self.assertEqual(a.contrasts([],4),[])
        self.assertEqual(a.contrasts([(ray("3"*30),)*2,(ray("3"*10),)*2],40),[0])

    def test_all_listing_types_but_only_eligible_origins_and_distinct_points(self):
        def site(k,x,review="check_local",fee="free_reported"):
            return dict(id=k,name=k,lat=27,lon=x,precision="site",kind="dispersed",review=review,
                        fee_status=fee,shore="beach")
        rows = [site("a",-113),site("b",-113.2),site("c",-113.001,"hold","paid")]
        forecast = {"data":{r["id"]:{"lat":27,"lon":-113} for r in rows}}
        outside = a.project(27,-113,90,100500)
        groups = [camp(-113),dict(camp(-112),point=list(reversed(outside)))]
        got = a.coverage(groups,rows,forecast)
        self.assertEqual([r["id"] for r in got["matches"][0]],["a","c"])
        self.assertEqual(got["eligible"],2)
        self.assertEqual(len(got["gaps"]),2)
        second = got["gaps"][0]["areas"][1]
        self.assertFalse(second["centerInside"] or second["listed"])
        self.assertEqual(a.queue(got),[(2,1)])
        self.assertEqual(len(got["gaps"][1]["areas"]),1)
        forecast["data"]["b"]["lon"] = -113.2
        self.assertEqual(a.coverage(groups,rows,forecast)["gaps"],[])

    def test_no_reuse_after_radius_change_reordering_or_bad_cache(self):
        groups = [camp(-113),camp(-114)]
        item = dict(globalLand=True,localLand=False,landCount=14,near=[2],far=[])
        record = dict(inputs=a.signature(groups),checks=[item,dict(item,localLand=None,landCount=0,near=[])])
        with TemporaryDirectory() as folder, redirect_stderr(StringIO()):
            root = Path(folder)
            def put(data):
                (root/a.FILE).write_bytes(a.encode(dict(data=data,sha256=a.digest(a.encode(data)))))
            def attach(current):
                layers = dict(leads=current)
                a.attach(layers,root)
                self.assertEqual(layers["leads"],current)
                return layers.get("leadShore")
            self.assertIsNone(attach(groups))
            put(record)
            self.assertEqual(attach(groups),record["checks"])
            self.assertIsNone(attach(groups[::-1]))
            self.assertIsNone(attach([dict(groups[0],radius_km=2),groups[1]]))
            for change in (dict(near=[3,3]),dict(far=[16]),dict(landCount=34),dict(landCount=1),
                           dict(globalLand=0),dict(localLand=None),dict(extra="unexpected")):
                bad = deepcopy(record)
                bad["checks"][0].update(change)
                put(bad)
                self.assertIsNone(attach(groups))
            (root/a.FILE).write_text("invalid")
            self.assertIsNone(attach(groups))

    def test_uncovered_starts_count_once_per_area(self):
        first = dict(group=1,listed=False)
        other = dict(group=2,listed=False)
        known = dict(group=3,listed=True)
        gaps = [dict(id="a",areas=[first,first,other,known]),dict(id="b",areas=[other,known])]
        self.assertEqual(a.queue(dict(gaps=gaps)),[(2,2),(1,1)])

    def test_design_unchanged(self):
        text = (a.HERE/"lead_area_design.md").read_text(encoding="utf8")
        self.assertEqual(a.digest(text.encode()),a.DESIGN)


if __name__=="__main__":
    unittest.main()
