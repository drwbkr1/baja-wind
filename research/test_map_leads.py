"""Only synthetic examples. Neither source needs to be online when building the atlas."""
import base64
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import map_leads as leads


class MapLeads(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root/leads.FILE
        self.table = (b"kind,latitude,longitude,status,camp_positions,radius_km,span_km\r\n"
                      b"water,28,-114,unverified,,,\r\n"
                      b"camp_group,29,-115,unverified,5,0.9,1.4\r\n")
        self.water = dict(kind="water",status="unverified")
        self.camp = dict(kind="camp_group",status="unverified",camp_positions=5,radius_km=0.9,span_km=1.4)

    def geo(self,points=None):
        if points is None:
            points = [([-115,29],self.camp),([-114,28],self.water)]
        return json.dumps(dict(type="FeatureCollection",features=[
            dict(type="Feature",geometry=dict(type="Point",coordinates=point),properties=props)
            for point,props in points])).encode()

    def test_reordered_exports_embed_each_reference_once(self):
        table = b"\xef\xbb\xbf"+self.table
        rows = leads.stage(table,self.geo(),self.root)
        self.assertEqual(rows,[dict(point=[-114,28],**self.water),dict(point=[-115,29],**self.camp)])
        saved = json.loads(self.path.read_bytes())
        self.assertEqual(saved["data"]["csv"],leads.digest(table))
        self.assertEqual(saved["data"]["geojson"],leads.digest(self.geo()))
        layers = {"windPoints":[1]}
        leads.attach(layers,self.root)
        self.assertEqual(layers,dict(windPoints=[1],leads=rows))

    def test_exports_must_agree_and_preserve_previous_import(self):
        leads.stage(self.table,self.geo(),self.root)
        prior = self.path.read_bytes()
        for change in (self.table.replace(b"0.9",b"1.0"),self.table.replace(b"28",b"27"),
                       self.table.replace(b"water",b"camp_group"),self.table.replace(b"unverified",b"verified"),
                       self.table.replace(b",,,",b",4,,"),self.table+b"water,28,-114,unverified,,,\n",
                       self.table.splitlines()[0]+b"\n",self.table+b"water,27,-114,unverified,,,\n"):
            with self.assertRaises(ValueError):
                leads.stage(change,self.geo(),self.root)
            self.assertEqual(prior,self.path.read_bytes())

    def test_optional_images_require_same_group_center_span_and_intact_bytes(self):
        rows = leads.stage(self.table,self.geo(),self.root)
        group = rows[1]
        span = leads.view_span(group)
        self.assertGreater(span, 2000*group["radius_km"])
        jpeg = b"\xff\xd8\xffsynthetic\xff\xd9"
        item = dict(group=group, point=group["point"], span=span, missing=1,
                    jpeg=base64.b64encode(jpeg).decode(), sha256=leads.digest(jpeg))
        for change in ({}, {"group":dict(group,radius_km=2)}, {"span":span+500},
                       {"point":[-116,29]}, {"sha256":"bad"}, {"jpeg":"broken"}):
            (self.root/leads.VIEWS).write_text(json.dumps(dict(version=1,views=[item|change])))
            layers = {}
            with contextlib.redirect_stderr(io.StringIO()):
                leads.attach(layers,self.root)
            self.assertEqual(layers["leads"],rows)
            if change:
                self.assertNotIn("leadViews",layers)
            else:
                self.assertEqual(layers["leadViews"],[dict(jpeg=item["jpeg"],gaps=True,span=span)])

    def test_reject_unsafe_or_inconsistent_geometry(self):
        pair = ([-114,28],self.water)
        for p in ([pair,pair], [pair], [pair,([29,-115],self.camp)], [pair,([-115,29,0],self.camp)],
                  [pair,([-115,29],dict(self.camp,camp_positions=True))],
                  [pair,([-115,29],dict(self.camp,source="extra"))],
                  [pair,([-115,29],dict(self.camp,radius_km=float('nan')))]):
            with self.assertRaises(ValueError):
                leads.stage(self.table,self.geo(p),self.root)
        self.assertFalse(self.path.exists())

    def test_bad_or_missing_optional_layer_preserves_everything_else(self):
        layers = {"roads":1,"diving":2}
        leads.attach(layers,self.root)
        self.assertEqual(len(layers),2)
        leads.stage(self.table,self.geo(),self.root)
        data = self.path.read_bytes()
        for bad in (data.replace(b"unverified",b"unreviewed"),data[:-1],b"{}",b"null"):
            self.path.write_bytes(bad)
            with contextlib.redirect_stderr(io.StringIO()) as msg:
                leads.attach(layers,self.root)
            self.assertIn("unavailable",msg.getvalue())
            self.assertEqual(layers,{"roads":1,"diving":2})


if __name__=="__main__":
    unittest.main()
