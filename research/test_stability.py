"""Offline tests for the retrospective replay and its private data boundary."""
import csv
from contextlib import redirect_stdout
from datetime import datetime, timedelta
import gzip
import io
import json
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import stability as st


class Stability(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.roster = root/"sites.csv"
        self.folder = root/"private"
        demo = dict(id="bc-a",name="A",state="BC",coast="Pacific",lat=29.1234,lon=-114.0123,
                    fee_status="free_reported",precision="site",kind="campground",review="check_local",
                    fee_detail="fee",access_notes="access",overnight_evidence="camp",source_date="demo",
                    region="demo",checked_on="2026-12-15",source_url="https://example.org",
                    check_url="",forecast_point="rounded")
        with self.roster.open("w",newline="") as handle:
            writer = csv.DictWriter(handle,fieldnames=demo)
            writer.writeheader()
            writer.writerows([demo,dict(demo,id="bc-b",review="hold"),
                              dict(demo,id="bc-c",forecast_point="")])
        self.camps,self.points,_ = st.freeze(self.folder,self.roster)
        self.clock = patch.object(st.collect,"now",return_value=datetime(2026,12,16))
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def receipt(self,cycle,points=None,delta=0,**edit):
        points = points or self.points
        raw = []
        times = [(cycle+timedelta(hours=i)).isoformat(timespec="minutes") for i in range(216)]
        for i,(lat,lon) in enumerate(points):
            raw.append(dict(latitude=points[0][0]+delta,longitude=lon,location_id=i,utc_offset_seconds=0,
                            hourly_units=dict(zip(st.collect.FIELDS,["km/h","°","km/h"])),
                            hourly=dict(time=times,wind_speed_10m=[10+i]*216,wind_direction_10m=[90]*216,
                                        wind_gusts_10m=[None]+[18]*215)))
        body = json.dumps(raw)
        r = dict(source=st.SOURCE,init=cycle.isoformat()+"Z",retrieved_utc="2026-12-15T00:00:00Z",
                 url=st.outlook.request_url(cycle,points),sha256=st.outlook.digest(body.encode()),body=body)
        r.update(edit)
        path = st.file_for(self.folder,cycle)
        path.write_bytes(gzip.compress(json.dumps(r).encode()))
        return path

    def test_schedule_panel_and_snapshot_lock(self):
        times = list(st.schedule())
        self.assertEqual(len(set(times)),64)
        self.assertEqual(times[0],datetime(2026,10,5))
        self.assertEqual(times[-1],datetime(2026,11,26,12))
        self.assertEqual([s["id"] for s in self.camps],["bc-a"])
        self.assertEqual(self.points,[(29.12,-114.01)])
        self.roster.write_bytes(self.roster.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError,"Roster changed"):
            st.freeze(self.folder,self.roster)
        (self.folder/"panel.csv").write_bytes(self.roster.read_bytes())
        with self.assertRaisesRegex(ValueError,"checksum"):
            st.prepare(self.folder)

    def test_receipts_reject_relabeling_corruption_and_false_clocks(self):
        for changes in [dict(init="wrong"),dict(url="wrong"),dict(body="{}"),dict(source="other"),
                        dict(retrieved_utc="2026-10-05T08:00:00Z"),dict(retrieved_utc="2027-01-01T00:00:00Z")]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                st.read(self.receipt(st.START,**changes),st.START,self.points)

    def test_same_grid_must_agree_and_not_drift(self):
        pair = self.points+[(29.13,-114.01)]
        with self.assertRaisesRegex(ValueError,"conflicting"):
            st.read(self.receipt(st.START,pair),st.START,pair)
        self.receipt(st.START)
        self.receipt(st.START+timedelta(hours=12),delta=.01)
        with self.assertRaisesRegex(ValueError,"assignment"):
            st.prepare(self.folder)

    def test_geometry_counts_unordered_pairs_before_filtering(self):
        a,b,c = [(29.,-114.),(29.02,-114.),(29.15,-114.)]
        panel = [dict(lat=y,lon=x) for y,x in (a,b,c)]
        result = st.geometry(panel,{a:a,b:a,c:c})
        self.assertEqual(result["within_10km"],dict(pairs=1,shared=1))
        self.assertEqual(result["within_20km"],dict(pairs=3,shared=1))
        self.assertEqual(result["median_km"],0)

    def test_missing_issue_omits_entire_week_and_preserves_real_receipt_times(self):
        for i,t in enumerate(list(st.schedule())[:16]):
            if i!=3:
                self.receipt(t)
        manifest,payload = st.prepare(self.folder)
        self.assertEqual(manifest["planned"],8)
        self.assertEqual(len(manifest["omitted_weeks"]),7)
        self.assertTrue(manifest["issues"][3]["missing"])
        self.assertEqual(len(payload["weeks"]),1)
        issue = payload["weeks"][0][0]
        self.assertEqual(issue["init"],"2026-10-12T00:00:00Z")
        self.assertNotIn("fetched",issue)
        self.assertEqual(manifest["issues"][8]["retrieved_utc"],"2026-12-15T00:00:00Z")

    def test_content_addressed_report_preserves_previous_run(self):
        path = st.save(self.folder,{"x":1})
        self.assertEqual(st.save(self.folder,{"x":1}),path)
        self.assertNotEqual(st.save(self.folder,{"x":2}),path)
        self.assertEqual(json.loads(path.read_bytes()),{"x":1})

    def test_resume_never_re_requests_accepted_receipts(self):
        self.roster.rename(self.roster.with_name("campsites.csv"))
        first = self.receipt(st.START)
        before = first.read_bytes()
        with patch.object(st.sites,"ROOT",self.roster.parent),patch.object(st,"sleep"), \
                patch.object(st.collect,"fetch",side_effect=TimeoutError) as fake, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(st.fetch(self.folder),1)
        self.assertEqual(fake.call_count,3)
        self.assertEqual(fake.call_args_list[0].args[0],st.outlook.request_url(
            st.START+timedelta(hours=12),self.points))
        self.assertEqual(first.read_bytes(),before)

    @unittest.skipUnless(which("node"),"Node is required for the private replay")
    def test_complete_offline_pipeline_uses_simulation_clock_and_exports_only_counts(self):
        with patch.object(st.collect,"fetch",side_effect=AssertionError("Network call")):
            for init in st.schedule():
                self.receipt(init)
            report = st.replay(self.folder)
        primary = report["series"][0]
        self.assertEqual(primary["summary"]["watch"],8)
        self.assertEqual(primary["summary"]["compared"],0)
        self.assertEqual(primary["summary"]["morning_reviews"],0)
        self.assertEqual(primary["rows"][0]["simulated"],"2026-10-05T10:00:00.000Z")
        self.assertEqual(report["manifest"]["issues"][0]["retrieved_utc"],"2026-12-15T00:00:00Z")
        table = list(csv.DictReader(io.StringIO(st.weekly_csv(report))))
        self.assertEqual(len(table),8)
        for row in table:
            self.assertEqual(row.pop("week_utc")[:4],"2026")
            self.assertTrue(all(v.isdigit() for v in row.values()))
        alerts = list(csv.DictReader(io.StringIO(st.alerts_csv(report))))
        self.assertEqual([r["schedule"] for r in alerts],["10h","8h","11h","morning"])
        for r in alerts:
            self.assertEqual((r["plans"],r["alerts"],r["min_lead_h"],r["max_lead_h"]),("8","0","",""))
        report["manifest"]["omitted_weeks"] = ["missing"]
        with self.assertRaisesRegex(ValueError,"all weeks"):
            st.alerts_csv(report)
        with self.assertRaisesRegex(ValueError,"all weeks"):
            st.weekly_csv(report)

    def test_follow_up_separates_overlapping_groups_and_elapsed_hours(self):
        def scenario(group,outcome):
            review = dict(firstHour="2026-11-03T13:00:00Z",simulated="2026-11-03T10:00:00Z",
                          localHour=5,index=2 if outcome=="last" else 1,followUp=outcome)
            return dict(init="week",cell=group,checks=[{},{}],review=review,
                        morning=dict(review=None,checks=[{}]))
        rows = [scenario("private",k) for k in ["repeated","repeated","partial","elapsed","last"]]
        rows.append(scenario("other","below_trigger"))
        report = dict(manifest={"omitted_weeks":[]},series=[
            dict(delay=n,rows=rows,weekly=dict.fromkeys(range(8))) for n in st.DELAYS])
        output = st.alerts_csv(report)
        self.assertNotIn("private",output)
        self.assertEqual(list(csv.reader(io.StringIO(output)))[1],
                         ["10h","6","6","2","3","3","6","2","1","1","1","1","2","1"])
        rows[0]["review"]["followUp"]="last"
        with self.assertRaisesRegex(ValueError,"follow-up"):
            st.alerts_csv(report)

    def test_shared_routes_and_persistent_warnings_count_once_per_unit(self):
        move = dict(kind="move",init="w",target="b",homeCell="x",cell="y",
                    first=dict(kind="stay",target="a",cell="x",top="b",newTop="a",topCell="y",
                               newTopCell="x",updatedHomeHours=10,originalMoveMisses=["hours"]),
                    review=dict(type="daytime",index=2),
                    checks=[dict(before=14,after=10,state="held")]+[dict(state="worse")]*6)
        report = st.summarize([move,dict(move,target="c")])
        self.assertEqual(report["reviews"],2)
        self.assertEqual(report["reviewed_cell_weeks"],1)
        self.assertEqual(report["moves_no_hour_gain_held"],2)
        self.assertEqual(report["no_gain_cell_pairs_by_week"],1)
        self.assertEqual(report["first_loss_four_held"],2)

    def test_wind_test_counts_overlap_and_separates_arrival_from_shortfall(self):
        weeks = list(st.schedule())[::st.ISSUES]
        weekly = {d.isoformat():dict(move=0,move_cell_pairs_by_week=0) for d in weeks}
        first = next(iter(weekly))
        weekly[first].update(move=3,move_cell_pairs_by_week=2)

        def move(a,b,misses):
            return dict(kind="move",init=first,first=dict(originalMoveMisses=misses),
                        windTest=dict(mph=2,calmer=dict(result=a),windier=dict(result=b)))

        rows = [move("hours","destination",["hours"]),move("conditional","passes",["general"]),
                move("passes","daytime",[]),dict(init=first,kind="stay")]
        report = dict(manifest=dict(omitted_weeks=[]),series=[dict(delay=10,weekly=weekly,rows=rows)])
        table = list(csv.reader(io.StringIO(st.wind_test_csv(report))))
        self.assertEqual(len(table),st.WEEKS+1)
        self.assertEqual(table[1],[first[:10],"3","2","1","2","1","2","1","2","1"])
        self.assertEqual(table[2][1:],["0"]*9)
        rows.pop(0)
        with self.assertRaisesRegex(ValueError,"Incomplete move roster"):
            st.wind_test_csv(report)
        report["manifest"]["omitted_weeks"].append(first)
        with self.assertRaisesRegex(ValueError,"all weeks"):
            st.wind_test_csv(report)

    def test_detours_export_includes_zero_weeks_and_never_identifies_a_route(self):
        weekly = {d.isoformat():dict(move=0,move_cell_pairs_by_week=0)
                  for d in list(st.schedule())[::st.ISSUES]}
        first = next(iter(weekly))
        weekly[first].update(move=3,move_cell_pairs_by_week=2)
        rows = [dict(kind="move",init=first,origin="private",
                     detours=dict(directCeiling=50,limit=km,short=flags))
                for km,flags in [(100,[False,True]),(99,[True,True]),(150,[False,False])]]
        report = dict(manifest=dict(omitted_weeks=[]),series=[dict(delay=10,weekly=weekly,rows=rows)])
        csv_text = st.detour_csv(report)
        self.assertNotIn("private",csv_text)
        data = list(csv.reader(io.StringIO(csv_text)))
        self.assertEqual(len(data),st.WEEKS+1)
        self.assertEqual(data[1],[first[:10],"3","2","1","2"])
        self.assertEqual(data[-1][1:],["0"]*4)
        rows[0]["detours"]["short"][0] = True
        with self.assertRaisesRegex(ValueError,"cutoff"):
            st.detour_csv(report)
        report["manifest"]["omitted_weeks"].append(first)
        with self.assertRaisesRegex(ValueError,"all weeks"):
            st.detour_csv(report)

    def test_revised_catalog_requires_original_sites_and_unmoved_pins(self):
        raw = self.roster.read_text()
        self.assertEqual(st.reviewed_panel(self.camps,self.roster),self.camps)
        for old,new in [("bc-a","bc-z"),("29.1234","29.1235"),("rounded","")]:
            self.roster.write_text(raw.replace(old,new))
            with self.assertRaisesRegex(ValueError,"Missing original"):
                st.reviewed_panel(self.camps,self.roster)

    @unittest.skipUnless(which("node"),"Node is required for the private replay")
    def test_catalog_counts_excluded_origins_separately_and_keeps_frozen_panel(self):
        for init in st.schedule():
            self.receipt(init)
        self.roster.write_text(self.roster.read_text().replace("check_local","hold"))
        report = st.replay(self.folder,self.roster)
        self.assertNotEqual(report["manifest"]["panel_sha256"],report["manifest"]["reviewed_sha256"])
        rows = list(csv.DictReader(io.StringIO(st.catalog_csv(report))))
        self.assertEqual(len(rows),8)
        for row in rows:
            row.pop("week_utc")
            self.assertEqual({k for k,v in row.items() if int(v)},{"origins","excluded_origins","access_reviews"})
        self.assertEqual(st.prepare(self.folder)[1]["sites"],self.camps)
        report["manifest"]["omitted_weeks"].append("missing")
        with self.assertRaisesRegex(ValueError,"all weeks"):
            st.catalog_csv(report)
