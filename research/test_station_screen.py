"""Synthetic support, geography and retrospective article checks. No private data needed."""
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

import station_screen as s


def good_timing():
    return s.summarize([(j%9+1,"ok") for j in range(448)])


LAND = dict(zone="peninsula",shore_km=5.,surface=30.,catalog=45.)


class Reports(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(s.collect.SCHEMA)
        self.panel = {"X":dict(name="Example",state="Baja",agency="SMN",lat=27.,lon=-114.)}
        self.receipts = []

    def add(self,date,observations):
        key = "obs/X/"+date[:10]
        url = "https://example.org/?nombre_estacion=Example"
        body = ["test","","station,Example","state,Baja","","lat,27","lon,-114","Altitud,45","",
                "Local,Fecha UTC,Rapidez de viento (km/h),Rapidez de ráfaga (km/h),Dirección del viento"]
        body += [f",2026-10-05T{hour},{value},," for hour,value in observations]
        raw = "\n".join(body).encode()
        h = sha256(raw).hexdigest()
        self.db.execute("INSERT INTO raw VALUES (?,?,?,?,?,?)",(key,date,url,h,gzip.compress(raw),"{}"))
        self.receipts.append((key,url,date,h))

    def screen(self,held=None):
        return s.station_hours(self.db,self.panel,held or {},self.receipts,dict(X=45))["X"]

    def test_valid_zero_conflict_revision_and_cutoff(self):
        self.add("2026-10-06T12:00:00",[("16:00:01",0),("17:00:00",5),("18:00:02",7),
                 ("18:00:04",7),("19:01:00",7),("20:00:00",170),("21:00:00",3)])
        self.add("2026-10-07T12:00:00",[("17:00:00",5),("17:00:00",6),("20:00:00",4)])
        self.add("2026-12-15T01:00:00",[("16:00:01",8),("17:00:00",2)])
        info = self.screen()
        self.assertEqual(info["mask"][:8],[True,False,False,False,True,True,False,False])
        self.assertEqual((info["hours"],info["zeros"],info["reasons"]["ambiguous"]),(3,1,2))
        self.assertEqual(self.screen({"X":"hold"})["hours"],0)

    def test_corrupt_receipt_and_elevation_mismatch_stop_the_replay(self):
        self.add("2026-10-06T12:00:00",[("16:00:01",3)])
        with self.assertRaisesRegex(ValueError,"Elevation"):
            s.station_hours(self.db,self.panel,{},self.receipts,dict(X=35))
        self.db.execute("UPDATE raw SET compressed=?",(gzip.compress(b"corrupt"),))
        with self.assertRaisesRegex(ValueError,"payload"):
            self.screen()


class Screening(unittest.TestCase):
    def test_complete_series_can_still_be_suspect(self):
        samples = [(2.,"ok")]*24 + [(i+1.,"ok") for i in range(424)]
        self.assertEqual(s.exclusions(s.summarize(samples),LAND,5),["constant"])
        samples[0] = (None,"missing")
        self.assertEqual(s.exclusions(s.summarize(samples),LAND,5),[])
        self.assertEqual(s.exclusions(s.summarize([(None,"missing")]*448),LAND,5),["coverage"])
        self.assertEqual(s.exclusions(dict(good_timing(),minimum=19),LAND,10),["coverage"])

    def test_competing_reasons_and_thresholds(self):
        shore = dict(LAND,shore_km=.25,surface=0.,catalog=26.)
        self.assertEqual(s.exclusions(good_timing(),shore,5),["mismatch","water_edge"])
        self.assertEqual(s.exclusions(good_timing(),dict(shore,catalog=25.),5),["water_edge"])
        geo = dict(LAND,shore_km=10.,surface=125.,catalog=100.)
        self.assertEqual(s.exclusions(good_timing(),geo,10),[])
        self.assertEqual(s.exclusions(good_timing(),dict(geo,zone="island"),5),["island","inland"])

    def test_nearby_link_and_shared_cell_are_transitive(self):
        xy = {"A":(30.,-114.),"B":(30.05,-114.),"C":(30.2,-114.),"D":(30.6,-114.)}
        cells = dict(xy,C=xy["B"])
        self.assertEqual(s.location_groups(xy,cells),dict(A="A",B="A",C="A",D="D"))
        cells.pop("C")
        with self.assertRaisesRegex(ValueError,"Unmapped"):
            s.location_groups(xy,cells)

    def test_pair_coverage_requires_common_hours_on_each_day(self):
        a,b = [True]*448,[True]*448
        a[0] = a[1] = b[2] = False
        a[3*8] = a[3*8+1] = False
        b[6*8:7*8] = [False]*8
        days,windows = s.coverage(a,b)
        self.assertEqual(days[:7],[5,8,8,6,8,8,0])
        self.assertEqual(windows,[False]+[True]*15)

    def test_maximum_matching_is_not_greedy(self):
        self.assertEqual(s.disjoint([("A","B"),("A","C"),("B","D")]),2)
        self.assertEqual(s.disjoint([("A","B"),("B","A"),("A","C")]),1)
        self.assertEqual(s.disjoint([]),0)

    def test_old_geography_held_id_and_new_comparison(self):
        panel = {k:dict(lat=y,lon=-115.,agency="SMN") for k,y in
                 [("A",30.),("B",30.05),("C",31.),("D",31.3),("E",31.5)]}
        held = {"E":"hold"}
        cells = {k:(v["lat"],v["lon"]) for k,v in panel.items() if k not in held}
        with patch.object(s,"SECTORS",{"A":"north"}), patch.object(s,"OLD",{"A"}):
            screen = s.screen(panel,held,cells,{k:good_timing() for k in cells},dict.fromkeys(cells,LAND),10)
        self.assertEqual([r["state"] for r in screen["stations"].values()],
                         ["reference","near_prior","candidate","candidate","identity_hold"])
        self.assertEqual(sorted(row["new"] for row in screen["pairs"]),[1,1,2])
        self.assertEqual(screen["counts"][-1]["disjoint"],1)
        report = {"screens":dict.fromkeys(("5","10","20"),screen),"timing":dict.fromkeys(cells,good_timing())}
        saved = json.loads(json.dumps(report,sort_keys=True))
        for table in ("stations","pairs","counts"):
            self.assertEqual(s.csv_output(report,table),s.csv_output(saved,table))


class PublicTables(unittest.TestCase):
    def test_unique_station_and_pair_counts(self):
        def read(name):
            with (Path(__file__).parent/"summary"/("station_"+name+".csv")).open(encoding="utf-8") as f:
                return list(csv.DictReader(f))
        sites = read("screen")
        self.assertEqual(len(sites),len({r["station"] for r in sites}))
        self.assertEqual(len(sites),34)
        self.assertEqual(Counter(r["first_reason_or_role"] for r in sites)["candidate"],2)
        pairs = read("pairs")
        self.assertEqual(len(pairs),len({frozenset((r["station_a"],r["station_b"])) for r in pairs}))
        for row in read("counts"):
            if row["coast_km"]!="10":
                continue
            group = row["comparison"]
            chosen = [p for p in pairs if (row["radius_km"]=="200" or int(p["within_100km"]))
                      and group in ("all",("reference","mixed","both_new")[int(p["new_endpoints"])])]
            self.assertEqual(len(chosen),int(row["pairs"]))
            self.assertEqual(sum(int(p["usable_windows"]) for p in chosen),int(row["windows"]))
            self.assertEqual(sum(int(p["usable_windows"])>=12 for p in chosen),int(row["recurring"]))
