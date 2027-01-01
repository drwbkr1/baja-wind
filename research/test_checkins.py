"""Offline examples. No private reports needed."""
import io
from contextlib import redirect_stdout
from copy import deepcopy
import unittest

import checkins


def sample(k=1, minute=30):
    return dict(id=f"{k:032x}", scoreVersion=1, recorded=f"2026-12-20T19:{minute:02d}:00.000Z",
                localHour=11, offset="GMT-8", feel="tolerable", shelter="open", match="previous",
                camp=dict(name="Example", id="a", state="BC", precision="area"),
                prefs=dict(wind=5, gust=15, daytime=75),
                wind=dict(init="2026-12-20T00:00:00Z", fetched="2026-12-20T06:10:00Z",
                          target="2026-12-20T19:00:00Z", speedKmh=9*1.609344, gustKmh=20,
                          fromDeg=0, cellLat=26, cellLon=-113, score=80))


def export(*rows):
    return dict(version=1, rows=list(rows))


def reading(**fields):
    m = dict(version=1,observed="2026-12-20T19:20:00.000Z",speed=4,unit="m/s",seconds=600,
             peak=8,heightM=2,fromDeg=0,instrument="Meter A")
    return dict(sample(),meter={**m,**fields})


class CheckIns(unittest.TestCase):
    def test_exposure_is_independent_and_optional(self):
        a = reading()
        b = dict(a,meterExposure="sheltered")
        for val in ("partial","open","sheltered"):
            checkins.validate(dict(a,meterExposure=val))
        for val in ("unknown","",None,1,["open"],{}):
            with self.assertRaises(ValueError):
                checkins.validate(dict(a,meterExposure=val))
        with self.assertRaises(ValueError):
            checkins.validate(dict(sample(),meterExposure="open"))
        with self.assertRaises(ValueError):
            checkins.unique_reports([export(a),export(b)])
        counts = checkins.meter_context([a,b,dict(b,shelter="unknown"),
                     dict(b,meterExposure="open",wind=None,match="missing"),
                     dict(reading(seconds=0,peak=None),meterExposure="open")])
        self.assertEqual(counts["unknown","total"],1)
        self.assertEqual(counts["unknown","both"],0)
        self.assertEqual(counts["sheltered","both"],1)
        self.assertEqual(counts["sheltered","different"],1)
        self.assertEqual(counts["open","total"],2)
        self.assertEqual(counts["open","matched"],0)
        self.assertEqual(counts["open","different"],0)

    def test_first_meter_choice_cannot_depend_on_shelter_or_coverage(self):
        first = dict(reading(),wind=None,match="late")
        second = dict(reading(observed="2026-12-20T19:24:00Z"),id=f"{2:032x}",meterExposure="open")
        out = io.StringIO()
        with redirect_stdout(out):
            checkins.report([export(second,first),export(first)])
        self.assertRegex(out.getvalue(),r"Unknown\s+1\s+0\s+0\s+0")
        self.assertNotIn("Open ",out.getvalue())
        self.assertNotIn("Meter A",out.getvalue())

    def test_reasons_preserve_first_report_and_separate_meter(self):
        early = dict(sample(2, 1), wind=None, match="missing")
        later = dict(reading(), reason="planned")
        other = dict(sample(3), reason="calm", camp=dict(sample()["camp"], id="b"))
        bundle = export(later, other, early)
        out = io.StringIO()
        with redirect_stdout(out):
            checkins.report([bundle, bundle])
        lines = [s.split() for s in out.getvalue().splitlines() if s.strip()]
        self.assertEqual([s for s in lines if s[0] in ("Unspecified", "Planned", "Felt")],
                         [["Felt","calm","1","0","1","0","0"],
                          ["Unspecified","1","0","1","0","1"],
                          ["Planned","1","0","1","0","0"]])
        self.assertNotIn("Example",out.getvalue())

    def test_reason_codes_and_conflicting_exports(self):
        for reason in ("planned","free","calm","windy","forecast"):
            checkins.validate(dict(sample(), reason=reason))
        for reason in (None, "", "unknown", "Unspecified", False, ["planned"], {}, 5):
            with self.assertRaises(ValueError):
                checkins.validate(dict(sample(), reason=reason))
        with self.assertRaises(ValueError):
            checkins.unique_reports([export(sample()), export(dict(sample(), reason="free"))])

    def test_meter_intervals_and_units(self):
        for unit,speed in [("mph",10),("m/s",4.4704),("km/h",16.09344),("kn",16.09344/1.852)]:
            row = reading(unit=unit,speed=speed,peak=None)
            checkins.validate(row)
            self.assertAlmostEqual(checkins.meter_mph(row["meter"]),10)
            self.assertEqual(checkins.meter_timing(row),"within_hour")
        for end,seconds,want in [("19:10:00.000",600,"within_hour"),("19:09:59.999",600,"cross_hour"),
                                 ("18:59:00",60,"cross_hour"),("19:00:00",0,"instant"),("19:20:00",None,"unknown")]:
            row = reading(observed=f"2026-12-20T{end}Z",seconds=seconds,speed=0,
                          peak=None,heightM=None,fromDeg=None,instrument="")
            checkins.validate(row)
            self.assertEqual(checkins.meter_timing(row),want)
        self.assertEqual(checkins.meter_timing(dict(reading(),wind=None,match="late")),"unmatched")
        self.assertIsNone(checkins.meter_timing(sample()))

    def test_invalid_meter_data(self):
        for patch in [dict(version=True),dict(observed="2026-12-20T19:30:00.001Z"),dict(lat=5),
                      dict(unit="kph"),dict(speed=-1),dict(speed="2"),dict(peak=3),
                      dict(peak=float("nan")),dict(seconds=0),dict(seconds=None),dict(seconds=30),
                      dict(heightM=0),dict(heightM=101),dict(fromDeg=361),dict(fromDeg=False),
                      dict(instrument="a"*41)]:
            with self.assertRaises(ValueError):
                checkins.validate(reading(**patch))

    def test_first_measurement_is_independent_of_first_impression(self):
        no_meter = sample(9,5)
        earlier = dict(reading(),wind=None,match="missing")
        repeat = dict(sample(2,24),meter=reading(observed="2026-12-20T19:21:00Z")["meter"])
        other = dict(sample(3,28),meter=reading(observed="2026-12-20T18:59:00Z")["meter"])
        data = [export(repeat,earlier),export(no_meter,other,earlier)]
        unique = checkins.unique_reports(data)
        self.assertEqual(len(unique),4)
        self.assertEqual(checkins.first_by_hour(unique),[no_meter])
        selected = checkins.first_by_hour(unique,meters=True)
        self.assertEqual(selected,[earlier,other])
        out = io.StringIO()
        with redirect_stdout(out):
            checkins.report(iter(data))
        self.assertIn("No forecast 1",out.getvalue())
        self.assertIn("Outside check-in hour 1",out.getvalue())
        self.assertNotIn("Meter A",out.getvalue())
        with self.assertRaises(ValueError):
            checkins.unique_reports([export(reading(),reading(peak=11))])

    def test_moves_renames_and_private_counts(self):
        def pin(k, site, name):
            return dict(sample(k,k),camp=dict(id="spot-"+site*64,name=name,precision="pin",state="BC"))
        a,b,c = pin(1,"a","Example"),pin(2,"a","Renamed"),pin(3,"b","Renamed")
        reports = [export(a,b,c),export(c,sample(4))]
        total,rows = checkins.first_reports(reports)
        self.assertEqual(total,4)
        self.assertEqual([r["id"] for r in rows],[a["id"],c["id"],sample(4)["id"]])
        out = io.StringIO()
        with redirect_stdout(out):
            checkins.report(iter(reports))
        self.assertIn("Private pins · First reports 2",out.getvalue())
        self.assertIn("Listed camps · First reports 1",out.getvalue())
        self.assertNotIn("spot-",out.getvalue())
        self.assertNotIn("Renamed",out.getvalue())
        for field,value in [("id","spot-a"),("id","camp-"+"a"*32),("lat",26),("precision","site"),
                            ("photo","private"),("name","  "),("name","x"*91)]:
            with self.assertRaises(ValueError):
                checkins.validate(dict(a,camp={**a["camp"],field:value}))

    def test_newer_file_leaves_the_report_unmatched(self):
        report = dict(sample(), match="superseded", wind=None)
        _, counts, matches = checkins.summarize([export(report)])
        self.assertEqual(matches, {"superseded": 1})
        self.assertEqual(counts["day", "unmatched", "tolerable"], 1)

    def test_overlapping_exports_and_same_hour(self):
        early = dict(sample(1, 5), match="late", wind=None)
        later = sample(2)
        other = sample(3)
        other["camp"]["id"] = "b"
        data = [export(later, early), export(early, other)]
        n, counts, matches = checkins.summarize(data)
        self.assertEqual(n, 3)
        self.assertEqual(matches, dict(previous=1, late=1))
        self.assertEqual(counts["day", "unmatched", "tolerable"], 1)
        self.assertEqual(counts["day", "80+", "tolerable"], 1)
        self.assertEqual(checkins.summarize(data), checkins.summarize(reversed(data)))
        with self.assertRaises(ValueError):
            checkins.summarize([export(early, dict(early, feel="too_windy"))])

    def test_local_period_and_unrounded_score(self):
        a = sample()
        a["wind"].update(speedKmh=9.01*1.609344, score=79.95)
        b = dict(sample(2), recorded="2026-12-21T01:00:00.000Z", localHour=17, match="old", wind=None)
        _, counts, _ = checkins.summarize([export(a,b)])
        self.assertEqual(counts["day", "below 80", "tolerable"], 1)
        self.assertEqual(counts["other", "unmatched", "tolerable"], 1)

    def test_reject_mismatch(self):
        row = sample()
        for name, value in (("fetched", row["wind"]["target"]), ("fetched", row["recorded"]),
                            ("target", "2026-12-20T18:00:00Z"), ("fromDeg", 361),
                            ("gustKmh", -1), ("speedKmh", 9), ("score", 79.99),
                            ("speedKmh", float("nan"))):
            bad = deepcopy(row)
            bad["wind"][name] = value
            with self.assertRaises(ValueError):
                checkins.validate(bad)
        for name, value in (("offset", "GMT-7"), ("localHour", 12), ("match", "invalid"),
                            ("shelter", "other"), ("id", "a"), ("wind", None)):
            with self.assertRaises(ValueError):
                checkins.validate(dict(row, **{name:value}))

    def test_prints_aggregates(self):
        out = io.StringIO()
        with redirect_stdout(out):
            checkins.report([export(sample())])
        self.assertIn("1 unique check-ins", out.getvalue())
        for value in ("Example", "2026", "GMT", "-113", sample()["id"]):
            self.assertNotIn(value, out.getvalue())
