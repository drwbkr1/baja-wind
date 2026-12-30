"""Synthetic opposite-coast map checks. No local roads or real camps required."""
import copy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas_map import encode
import crossing_layer as c
from crossing_study import measure


def camp(key,x,coast):
    return dict(id=key,state="BC",review="check_local",kind="campground",
                lat=30.,lon=x,coast=coast)


class CrossingTests(unittest.TestCase):
    def setUp(self):
        self.rows = [camp("a",-116,"Pacific"),camp("b",-115,"Gulf"),camp("c",-114,"Inland")]
        self.data = dict(version=c.VERSION,source=c.source.GPKG_SHA,credit=c.source.CREDIT,
                         roster=c.fingerprint(self.rows),
                         links={"a|b":[110999.,150100.,109999.,143000.],
                                "b|a":["endpoint","endpoint",109000.,"disconnected"]})

    def test_direction_and_radius(self):
        self.assertEqual(set(c.pairs(self.rows)),{("a","b"),("b","a")})
        values = c.validate(self.data,self.rows)["a|b"]
        self.assertEqual(measure(values,150)["primary"],"within")
        self.assertEqual(measure(values,149)["primary"],"surface")
        self.assertEqual(measure(values,109)["primary"],"over")
        self.assertEqual(measure(values,109)["wider"],"surface")
        reverse = measure(self.data["links"]["b|a"],150)
        self.assertEqual((reverse["primary"],reverse["wider"]),("missing","partial"))
        self.rows[1]["review"] = "hold"
        self.assertFalse(c.pairs(self.rows))

    def test_inconsistent_scenarios(self):
        for values in ([150000,120000,110000,130000],[110000,150000,120000,130000],
                       [110000,"disconnected",None,130000],[110000,True,109000,130000],
                       ["endpoint","disconnected",115000,130000],[110000,float("nan"),100000,110000],
                       [0,100000,0,100000],[120000,110000],[120000,"disconnected","endpoint","endpoint"]):
            broken = copy.deepcopy(self.data)
            broken["links"]["a|b"] = values
            with self.assertRaises(ValueError):
                c.validate(broken,self.rows)

    def test_non_crossing_measurements_are_independent(self):
        keys = {("a","c"),("c","a"),("b","c"),("c","b")}
        self.assertEqual(set(c.pairs(self.rows,other=True)),keys)
        data = dict(self.data,version=c.OTHER_VERSION,
                    links={a+"|"+b:[225000,230000,223000,229000] for a,b in keys})
        c.validate(data,self.rows,other=True)
        with self.assertRaises(ValueError):
            c.validate(data,self.rows)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for filename,body in [(c.FILE,self.data),(c.OTHER_FILE,data)]:
                (folder/filename).write_bytes(encode(dict(data=body,sha256=sha256(encode(body)).hexdigest())))
            layers = {}
            c.attach(layers,folder,self.rows)
            self.assertEqual(layers["otherRoads"]["b|c"],[225,230,223,229])
            self.assertEqual(len(layers["crossings"]),2)
            (folder/c.FILE).write_bytes(b"{}")
            layers = {}
            c.attach(layers,folder,self.rows)
            self.assertEqual(set(layers),{"otherRoads"})
            self.rows[2]["lon"]+=.0001
            layers = {}
            c.attach(layers,folder,self.rows)
            self.assertFalse(layers)
        self.rows[2]["coast"] = "Gulf"
        self.assertEqual(set(c.pairs(self.rows,other=True)),{("b","c"),("c","b")})

    def test_checksum_pin_or_edition_change_hides_just_this_layer(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder/c.FILE
            record = dict(data=self.data,sha256=sha256(encode(self.data)).hexdigest())
            path.write_bytes(encode(record))
            layers = {}
            c.attach(layers,folder,self.rows)
            self.assertEqual(layers["crossings"]["a|b"],[110,150,109,143])
            self.assertEqual(layers["crossings"]["b|a"][-1],"disconnected")
            def fallback():
                layers = {"roads":{}}
                c.attach(layers,folder,self.rows)
                self.assertEqual(layers,{"roads":{}})
            self.rows[0]["lat"]+=.00001
            fallback()
            self.rows[0]["lat"] = 30.
            self.data["source"] = "different"
            path.write_bytes(encode(record))
            fallback()
            record["sha256"] = sha256(encode(self.data)).hexdigest()
            path.write_bytes(encode(record))
            fallback()
            path.write_bytes(b"{")
            fallback()
            path.unlink()
            fallback()
