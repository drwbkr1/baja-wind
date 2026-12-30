"""Synthetic fixtures. The private atlas, private inputs and network are never needed."""
from contextlib import redirect_stderr
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas_map import checked, read_layers
from places import SCALE, build


class PlacesTests(unittest.TestCase):
    def test_reviewed_dives(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder/"dive-centers.csv"
            path.write_text("name,area,lat,lon,source\nShop,Area,26.01,-111.5,ref\n", encoding="utf8")
            build("diving", folder, folder)
            layer = read_layers(folder)["diving"]
            self.assertEqual(layer["items"][0]["point"], [-11150000, 2601000])
            self.assertNotIn("source", layer["items"][0])
            with self.assertRaises(ValueError):
                checked(dict(layer, items=layer["items"]*2), "diving")
            path.write_text("name,area,lat,lon,source\nShop,Area,26.01,-111.5,\n", encoding="utf8")
            with self.assertRaises(ValueError):
                build("diving", folder, folder)
            self.assertEqual(read_layers(folder)["diving"], layer)
            (folder/"atlas-resupply.json").write_bytes(b"{}")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(read_layers(folder), {"diving": layer})

    def test_invalid_rings_and_places(self):
        a, b, c = [-11000000, 2600000], [-11000200, 2600010], [-11000200, 2601000]
        data = dict(scale=SCALE, edition="example",
                    items=[dict(code="030010001", name="Town", point=a, polygons=[[[a,b,c,a]]])])
        checked(data, "resupply")
        for change in (dict(polygons=[]), dict(polygons=[[]]), dict(point=[0,0]),
                       dict(name=" "), dict(polygons=[[[a,b,c]]]), dict(polygons=[[[a,b,b,a]]])):
            broken = deepcopy(data)
            broken["items"][0].update(change)
            with self.assertRaises(ValueError):
                checked(broken, "resupply")

    def test_locality_is_selected_by_code_and_retains_holes(self):
        try:
            import shapely
        except ImportError:
            self.skipTest("Only needed for compiling the resupply file")
        def square(x, y, size):
            return [[x,y],[x+size,y],[x+size,y+size],[x,y+size],[x,y]]
        rings = [[square(-111,26,.03),square(-110.99,26.01,.01)],[square(-111.2,26,.01)]]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"resupply.csv").write_text("cvegeo,label,evidence\n030010001,,Shop\n", encoding="utf8")
            for code in ("02","03"):
                doc = dict(totalReg=1, metadatos=dict(
                    Fuente_informacion_vectorial="INEGI. Marco Geoestadístico, diciembre de 2025"),
                    features=[dict(properties=dict(cvegeo=code+"0010001",nom_loc="Town"),
                                   geometry=dict(type="MultiPolygon", coordinates=rings,
                                                 crs=dict(properties=dict(name="EPSG:6365"))))])
                (folder/f"loc{code}.json").write_text(json.dumps(doc),encoding="utf8")
            build("resupply", folder, folder)
            item, = read_layers(folder)["resupply"]["items"]
            self.assertEqual(item["code"], "030010001")
            self.assertEqual(sorted(map(len,item["polygons"])), [1,2])
            self.assertEqual(item["name"], "Town")
