"""Synthetic road reports and distance checks for the offline atlas."""
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

import road_margin as margin
import road_notes as notes


class Reports(unittest.TestCase):
    sites = [dict(id=k,lat=y,lon=-114) for k,y in zip("abc",range(25,28))]
    base = dict(title="Confirm detour",note="Check the road locally.",checked="2026-11-20",
                reported="2026-11-19",sources=["https://example.org/notice"],
                ends=[[["a",25,-114],["b",26,-114]],[["c",27,-114]]])

    def test_only_cross_group_and_both_directions(self):
        result = notes.checked([self.base],self.sites)
        self.assertEqual(set(result),{"a|c","c|a","b|c","c|b"})
        self.assertEqual(result["a|c"],result["c|a"])
        self.assertNotIn("ends",result["a|c"])

    def test_stale_pins_duplicate_pairs_and_invalid_sources(self):
        for change in [dict(ends=[[["a",25.1,-114]],[["b",26,-114]]]),
                       dict(ends=[[["a",25,-114]],[["a",25,-114]]]),
                       dict(checked="2026-11-18"),dict(title=""),dict(note="x\ny"),
                       dict(sources=[]),dict(sources=["javascript:bad()"]),dict(sources=["https://%zz/"]),
                       dict(sources=["https://.bad.host/"]),dict(sources=["https://bad-.host/"]),
                       dict(sources=["https://user:pass@example.org/a"])]:
            with self.assertRaises(ValueError):
                notes.checked([{**self.base,**change}],self.sites)
        with self.assertRaises(ValueError):
            notes.checked([self.base,self.base],self.sites)

    def test_missing_or_broken_notes_preserve_other_layers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            layers = dict(roads=True)
            notes.attach(layers,root,self.sites)
            self.assertEqual(layers,dict(roads=True))
            for raw in ["{",json.dumps([self.base])]:
                (root/notes.FILE).write_text(raw,encoding="utf8")
                with redirect_stderr(StringIO()) as err:
                    notes.attach(layers,root,self.sites[:2])
                self.assertIn("unavailable",err.getvalue())
                self.assertEqual(layers,dict(roads=True,roadNotes=None))


class Margin(unittest.TestCase):
    def test_setup_and_distance_count_each_move_once(self):
        a = dict(origin="a",destination="b",limit=80,noon=True,afternoon=False)
        rows = [(a,80),(a,81),({**a,"afternoon":True},70),(a,"endpoint"),(a,"disconnected")]
        out = margin.count(rows)
        self.assertEqual((out["calls"],out["drives"],out["at_limit"],out["over"]),(5,1,1,1))
        self.assertEqual((out["within_0"],out["noon_0"],out["afternoon_0"]),(2,2,1))
        self.assertEqual((out["within_10"],out["within_25"],out["endpoint"],out["disconnected"]),(1,0,1,1))
        self.assertEqual((out["lost_drives_10"],out["lost_drives_25"]),(1,1))

    def test_drives_lost_require_a_passing_initial_distance(self):
        a = dict(origin="a",destination="b",limit=50,noon=True,afternoon=True)
        rows = [(a,40),(a,45),({**a,"destination":"c"},51),({**a,"destination":"d"},"missing")]
        out = margin.count(rows)
        self.assertEqual((out["lost_drives_5"],out["lost_drives_10"],out["lost_drives_25"]),(0,1,1))
        with self.assertRaises(ValueError):
            margin.count([(a,"unexpected")])

    def test_minimum_whole_km_and_missing(self):
        case = dict(origin="a",destination="b",minimum=31,osm=None)
        roads = {("a","b",r,m):dict(state="found",metres=31800)
                 for m in margin.rn.MODES for r in margin.rn.RADII}
        roads["a","b",1,"local"] = dict(state="endpoint",metres=None)
        roads["a","b",3,"motor"] = dict(state="found",metres=28400)
        values = dict(margin.lengths(case,roads))
        self.assertEqual(values["osm","","floor"],"missing")
        self.assertEqual(values["local",1,"ceil"],"endpoint")
        self.assertEqual(values["motor",1,"ceil"],32)
        self.assertEqual(values["motor",1,"floor"],31)
        self.assertEqual(values["motor",3,"ceil"],31)
        roads["a","b",1,"local"]["metres"] = 0
        with self.assertRaises(ValueError):
            list(margin.lengths(case,roads))


if __name__=="__main__":
    unittest.main()
