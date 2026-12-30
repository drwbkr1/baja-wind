import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from outings import attach, favorites, region


class GuideChecks(unittest.TestCase):
    def test_independent_sources_and_ties(self):
        destinations = {("camp", "x"): ("X", 28), ("camp", "y"): ("Y", 28),
                        ("camp", "z"): ("Z", 28), ("diving", "x"): ("X", 28),
                        ("birding", "x"): ("X", 28), ("camp", "w"): ("W", 25)}
        def vote(publisher, url, picks, kind="camp"):
            return dict(activity=kind, publisher=publisher, url="https://" + url, picks=picks)
        guides = [vote("A", "a.example", ["x", "x", "z", "w"]),
                  vote("a", "other.example", ["x", "z"]),
                  vote("B", "b.example", ["x", "y", "w"]),
                  vote("Duplicate", "www.b.example/again", ["x"]),
                  vote("C", "c.example", ["y", "unknown"]),
                  vote("A", "a.example", ["x"], "birding"),
                  vote("C", "c.example", ["x"], "birding"),
                  vote("A", "a.example", ["x"], "diving")]
        stars = favorites(destinations, guides)
        self.assertEqual({(e["activity"], e["key"], len(e["sources"]), e["tied"]) for e in stars},
                         {("camp", "x", 2, True), ("camp", "y", 2, True),
                          ("camp", "w", 2, False), ("birding", "x", 2, False)})
        guides.append(vote("D", "d.example", ["y"]))
        self.assertFalse(any(e["activity"] == "camp" and e["key"] == "x"
                             for e in favorites(destinations, guides)))
        self.assertNotEqual(region(29.49), region(29.5))
        self.assertEqual(region(29.5), region(30))

    def test_optional_assets_and_location_binding(self):
        site = dict(id="alpha", name="Example", lon=-114, lat=28)
        image = b"\xff\xd8\xffexample\xff\xd9"
        item = dict(id="alpha", name="Example", point=[-114, 28], missing=0,
                    jpeg=base64.b64encode(image).decode(), sha256=hashlib.sha256(image).hexdigest())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def check(**change):
                layers = {}
                attach(layers, root, [dict(site, **change)])
                return layers.get("campViews", {}).get("alpha", {})
            self.assertEqual(check(), {})
            views = root / "atlas-views.json"
            views.write_text(json.dumps(dict(version=1, views=[item])))
            self.assertEqual(check()["satellite"]["jpeg"], item["jpeg"])
            self.assertFalse(check(lat=29))
            self.assertFalse(check(name="Other"))
            guide = root / "atlas-outings.json"
            data = dict(version=1, camps={"alpha": dict(item, gallery=dict(label="Link", url="javascript:bad"))},
                        birding=[], guides=[], checked_utc="2026-12-30")
            guide.write_text(json.dumps(data))
            self.assertEqual(set(check()), {"satellite"})
            data["camps"]["alpha"]["gallery"]["url"] = "https://example.com"
            guide.write_text(json.dumps(data))
            views.write_text(json.dumps(dict(version=1, views=[dict(item, sha256="changed")])))
            self.assertEqual(set(check()), {"gallery"})
            views.write_text("broken")
            self.assertEqual(set(check()), {"gallery"})
            self.assertFalse(check(lon=-113))
