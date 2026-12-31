"""Offline calendar, capture and scoring tests. All records are temporary."""
from contextlib import redirect_stdout
import csv
from datetime import datetime,timedelta
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import outlook
import sites
import weekly as w
import weekly_review as study
from weekly import HOUR,DATES,encode,digest,stamp,rules


class Calendar(unittest.TestCase):
    def test_separate_weeks_and_strict_deadlines(self):
        visited = set()
        self.assertEqual(len(DATES),8)
        for t in DATES:
            self.assertEqual(t.weekday(),0)
            dates = {t.date()+timedelta(days=i) for i in range(1,7)}
            self.assertFalse(visited & dates)
            visited.update(dates)
            for name in w.SLOTS:
                base = w.init_for(t,name)
                self.assertIsNone(w.slot(base+6*HOUR-timedelta(seconds=1)))
                for lead in (6,15.5):
                    self.assertEqual(w.slot(base+lead*HOUR),(t,name))
                self.assertIsNone(w.slot(base+16*HOUR))
            for offset in (7,8):
                self.assertLess(t+28*HOUR,t+(24+offset)*HOUR)
        self.assertEqual(w.LOCK,datetime(2027,3,2,4))

    def test_lock_before_reading_private_files_or_future_clocks(self):
        with patch.object(w,"profile",side_effect=AssertionError("Too early")):
            with self.assertRaises(ValueError):
                study.enrolled(None,w.LOCK-timedelta(microseconds=1),True)
            with patch.object(study,"clock",return_value=DATES[1]),self.assertRaises(ValueError):
                study.enrolled(None,w.LOCK,True)

    def test_weight_weeks_equally_and_leave_empty_weeks_empty(self):
        def item(loss):
            return dict(pair="a|b",lost=loss,persist=False,split=True,previous_direct=True,previous_road=True)
        result = study.aggregate([[],[item(True)],[item(False)]*9])
        self.assertEqual((result["weeks"],result["contributing"],result["contrast"]),(3,2,0))
        self.assertEqual(result["pooled"]["previous_road"]["errors"],9)
        self.assertEqual(result["pooled"]["persist"]["errors"],1)
        self.assertEqual(study.aggregate([[],[item(True)]])["evidence"],"insufficient")
        self.assertIsNone(study.aggregate([[]])["contrast"])

    def test_exclusions_are_not_predictions(self):
        base = dict(kind="move",origin="a",wait=False,opening="within",previous="over",example="direct")
        rows = [dict(base,target=str(i)) for i in range(6)]
        rows[1]["previous"] = None
        rows[2]["opening"] = "missing"
        rows[3]["opening"] = "no_entry"
        items = [None,"within",None,None,"warning","over"]
        counts,cases = study.classify(rows,items)
        for field in ("no_update","no_prior","missing","no_entry","reviews","matched"):
            self.assertEqual(counts[field],1)
        self.assertEqual(len(cases),1)
        self.assertTrue(cases[0]["lost"] and cases[0]["previous_road"] and not cases[0]["previous_direct"])
        with self.assertRaises(ValueError):
            study.classify(rows+[rows[-1]],items+["mixed"])

    def test_exact_limits_and_missing_roads(self):
        layer = dict(roadGaps={"a":[[10000,12000]]*4})
        self.assertEqual(rules.roads(layer,"a",12),"within")
        layer["roadGaps"]["a"][0] = [10000,12001]
        self.assertEqual(rules.roads(layer,"a",12),"mixed")
        self.assertEqual(rules.roads(layer,"a",11),"over")
        self.assertEqual(rules.roads(layer,"a",0),"no_entry")
        self.assertEqual(rules.roads(layer,"a",None),"direct")
        self.assertEqual(rules.roads(layer,"b",12),"missing")
        layer["roadGaps"]["a"][1] = None
        self.assertEqual(rules.roads(layer,"a",12),"missing")

    def test_public_rehearsal_conserves_all_searches_and_missing_scores(self):
        with study.OUTPUT.open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),13)
        self.assertEqual(sum(int(r["searches"]) for r in rows),896)
        for row in rows:
            def count(*names):
                return sum(int(row[n]) for n in names)
            self.assertEqual(count("searches"),count("move","stay","watch"))
            self.assertEqual(count("move"),count("fits","missing","no_entry","over"))
            self.assertEqual(count("fits"),count("matched","no_update","no_prior","duplicates","reviews"))
            for method in rules.METHODS:
                self.assertEqual(row[method+"_errors"]=="",count("matched")==0)


class Capture(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = folder = Path(temp.name)/"sites"
        folder.mkdir()
        (folder/"base.json").write_text('{"shapes":{}}')
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.at = DATES[0]-5*HOUR
        for key in ("sites.now","outlook.now","atlas_history.clock","weekly.clock","weekly_review.clock"):
            self.enterContext(patch(key,side_effect=lambda:self.at))
        self.enterContext(patch("sites.overlay",return_value=(None,{})))
        self.fetch = self.enterContext(patch("outlook.fetch",side_effect=self.fake_response))
        self.sites = [dict(id=f"bc-demo{i}",name=f"Pin {i}",state="BC",lat=round(26+.01*i,2),lon=-115.0,
                      coast="Pacific",kind="dispersed",review="check_local",fee_status="free_reported",
                      fee_detail="test",precision="site",access_notes="test",source_date="test",shore="beach",
                      checked_on="2026-12-01",region="test",source_url="https://example.org/site",
                      overnight_evidence="test",check_url="",forecast_point="rounded") for i in range(32)]
        self.write_rows()
        links = {a["id"]+"|"+b["id"]:[45]*4 for a in self.sites for b in self.sites if a!=b}
        self.layers = dict(otherRoads=links,crossings={},roadGaps={k:[[45000,45000]]*4 for k in links})
        self.enterContext(patch("sites.read_layers",side_effect=lambda path:dict(self.layers)))
        self.points = {s["id"]:[s["lat"],s["lon"]] for s in self.sites}
        frozen = encode(dict(sites=w.roster(self.sites),cells=self.points,layers=self.layers))
        self.enterContext(patch("weekly.PROFILE",digest(frozen)))
        self.root = w.root(folder)
        w.once(self.root/"profile.json",frozen)
        for name in w.SOURCES:
            w.once(self.root/name,w.source(name))
        w.once(self.root/"ready.json",encode(dict(prepared=stamp(DATES[0]-48*HOUR),
                                                 profile=w.PROFILE,sources=w.SOURCES)))
        self.shift = 0
        self.breeze = 7

    def write_rows(self):
        with (self.folder/"campsites.csv").open("w",newline="",encoding="utf8") as f:
            writer = csv.DictWriter(f,fieldnames=list(self.sites[0]))
            writer.writeheader()
            writer.writerows(self.sites)

    def fake_response(self,url):
        init = outlook.eligible_run(self.at)
        self.assertIn(init.strftime("%Y-%m-%d"),url)
        times = [(init+i*HOUR).isoformat(timespec="minutes") for i in range(216)]
        cells = []
        for i,s in enumerate(self.sites):
            wind = (self.breeze if i==0 else 14)*1.609344
            series = {k:[v]*216 for k,v in zip(outlook.FIELDS,(wind,80,max(wind,17)))}
            cells.append(dict(latitude=s["lat"]+self.shift,longitude=s["lon"],location_id=i,
                utc_offset_seconds=0,hourly=dict(series,time=times),
                hourly_units=dict(zip(outlook.FIELDS,("km/h","°","km/h")))))
        return json.dumps(cells).encode()

    def build(self,hour,week=0):
        self.at = DATES[week]+hour*HOUR
        self.assertEqual(sites.build(self.folder,True),0)
        return w.receipt(self.folder,DATES[week],"opening" if hour<18 else "update",self.at)

    def test_predictions_are_frozen_before_update_and_scored_only_at_close(self):
        self.build(-5)
        state,r = self.build(7)
        self.assertEqual(state,"ready",self.output.getvalue())
        self.assertIsNotNone(r["prior"])
        self.assertEqual(len(r["predictions"]),128)
        self.assertTrue(r["map_matches"])
        self.assertEqual(self.build(14)[1],r)
        self.breeze = 20
        state,later = self.build(19)
        self.assertEqual(state,"ready")
        self.assertNotIn("predictions",later)
        self.assertEqual(self.fetch.call_count,3)
        with patch.object(rules,"outcomes",side_effect=AssertionError("Review locked")):
            self.assertEqual(study.enrolled(self.folder,self.at)[0]["opening"],"ready")
        self.at = w.LOCK
        if shutil.which("node"):
            report = study.enrolled(self.folder,self.at,True)
            self.assertEqual(report["weeks"][0]["reviews"],62)
            self.assertEqual(report["summary"]["matched"],0)
        self.assertEqual(w.receipt(self.folder,DATES[0],"opening",self.at)[1],r)

    def test_several_weeks_can_contribute_and_missing_prior_is_separate(self):
        for week in (0,2,3):
            if week:
                self.build(-5,week)
            state,first = self.build(7,week)
            self.assertEqual(state,"ready")
            self.assertEqual(first["prior"] is None,week==0)
            if week==2:
                self.breeze = 10
            self.build(19,week)
            self.breeze = 7
        self.at = w.LOCK
        if not shutil.which("node"):
            self.skipTest("JavaScript cross-check needs Node")
        r = study.enrolled(self.folder,self.at,True)
        self.assertEqual(r["weeks"][0]["no_prior"],62)
        self.assertEqual(r["summary"]["contributing"],2)
        self.assertEqual(r["summary"]["matched"],124)
        self.assertEqual(r["weeks"][2]["losses"],62)
        self.assertEqual(r["weeks"][3]["losses"],0)
        self.assertEqual(r["weeks"][1]["opening"],"missing")

    def test_drift_and_unmeasured_inputs(self):
        self.shift = .001
        self.assertEqual(self.build(7)[0],"grid")
        self.shift = 0
        self.sites[1]["fee_status"] = "paid"
        self.write_rows()
        self.assertEqual(self.build(19)[0],"roster")
        self.sites[1]["fee_status"] = "free_reported"
        self.write_rows()
        self.layers = {}
        self.assertFalse(self.build(7,1)[1]["map_matches"])

    def test_failed_research_write_leaves_page_available_and_can_retry_in_time(self):
        real = w.publish
        def fail(path,data):
            if path.name=="20270111-opening.json":
                raise PermissionError("Synthetic interruption")
            real(path,data)
        with patch.object(w,"publish",side_effect=fail):
            self.assertEqual(self.build(7)[0],"unsealed")
        self.assertIn("unavailable",self.output.getvalue())
        before = (self.folder/"index.html").read_bytes()
        self.assertEqual(self.build(8)[0],"ready")
        self.assertEqual((self.folder/"index.html").read_bytes(),before)
        self.assertEqual(self.fetch.call_count,1)

    def test_no_capture_at_or_after_the_deadline(self):
        self.assertEqual(self.build(16)[0],"missing")
        self.assertEqual(self.build(28)[0],"missing")
        self.assertFalse(list(self.root.glob("20270111*")))
        row = study.enrolled(self.folder,self.at)[0]
        self.assertEqual(row["opening_evidence"],"late_receipt")
        self.assertEqual(row["update_evidence"],"late_receipt")

    def test_unsealed_build_and_late_build_remain_excluded(self):
        with patch.object(w,"capture"):
            self.build(7)
            self.at = DATES[0]+19*HOUR
            outlook.outlook(self.folder,sites.read_sites(self.folder/"campsites.csv"),True)
            self.build(28)
        row = study.enrolled(self.folder,self.at)[0]
        self.assertEqual(row["opening_evidence"],"timely_build_without_seal")
        self.assertEqual(row["update_evidence"],"late_build")
        self.assertEqual((row["opening"],row["update"]),("missing","missing"))

    def test_new_site_cannot_enter_the_frozen_candidate_set(self):
        self.sites.append(dict(self.sites[-1],id="bc-extra",lat=26.5))
        self.write_rows()
        state,record = self.build(7)
        self.assertEqual(state,"ready")
        self.assertEqual(len(record["predictions"]),128)
        self.assertNotIn("bc-extra",str(record["predictions"]))

    def test_an_altered_archive_cannot_replace_an_earlier_capture(self):
        self.build(7)
        path, = (self.folder/"forecasts").glob("*.json.gz")
        path.write_bytes(path.read_bytes()+b"\0")
        with self.assertRaisesRegex(ValueError,"Invalid or late build"):
            study.enrolled(self.folder,self.at)

    def test_late_seal_and_changed_payload_stop_the_audit(self):
        self.build(7)
        path = self.root/"20270111-opening.json"
        seal = json.loads(path.read_bytes())
        path.write_bytes(encode(dict(seal,recorded=stamp(DATES[0]+16*HOUR))))
        with self.assertRaises(ValueError):
            w.receipt(self.folder,DATES[0],"opening",w.LOCK)
        path.write_bytes(encode(seal))
        body = self.root/("20270111-opening-"+seal["sha256"]+".json")
        body.write_bytes(body.read_bytes()+b" ")
        with self.assertRaises(ValueError):
            study.enrolled(self.folder,self.at)
