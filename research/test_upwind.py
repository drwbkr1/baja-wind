"""Synthetic points only. Standard library tests do not need the shoreline archive."""
from contextlib import redirect_stderr
from copy import deepcopy
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas_map import encode
import upwind_layer as layer
import upwind_study as study


def entry():
    def p(y,n):
        return dict(point=[y,-111],land=True,rays=[str(n)*40]*16)
    return dict(pin=p(26,0),cell=p(26.1,0))


class ShoreTests(unittest.TestCase):
    def test_sign_and_control(self):
        diffs = {"x":[.6]+[0]*7+[-.2]+[0]*7}
        for angle in [0,360,348.75]:
            self.assertEqual(study.features(dict(speed=10,angle=angle,station="x"),diffs),
                             dict(contrast=6,opposite_contrast=-2))
        self.assertEqual(study.features(dict(speed=10,angle=180,station="x"),diffs),
                         dict(contrast=-2,opposite_contrast=6))

    def test_wraparound_adjacency_and_distinct_points(self):
        a,b,c = entry(),entry(),entry()
        for item in (a,b,c):
            item["pin"]["rays"][0] = "3330"*10
        a["pin"]["rays"][15] = "3"*40
        b["cell"]["rays"][1] = "3"*40
        b["cell"]["point"][0] += .1
        c["pin"]["rays"][1] = "3"*20+"0"*20
        c["pin"]["rays"][0] = "0"*40
        marks = list(study.describe(dict(a=a,b=b,c=c)))
        self.assertEqual([(r["pins"],r["points"]) for r in marks],[(3,2),(0,0),(2,2),(1,1),(3,2)])

    def test_reject_malformed_or_conflicting_points(self):
        data = dict(version=layer.VERSION,source=layer.source.COAST_SHA,credit=layer.source.SOURCES["shore"],
                    sites=dict(a=entry(),b=entry()))
        self.assertEqual(len(layer.validate(data)),2)
        for ray in ("3"*40,"4"*40,"3"*39,"3"*41,"",None):
            item = deepcopy(data)
            item["sites"]["a"]["cell"]["rays"][0] = ray
            self.assertRaises(ValueError,layer.validate,item)

    def test_skip_bad_record_and_changed_points(self):
        rows = [dict(id=k,lat=26,lon=-111) for k in ("a","b")]
        weather = dict(data={k:dict(lat=26.1,lon=-111) for k in ("a","b")})
        with TemporaryDirectory() as root, redirect_stderr(StringIO()):
            folder = Path(root)
            file = folder/layer.FILE
            def attached():
                layers = {}
                layer.attach(layers,folder,rows,weather)
                return set(layers.get("upwind",{}))
            self.assertFalse(attached())
            data = dict(version=layer.VERSION,source=layer.source.COAST_SHA,credit=layer.source.SOURCES["shore"],
                        sites=dict(a=entry(),b=entry()))
            digest = sha256(encode(data)).hexdigest()
            for bad in (b"{",encode(dict(data=data,sha256="bad"))):
                file.write_bytes(bad)
                self.assertFalse(attached())
            file.write_bytes(encode(dict(data=data,sha256=digest)))
            self.assertEqual(attached(),{"a","b"})
            rows[0]["lat"] += .01
            self.assertEqual(attached(),{"b"})
            weather["data"]["b"]["lon"] -= .01
            self.assertFalse(attached())
