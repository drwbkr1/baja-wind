"""Isolated, offline atlas publications. Never write to the live cache."""
from contextlib import redirect_stdout, redirect_stderr
import csv
from datetime import datetime, timedelta
import io
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import atlas_history as history
import atlas_output
from build_bounds import bounds, openings
import outlook
import sites

HOUR = timedelta(hours=1)
INIT = datetime(2026,12,22)
FETCH = INIT + 7*HOUR


class BuildHistory(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)/"sites"
        self.folder.mkdir()
        self.html = self.folder/"index.html"
        self.logs = self.folder/"builds"
        (self.folder/"base.json").write_text('{"shapes":{}}')
        self.site = dict(id="bc-synthetic", name="Example private pin", state="BC", lat=27, lon=-115,
                         coast="Pacific", kind="dispersed", review="check_local", fee_status="free_reported",
                         fee_detail="test", precision="site", access_notes="private note", source_date="test",
                         checked_on="2026-12-01", region="test", source_url="https://example.org/site",
                         overnight_evidence="test", check_url="", forecast_point="rounded")
        self.roster()
        self.now = FETCH
        for key in ("outlook.now","sites.now","atlas_history.clock"):
            p = patch(key,side_effect=lambda:self.now)
            p.start()
            self.addCleanup(p.stop)
        request = patch("outlook.fetch",return_value=self.sample())
        self.fetch = request.start()
        self.addCleanup(request.stop)
        self.output = io.StringIO()
        for cm in (redirect_stdout(self.output), redirect_stderr(self.output)):
            cm.__enter__()
            self.addCleanup(cm.__exit__,None,None,None)

    def sample(self):
        names = outlook.FIELDS
        series = {k:[v]*216 for k,v in zip(names,(10,180,16))}
        series["time"] = [(INIT+i*HOUR).isoformat(timespec="minutes") for i in range(216)]
        return json.dumps(dict(latitude=27,longitude=-115,utc_offset_seconds=0,
                               hourly_units=dict(zip(names,("km/h","°","km/h"))),hourly=series)).encode()

    def roster(self):
        with (self.folder/"campsites.csv").open("w",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=list(self.site))
            writer.writeheader()
            writer.writerow(self.site)
        self.rows = sites.read_sites(self.folder/"campsites.csv")

    def build(self,refresh=True):
        return sites.build(self.folder,refresh)

    @unittest.skipUnless(shutil.which("node"),"Node required for syntax check")
    def test_script_conflict_keeps_both_artifacts_and_records_a_failed_render(self):
        self.build()
        original = {f:f.read_bytes() for f in (self.html,self.folder/"campsites.geojson")}
        self.site["name"] = "Edited example"
        self.roster()
        read = Path.read_text
        def broken(path,*args,**kwargs):
            text = read(path,*args,**kwargs)
            # Both fragments parse separately but conflict when assembled.
            if path.name in ("planner-ui.js","pick_fit.js"):
                text += "\nconst duplicateDeclaration=1;\n"
            return text
        with patch.object(Path,"read_text",broken),self.assertRaisesRegex(sites.ScriptError,"script line"):
            self.build(False)
        for path,data in original.items():
            self.assertEqual(path.read_bytes(),data)
        events = [json.loads(path.read_bytes())["body"] for path in self.logs.glob("*.json")]
        failure, = [e for e in events if e.get("error")]
        self.assertEqual(failure["phase"],"render")
        self.assertIsNone(failure["page"])
        self.assertTrue(all(v["mode"]=="pending" for v in failure["outputs"].values()))
        self.assertEqual(self.build(False),0)
        self.assertIn(b"Edited example",self.html.read_bytes())

    def test_syntax_check_gets_public_template_only_and_handles_missing_runtime(self):
        with patch("sites.shutil.which",return_value="node"),patch("sites.subprocess.run") as run:
            run.return_value.returncode = 0
            self.build()
            script = run.call_args.kwargs["input"]
            self.assertIn(b"__LAYERS__",script)
            self.assertIn(b"__CATALOG__",script)
            self.assertNotIn(self.site["name"].encode(),script)
            run.side_effect = subprocess.TimeoutExpired("node",15)
            with self.assertRaises(sites.ScriptError):
                self.build(False)
        with patch("sites.shutil.which",return_value=None):
            self.assertEqual(self.build(False),0)
            self.assertIn("Skipped atlas JavaScript syntax check",self.output.getvalue())
        with self.assertRaises(sites.ScriptError):
            sites.check_script("<script>__LAYERS__</script>")

    def audit(self,by=None):
        self.output.seek(0)
        self.output.truncate()
        return history.audit(self.folder,self.rows,by or self.now,by is not None)

    def test_verified_install_and_rebuild_never_retime_first_confirmation(self):
        self.assertFalse(self.audit())
        began, done = FETCH-timedelta(seconds=3), FETCH+timedelta(seconds=1)
        with patch("atlas_history.clock",side_effect=[began,done,done]):
            self.assertEqual(self.build(),0)
        self.now = done+HOUR
        page = self.html.read_bytes()
        first = {p:p.read_bytes() for p in self.logs.glob("*.json")}
        self.assertEqual(len(first),2)
        self.assertFalse(self.audit(FETCH))
        self.assertIn("Unfinished 1",self.output.getvalue())
        self.assertTrue(self.audit(done))
        self.assertEqual(self.build(False),0)
        self.assertEqual(self.html.read_bytes(),page)
        self.assertEqual(self.fetch.call_count,1)
        self.assertTrue(self.audit())
        self.assertIn("first confirmed "+history.stamp(done),self.output.getvalue())
        self.assertIn("received during build",self.output.getvalue())
        self.assertEqual(len(list(self.logs.glob("*.json"))),4)
        for p,data in first.items():
            self.assertEqual(p.read_bytes(),data)
        for p in self.logs.glob("*.json"):
            for private in ("example.org","private note","bc-synthetic","Example private pin","-115"):
                self.assertNotIn(private,p.read_text())
        self.html.write_bytes(b"damaged")
        self.assertFalse(self.audit())
        self.assertIn("differs from last",self.output.getvalue())
        self.assertTrue(self.audit(done))

    def test_download_failure_with_and_without_fallback(self):
        self.fetch.side_effect = TimeoutError("https://example.org/site")
        with self.assertRaises(RuntimeError):
            self.build()
        self.assertFalse(self.html.exists())
        self.assertFalse(self.audit())
        self.assertIn("failed before replacement 1",self.output.getvalue())
        self.now += HOUR
        self.fetch.side_effect = None
        self.assertEqual(self.build(),0)
        self.assertTrue(self.audit())
        self.now += 12*HOUR
        self.fetch.side_effect = TimeoutError("https://example.org/site")
        self.assertEqual(self.build(),1)
        self.assertFalse(self.audit())
        self.assertIn("fallback=1",self.output.getvalue())
        self.assertIn("Last confirmed file "+history.stamp(self.now)+" fallback",self.output.getvalue())
        self.assertEqual(self.build(False),1)
        self.assertFalse(self.audit())
        self.assertIn("fallback=2",self.output.getvalue())

    def test_failed_replacement_preserves_old_page_and_recovery(self):
        self.build()
        original = self.html.read_bytes()
        self.now += HOUR
        with patch("sites.background",return_value={"new":[]}), patch("outlook.atomic_write",side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.build(False)
        self.assertEqual(self.html.read_bytes(),original)
        self.assertFalse(self.audit())
        self.assertIn("later attempt",self.output.getvalue())
        self.now += HOUR
        self.build(False)
        self.assertTrue(self.audit())
        self.assertIn("failed before replacement 1",self.output.getvalue())

    def test_different_forecast_never_replaces_page(self):
        self.build()
        original = self.html.read_bytes()
        self.now += HOUR
        with self.assertRaises(ValueError):
            with history.Build(self.folder,False) as run:
                run.phase = "render"
                run.install(b'forecast:fileForecast}={"forecast": 3}')
        self.assertEqual(original,self.html.read_bytes())
        self.assertFalse(self.audit())

    def test_skip_both_files_and_keep_legacy_receipts(self):
        self.build()
        log = next(self.logs.glob("*.finish.json"))
        legacy = json.loads(log.read_bytes())["body"]
        self.assertEqual(legacy.pop("outputs")["html"],dict(mode="replaced",waits=0))
        log.write_bytes(history.encode(dict(body=legacy,sha256=outlook.digest(history.encode(legacy)))))
        self.now += HOUR
        with patch("outlook.atomic_write") as write:
            self.assertEqual(self.build(),0)
            write.assert_not_called()
        self.assertEqual(self.fetch.call_count,1)
        self.assertTrue(self.audit())
        self.assertIn("Unchanged 1 replaced 0",self.output.getvalue())
        self.assertIn("first confirmed "+history.stamp(FETCH),self.output.getvalue())
        last = next(p for p in self.logs.glob("*.finish.json") if p!=log)
        body = json.loads(last.read_bytes())["body"]
        outputs = body["outputs"]
        self.assertEqual(outputs["geojson"],dict(mode="unchanged",waits=0))
        for invalid in [dict(mode="pending",waits=0),dict(mode="unchanged",waits=True),
                        dict(mode="replaced",waits=6),dict(mode="other",waits=0)]:
            outputs["html"] = invalid
            last.write_bytes(history.encode(dict(body=body,sha256=outlook.digest(history.encode(body)))))
            with self.assertRaises(ValueError):
                self.audit()
        self.assertTrue(self.audit(FETCH))

    def test_retries_have_one_receipt_and_no_early_confirmation(self):
        self.build()
        original = self.html.read_bytes()
        self.now += HOUR
        start = self.now
        real = atlas_output.os.replace
        attempts = []
        def busy(source,target):
            attempts.append(target.name)
            if attempts.count(target.name)==1:
                error = PermissionError("temporary")
                error.winerror = 5
                raise error
            real(source,target)
        def wait(delay):
            self.assertEqual(self.html.read_bytes(),original)
            self.now += timedelta(seconds=delay)
        self.site["name"] = "Edited example"
        self.roster()
        with patch("atlas_output.os.replace",side_effect=busy), patch("atlas_output.sleep",side_effect=wait):
            self.assertEqual(self.build(),0)
        self.assertEqual(self.fetch.call_count,1)
        self.assertEqual(attempts,["campsites.geojson"]*2+["index.html"]*2)
        self.assertEqual(len(list(self.logs.glob("*.json"))),4)
        self.assertIn(b"Edited example",self.html.read_bytes())
        self.assertFalse(self.audit(start))
        self.assertIn("Unfinished 1",self.output.getvalue())
        self.assertTrue(self.audit())
        self.assertIn("builds with file retries 1 confirmed after retry 1",self.output.getvalue())
        self.assertIn("Last confirmed file "+history.stamp(self.now),self.output.getvalue())

    def test_retry_readback_without_a_second_replace(self):
        read = Path.read_bytes
        times = []
        def readback(path):
            if path==self.html:
                times.append(path)
                if len(times)==1:
                    error = PermissionError()
                    error.winerror = 32
                    raise error
            return read(path)
        with patch.object(Path,"read_bytes",readback), patch("atlas_output.sleep") as delay, \
             patch("outlook.atomic_write",wraps=outlook.atomic_write) as write:
            self.assertEqual(self.build(),0)
        delay.assert_called_once()
        self.assertEqual([c.args[0] for c in write.call_args_list].count(self.html),1)
        self.assertEqual(len(times),2)
        self.assertTrue(self.audit())
        self.assertIn("confirmed after retry 1",self.output.getvalue())

    def test_recheck_damage_remains_unconfirmed(self):
        self.build()
        self.now += HOUR
        read = Path.read_bytes
        times = []
        def damaged(path):
            if path==self.html:
                times.append(path)
                if len(times)>1:
                    return b"damaged"
            return read(path)
        with patch.object(Path,"read_bytes",damaged), self.assertRaisesRegex(ValueError,"changed during publication"):
            self.build(False)
        self.assertFalse(self.audit())
        self.assertIn("failed rechecks 1",self.output.getvalue())
        self.assertIn("later attempt",self.output.getvalue())

    def test_busy_before_weather_requests_and_logging(self):
        with atlas_output.writer(self.folder),self.assertRaises(atlas_output.BuildBusy):
            self.build()
        self.fetch.assert_not_called()
        self.assertFalse(self.logs.exists())
        self.assertEqual(self.build(),0)
        self.assertTrue(self.audit())

    def test_damaged_replacement_or_concurrent_writer(self):
        self.build()
        self.now += HOUR
        with patch("sites.background",return_value={"new":[]}), patch(
                "outlook.atomic_write",side_effect=lambda path,content,**kw:path.write_bytes(b"other")):
            with self.assertRaisesRegex(ValueError,"changed during publication"):
                self.build(False)
        self.assertFalse(self.audit())
        self.assertIn("unconfirmed after replacement 1",self.output.getvalue())

    def test_missing_finish_is_inconclusive_even_with_an_older_valid_page(self):
        self.build()
        self.now += HOUR
        history.Build(self.folder,False).__enter__()
        self.assertFalse(self.audit())
        self.assertIn("Unfinished 1",self.output.getvalue())
        self.now += HOUR
        self.build(False)
        self.assertTrue(self.audit())
        self.assertIn("Unfinished 1",self.output.getvalue())

    def test_receipt_storage_failure_never_blocks_atlas(self):
        with patch("atlas_history.record",side_effect=PermissionError):
            self.assertEqual(self.build(),0)
        self.assertTrue(self.html.is_file())
        self.assertIn("history unavailable",self.output.getvalue())
        self.assertFalse(self.audit())
        publish = history.record
        def fail_finish(folder,key,event,data):
            if event == "finish":
                raise OSError
            publish(folder,key,event,data)
        with patch("atlas_history.record",side_effect=fail_finish):
            self.assertEqual(self.build(False),0)
        self.assertFalse(self.audit())
        self.assertIn("Unfinished 1",self.output.getvalue())

    def test_duplicate_name_never_replaces_an_existing_receipt(self):
        self.build()
        path = next(self.logs.glob("*.start.json"))
        original = path.read_bytes()
        with self.assertRaises(FileExistsError):
            history.record(self.folder,path.name.split(".")[0],"start",dict(started="changed"))
        self.assertEqual(path.read_bytes(),original)

    def test_error_after_verified_replacement_is_distinct_from_failed_install(self):
        with patch("sites.refresh_notice",side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.build()
        self.assertFalse(self.audit())
        self.assertIn("errors after confirmation 1",self.output.getvalue())
        self.assertIn("Current file matches",self.output.getvalue())

    def test_reject_damaged_history_and_cache(self):
        self.build()
        log = next(self.logs.glob("*.finish.json"))
        original = log.read_bytes()
        record = json.loads(original)
        record["body"]["weather"]["failed"] = True
        log.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError,"Damaged"):
            self.audit()
        log.write_bytes(original)
        cache = next((self.folder/"forecasts").glob("*.json.gz"))
        cache.write_bytes(b"truncated")
        with self.assertRaises(OSError):
            self.audit()

    def test_no_research_copy_substitution_or_other_roster(self):
        self.build()
        self.site["lat"] = 28
        self.roster()
        self.assertFalse(self.audit())
        self.assertIn("other_roster=1",self.output.getvalue())
        self.site["lat"] = 27
        self.roster()
        path = next((self.folder/"forecasts").glob("*.json.gz"))
        late = self.folder/"history"
        late.mkdir()
        path.rename(late/path.name)
        self.assertFalse(self.audit())
        self.assertIn("unmatched=1",self.output.getvalue())

    def test_expiration_and_no_forecast(self):
        self.build()
        self.now = INIT+24*HOUR
        self.assertFalse(self.audit())
        self.assertEqual(self.build(False),0)
        self.assertFalse(self.audit())
        self.assertIn("expired=1",self.output.getvalue())
        self.site["forecast_point"] = ""
        self.roster()
        self.assertEqual(self.build(False),0)
        self.assertFalse(self.audit())
        self.assertIn("map_only=1",self.output.getvalue())

    def test_invalid_or_future_clock(self):
        for stamp in ["2026-12-21","2026-12-21T00:00:00","2026-12-21T00:00:00+01:00Z"]:
            with self.assertRaises(ValueError):
                history.read_time(stamp)
        self.build()
        self.now -= HOUR
        with self.assertRaises(ValueError):
            self.audit()


class HistoricalBounds(unittest.TestCase):
    def test_result_after_cutoff_cannot_prove_availability_by_receipt_time(self):
        old = dict(init="2026-12-21T12:00:00Z",fetched="2026-12-21T20:00:00Z")
        new = dict(init="2026-12-22T00:00:00Z",fetched="2026-12-22T17:29:30Z")
        runs = [dict(**row,data=dict.fromkeys(range(62)),hours=216) for row in (old,new)]
        reports = [dict(**row,sites=62,hours=216,exit_code=0,reported=done) for row,done in
                   zip((old,new),("2026-12-21T20:00:01.000Z","2026-12-22T17:30:00.001Z"))]
        done,delays = bounds(runs,reports)
        self.assertEqual(delays,[1000,30001])
        self.assertEqual(openings(runs,done,10,30),
                         dict(evenings=2,received=2,reported=1,min_margin_ms=3599999))
        for bad in (reports[:1],reports+reports,[reports[0],dict(reports[1],exit_code=1)],
                    [reports[0],dict(reports[1],reported="2026-12-22T17:29:29.500Z")]):
            with self.assertRaises(ValueError):
                bounds(runs,bad)
