"""Offline checks for station metadata, grid placement and the atlas reference layer."""
import csv
import hashlib
from unittest import TestCase

import rosalia as study
import sites


class Rosalia(TestCase):
    def test_dms_variants_and_limits(self):
        self.assertAlmostEqual(study.degrees(1,30,36),1.51)
        for bad in ((180,0,0),(1,60,0),(1,2,60),(1,-1,6)):
            with self.assertRaises(ValueError):
                study.degrees(*bad)
        sources = study.listings()
        a,b = (sources[k][0] for k in ("verde_page","verde_no_seconds"))
        self.assertEqual(a[1],b[1])
        self.assertAlmostEqual((a[0]-b[0])*3600,8.442)
        self.assertTrue(31<study.distance(sources["rosalia_page"][0],a)<32)

    def test_interpolation_handles_west_longitude_seams_and_slopes(self):
        point = (28.375,-111.25)
        def height(p):
            y,x = p
            return 7*y+4*x
        self.assertAlmostEqual(study.interpolate(point,height,n=1),height(point))
        self.assertEqual(study.interpolate((28,-111),height,n=4),height((28,-111)))
        self.assertTrue(study.within(28,3))
        self.assertFalse(study.within(28.001,3))
        with self.assertRaises(ValueError):
            study.within(float("nan"),3)

    def test_disk_counts_unique_postings_across_tiles(self):
        center = (28,-111)
        points = list(study.disk(center,90))
        self.assertEqual(len(points),3)
        self.assertEqual(sum(d==0 for d,_ in points),1)
        self.assertEqual(len({p for _,p in points}),3)
        self.assertEqual(len(list(study.disk(center,100))),5)
        with self.assertRaises(ValueError):
            list(study.disk(center,1001))

    def test_open_water_and_cutoff(self):
        rows = study.summarize("sample",3,[(89,0,False),(250,28,True),(251,40,True)])
        self.assertEqual([r["total"] for r in rows],[1,2,3,3])
        self.assertEqual([r["within_25m"] for r in rows],[0,1,1,1])
        self.assertEqual(rows[0]["low_m"],"")
        self.assertEqual(rows[2]["median_m"],"34.00")

    def test_public_result_tables(self):
        def read(name):
            path = study.HERE/"summary"/("rosalia_"+name+".csv")
            return list(csv.DictReader(path.read_text(encoding="utf8").splitlines()))
        locations = {r["location"]:r for r in read("locations")}
        self.assertEqual(set(locations),{study.MARINE,study.SMN,*study.listings()})
        self.assertEqual(locations["kay_2022"]["listed_m"],"")
        for key in (study.MARINE,"rosalia_page"):
            row = locations[key]
            self.assertEqual((row["near_smn"],row["nearest_within"],row["bilinear_within"]),("0","0","0"))
        for key in ("verde_page","verde_no_seconds"):
            self.assertEqual(locations[key]["near_smn"],"1")
        disks = read("terrain")
        self.assertEqual(len(disks),20)
        for key in set(locations)-{"kay_2022"}:
            rows = [r for r in disks if r["location"]==key]
            self.assertEqual([int(r["radius_m"]) for r in rows],list(study.RADII))
            for field in ("total","peninsula","within_25m"):
                values = [int(r[field]) for r in rows]
                self.assertEqual(values,sorted(values))
            for r in rows:
                self.assertTrue(0<=int(r["within_25m"])<=int(r["peninsula"])<=int(r["total"]))
        self.assertEqual(hashlib.sha256((study.HERE/"rosalia_design.md").read_text(encoding="utf8").encode())
                         .hexdigest(),study.DESIGN)

    def test_disputed_station_is_kept_out_of_all_map_references(self):
        camp = dict(id="camp",lat=28,lon=-111)
        other = dict(id="other",lat=28,lon=-112)
        record = dict(lat=28,lon=-111,report_utc="earlier",receipt_utc="later",init="issue",point=[1,2])
        reports = {study.MARINE:record,study.SMN:dict(record,lon=-112,point=[2,3])}
        issue = dict(init="issue",data={"camp":dict(lat=1,lon=2),"other":dict(lat=2,lon=3)})
        kept = sites.map_stations([camp,other],reports,"check",issue)
        self.assertEqual(set(kept),{study.SMN})
        self.assertEqual(set(reports),{study.MARINE,study.SMN})
        self.assertEqual(camp["nearest_recent"],study.SMN)
        self.assertEqual(camp["station_review"],"rosalia")
        self.assertGreater(camp["station_km"],90)
        self.assertFalse(camp["station_same_point"])
        self.assertTrue(other["station_same_point"])
        self.assertNotIn("station_review",other)
        sites.map_stations([camp],kept,"check",dict(issue,init="changed"))
        self.assertNotIn("station_review",camp)
        self.assertNotIn("station_same_point",camp)
        self.assertFalse(sites.map_stations([camp],{study.MARINE:record},"check",None))
        self.assertNotIn("nearest_recent",camp)
        self.assertEqual(camp["station_review"],"rosalia")
        sites.map_stations([camp],{},"check",None)
        self.assertEqual(camp,dict(id="camp",lat=28,lon=-111))
