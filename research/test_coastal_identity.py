"""Synthetic station pages for checking geography without reading wind measurements."""
import csv
from datetime import datetime, timezone
import gzip
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import coastal_identity as ci


def chart(label, key="ENSB"):
    return (f'<center><font>{label}<br>Operator</font></center>\n'
            f'<img src="vnow/twx.php?nsta={key}">\n').encode("latin-1")


def catalog(page="weather"):
    archive = '<a href="/DATOS/ENSB/">Minuto</a>'
    graph = '<a href="../../../emmc/webm/emmcx.php?nvar=now&nsta=ENSB&nday=2&R=1">Ensenada</a>'
    cells = ["ENS", "Activa", "M&eacute;xico", "Ensenada, B.C.", "30&deg;30'N", "114&deg;00'W"]
    if page=="weather":
        cells[3] = graph
        cells.extend(["", "1'", graph, archive])
    elif page=="download":
        cells.extend([archive, archive])
    else:
        cells[0] = "ENSM"
        cells.extend(["", "1'", graph.replace("ENSB","ENSM"),
                      '<a href="http://redmar.cicese.mx/emmc/DATA/SNQN/MIN/">datos</a>'])
    return ("<tr>"+"".join("<td>"+c+"</td>" for c in cells)+"</tr>").encode("ascii")


class CoastalIdentity(unittest.TestCase):
    def test_mixed_coordinate_formats(self):
        self.assertEqual(ci.position("30°30.5'N 114° 15' 00''W"), (30+30.5/60, -114.25))
        self.assertEqual(ci.position("30°30'30\"N 114°15'W"), (30+30.5/60, -114.25))
        for text in ("30°30.5'11''N 114°15'W", "30°60'N 114°15'W", "30°0'60''N 114°15'W",
                     "30°30'S 114°15'W", "30°30'N", "31°30'N 104°0'W", "30°30'N 114°15'E"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                ci.position(text)

    def test_trace_archive_and_weather_codes_separately_from_tide_data(self):
        for page in ("weather", "download"):
            data = catalog(page)
            self.assertEqual(ci.listing(data,page,"ENSB"), ((30.5,-114), "ENSB"))
            for wrong in (data*2, data.replace(b"ENSB",b"SNQL",1), data.replace(b"Ensenada",b"Other"),
                          data.replace(b"Activa",b"Inactiva"), data.replace(b"1'",b"5'") if page=="weather"
                          else data.replace(b"Minuto",b"Hora")):
                with self.assertRaises(ValueError):
                    ci.listing(wrong,page,"ENSB")
        self.assertEqual(ci.listing(catalog("tide"),"tide","ENSB")[1], "SNQN")

    def test_header_stops_before_samples_and_requires_the_matching_station(self):
        title = "Ensenada, B.C., México (30°30'N 114°0'W)"
        raw = chart(title)
        stream = BytesIO(raw+b"example sample\n")
        self.assertEqual(ci.header(stream,"ENSB"), raw)
        self.assertEqual(stream.read(), b"example sample\n")
        self.assertEqual(ci.heading(raw,"ENSB"), (30.5,-114))
        for invalid in (chart(title,"SNQL"), chart("Wrong place, México"), raw+b"more",
                        chart(title[:-2]), b"a"*2048, b"error"):
            with self.assertRaises(ValueError):
                ci.heading(invalid,"ENSB")
        missing = chart("Santa Rosalía, B.C.S, México", "STRB")
        self.assertIsNone(ci.heading(missing,"STRB"))

    def test_archive_speed_units_do_not_transfer_across_channels(self):
        note = b"VAISALA\n16. Dir viento <<ACTIVO>>\n17. Vel viento <<ACTIVO>>"
        self.assertEqual(ci.guide(note), "unspecified")
        self.assertEqual(ci.guide(note.replace(b"Vel viento",b"Vel viento (m/s)")), "m/s")
        with self.assertRaises(ValueError):
            ci.guide(note.replace(b"ACTIVO",b"NO ACTIVO"))
        with self.assertRaisesRegex(ValueError, "changed"):
            ci.metadata({k:b"wrong" for k,_ in ci.sources()})

    def test_missing_disagreement_and_agreement_are_different(self):
        xy = {"A":(30,-114), "B":(30.04,-114), "C":(27,-112)}
        groups = {"A":"a", "B":"a", "C":"c"}
        for point, status, change in [(None,"missing","missing"), (xy["A"],"agrees","same"),
                                      (xy["B"],"conflicts","same"), (xy["C"],"conflicts","different")]:
            item = dict(catalog=xy["A"], tide=xy["C"], chart=point, unit="unspecified",
                        tide_code="T", tide_link="X")
            public = ci.compare("demo",item,xy,groups,{"demo":xy["A"],"second":xy["C"]})["public"]
            self.assertEqual((public["chart_location"],public["nearby_groups"]), (status,change))
            self.assertEqual(public["use"],"metadata_only")
            self.assertEqual(public["chart_gap_km"]=="", point is None)
            self.assertEqual(public["chart_closest_channel"],"" if point is None else
                             "second" if point==xy["C"] else "demo")
            self.assertNotIn("catalog",public)
            self.assertNotIn("chart",public)

    def test_bad_receipts_stop_an_offline_replay(self):
        with TemporaryDirectory() as folder, patch.object(ci,"urlopen",side_effect=AssertionError):
            for key,url in ci.sources():
                record = dict(url=url, received_utc=datetime.now(timezone.utc).isoformat(), bytes=1,
                              sha256=ci.coast.digest(b"x"),text="x")
                path = Path(folder)/(key+".json.gz")
                path.write_bytes(gzip.compress(json.dumps(record).encode()))
            self.assertEqual(len(ci.load(Path(folder))[0]),9)
            for changes in ({"url":"wrong"},{"text":"y"},{"bytes":0},{"received_utc":"2011-01-01T00:00:00+00:00"}):
                path.write_bytes(gzip.compress(json.dumps(dict(record,**changes)).encode()))
                with self.assertRaises(ValueError):
                    ci.load(Path(folder))

    def test_public_table_distinguishes_missing_values_from_zero(self):
        with (Path(__file__).parent/"summary"/"coastal_identity.csv").open(encoding="utf-8") as f:
            rows = {r["channel"]:r for r in csv.DictReader(f)}
        self.assertEqual(set(rows),set(ci.KEYS))
        self.assertEqual(rows["ENSB"]["chart_gap_km"],"0.00")
        self.assertEqual(rows["STRB"]["chart_gap_km"],"")
        self.assertGreater(float(rows["SNQL"]["chart_gap_km"]),500)
        self.assertEqual(rows["SNQL"]["chart_closest_channel"],"STRB")
        self.assertEqual(rows["SNQL"]["chart_closest_km"],"0.030")
        self.assertEqual(rows["SNQL"]["nearby_groups"],"different")
        self.assertEqual({r["use"] for r in rows.values()},{"metadata_only"})


if __name__=="__main__":
    unittest.main()
