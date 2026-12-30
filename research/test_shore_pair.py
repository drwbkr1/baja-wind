"""No real coordinates, source downloads or personal observations."""
from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas_map import encode
import shore_pair as coast
import shore_pair_study as study

try:
    import shapely as sh
except ImportError:
    sh = None


def profile(n,land):
    return dict(land=land,rays=[str(n)*40]*16)


class ComparisonTests(unittest.TestCase):
    def test_direction_changes_and_unpaired_points(self):
        def pair(lat):
            return dict(pin=dict(profile(3,True),point=[lat,-111]),cell=dict(profile(0,True),point=[26,-111]))
        entries = dict(a=pair(25),b=pair(27),c=pair(28))
        local = {(25,-111):profile(0,True),(26,-111):profile(3,True),
                 (27,-111):profile(3,True),(28,-111):None}
        item = study.sector_counts(entries,local,40)
        self.assertEqual((item["unknown"],item["reversed"],item["global_only"]),(16,16,16))
        self.assertEqual((item["points_affected"],item["pins_affected"]),(1,2))

    def test_independent_fallbacks_and_integrity(self):
        rows = [dict(id="a",lat=25,lon=-111)]
        pair = dict(pin=dict(profile(0,True),point=[25,-111]),cell=dict(profile(1,True),point=[26,-111]))
        entry = dict(pin=[25,-111],cell=[26,-111],pinCounts=[0]*16,cellCounts=[40]*16,near=True,
                     localLand=True,globalLand=True,lines=[[[0,0],[0,5]]],profile=sha256(encode(pair)).hexdigest())
        data = dict(version=coast.VERSION,globalSource=coast.wind.source.COAST_SHA,sources=coast.SOURCES,
                    sites=dict(a=entry))
        roads = dict(approaches=dict(a=dict(water=[1])),roads=dict(sources=coast.SOURCES))
        def check(**layers):
            coast.attach(layers,folder,rows)
            return ("shorePair" in layers,"upwindPair" in layers)
        with TemporaryDirectory() as path, redirect_stderr(StringIO()):
            folder = Path(path)
            f = folder/coast.FILE
            def write():
                f.write_bytes(encode(dict(data=data,sha256=sha256(encode(data)).hexdigest())))
            self.assertEqual(check(**roads),(False,False))
            write()
            self.assertEqual(check(**roads),(True,False))
            self.assertEqual(check(upwind=dict(a=pair)),(False,True))
            self.assertEqual(check(**roads,upwind=dict(a=pair)),(True,True))
            pair["cell"]["point"][0] += .01
            self.assertEqual(check(**roads,upwind=dict(a=pair)),(True,False))
            rows[0]["lat"] = 24
            self.assertEqual(check(**roads),(False,False))
            rows[0]["lat"] = 25
            entry["pinCounts"][1] = 121
            write()
            self.assertEqual(check(**roads),(False,False))
            f.write_text('{"sha256":"changed","data":{}}')
            self.assertEqual(check(**roads),(False,False))

    @unittest.skipIf(sh is None,"Use the geography environment")
    def test_oriented_land_and_broken_coast(self):
        point = (25,-111)
        start,end = (-111,24),(-111,26)
        def mask(lines):
            tree = sh.STRtree([sh.LineString(line) for line in lines])
            return coast.local_land(tree,point,12)
        land = mask([[start,end]])
        self.assertTrue(land.covers(sh.Point(-111.01,25)))
        self.assertTrue(land.covers(sh.Point(-111,25)))
        self.assertFalse(land.covers(sh.Point(-110.99,25)))
        self.assertIsNone(mask([[start,end],[end,start]]))
        self.assertIsNone(mask([[start,(-111,25)]]))
        self.assertIsNone(mask([[start,(-111,25)],[end,(-111,25)]]))
        self.assertIsNone(mask([]))
