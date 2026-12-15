"""Small synthetic fixtures for optional display layers."""
from contextlib import redirect_stderr
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas_map import checked, encode, read_layers, simplify


class MapTests(unittest.TestCase):
    def test_simplification_preserves_bends_and_endpoints(self):
        p = [[0, 0], [1, 1], [10, 0], [10, 10]]
        self.assertEqual(simplify(p), [p[0], p[2], p[-1]])
        self.assertEqual(simplify([[0, 0], [4, 0], [0, 0]]), [[0, 0], [4, 0], [0, 0]])

    def test_layers_fail_independently(self):
        a, b, c = [-1100000, 260000], [-1100010, 260030], [-1100000, 260045]
        coast = dict(rings=[[a, b, c, a]])
        roads = dict(lines=[[[a, b]] for _ in range(4)], towns=[[*a, "Example", "town"]],
                     dates={"BC": "2026-01-02", "BCS": "2026-01-02"})
        with TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()):
            folder = Path(tmp)
            self.assertEqual(read_layers(folder), {})
            for key, data in (("shore", coast), ("roads", roads)):
                (folder/f"atlas-{key}.json").write_bytes(encode(
                    dict(sha256=sha256(encode(data)).hexdigest(), data=data)))
            self.assertEqual(read_layers(folder), dict(shore=coast, roads=roads))
            path = folder/"atlas-roads.json"
            path.write_bytes(path.read_bytes().replace(b"Example", b"Changed"))
            self.assertEqual(read_layers(folder), dict(shore=coast))
            (folder/"atlas-shore.json").write_bytes(b"{")
            self.assertEqual(read_layers(folder), {})
        with self.assertRaises(ValueError):
            checked(dict(rings=[[a, b, c, b]]), "shore")
        with self.assertRaises(ValueError):
            checked(dict(roads, towns=[[0, 0, "Wrong", "city"]]), "roads")
