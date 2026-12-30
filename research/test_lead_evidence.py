"""Synthetic access reports only. Never read the user's private atlas."""
from contextlib import redirect_stderr
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import lead_evidence as evidence


class AccessTest(unittest.TestCase):
    def setUp(self):
        self.a = dict(point=[-115, 28], kind="camp_group", status="unverified",
                      camp_positions=5, radius_km=1, span_km=2)
        self.b = dict(self.a, point=[-113, 28])
        self.water = dict(point=self.a["point"], kind="water", status="unverified")
        self.report = dict(group=evidence.key(self.a), kind="locality", place="Example",
                           point=[-115, 28.005], note="Overnight access unclear.",
                           checked="2024-02-29",
                           sources=[dict(title="Guide", url="https://example.org/guide")])

    def test_order_and_reduced_output(self):
        record = self.report
        for kind in ("paid_park", "locality", "boundary"):
            other, selected = evidence.checked([dict(record, kind=kind)], [self.b, self.a])
            self.assertIsNone(other)
            self.assertEqual(selected["kind"], kind)
            self.assertAlmostEqual(selected["km"], 0.556, places=3)
            self.assertEqual(set(selected), {"kind", "note", "sources", "checked", "km", "place"})

    def test_changed_group_or_duplicates(self):
        for field, value in (("point", [-115, 28.001]), ("radius_km", 1.1),
                             ("span_km", 3), ("camp_positions", 6)):
            with self.assertRaises(ValueError):
                evidence.checked([self.report], [dict(self.a, **{field:value})])
        with self.assertRaises(ValueError):
            evidence.checked([self.report, self.report], [self.a])

    def test_bad_source_or_match(self):
        for change in (dict(place=""), dict(note="bad\ntext"), dict(checked="2024-02-30"),
                       dict(checked="2999-01-01"), dict(checked="20240229"), dict(sources=[]),
                       dict(verified=True), dict(kind="free"), dict(point=[28, -115]),
                       dict(point=[-115, 28.01]), dict(point=[-115, float("nan")]),
                       dict(point=[-115, True]), dict(group=evidence.key(self.water))):
            with self.assertRaises(ValueError):
                evidence.checked([dict(self.report, **change)], [self.a])
        for url in ("javascript:alert(1)", "https://a:b@example.org/",
                    "https://bad.org\\@example.org", "file:///guide", "http://example.org"):
            with self.assertRaises(ValueError):
                evidence.checked([dict(self.report, sources=[dict(title="Guide", url=url)])], [self.a])

    def test_optional_layer(self):
        with TemporaryDirectory() as temp, redirect_stderr(io.StringIO()) as err:
            folder = Path(temp)
            layers = dict(leads=[self.water, self.b, self.a])
            saved = deepcopy(layers)
            evidence.attach(layers, folder)
            self.assertEqual(layers, saved)
            for body in ("{", "null", "[null]", json.dumps([dict(self.report, group=[])])):
                (folder / evidence.FILE).write_text(body, encoding="utf8")
                evidence.attach(layers, folder)
                self.assertEqual(layers, saved)
            self.assertNotIn(self.report["place"], err.getvalue())
            (folder / evidence.FILE).write_text(json.dumps([self.report]), encoding="utf8")
            evidence.attach(layers, folder)
            self.assertIsNone(layers["leadEvidence"][0])
            self.assertEqual(layers["leadEvidence"][1]["place"], self.report["place"])
            self.assertEqual(layers["leads"], saved["leads"])
