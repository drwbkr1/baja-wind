"""Offline checks for campsite forecast selection and provider responses."""
import gzip
from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import outlook as api
import camp_history as history
from outlook import eligible_run, outlook, parse_run, weather_point


class ForecastSelection(unittest.TestCase):
    def test_full_run_after_publication_delay(self):
        for now, expected in [
            ("2027-01-01T00:00", "2026-12-31T12:00"),
            ("2027-01-01T05:59", "2026-12-31T12:00"),
            ("2027-01-01T06:00", "2027-01-01T00:00"),
            ("2027-01-01T17:59", "2027-01-01T00:00"),
            ("2027-01-01T18:00", "2027-01-01T12:00"),
            ("2027-01-01T23:59", "2027-01-01T12:00"),
        ]:
            with self.subTest(now=now):
                self.assertEqual(eligible_run(datetime.fromisoformat(now)),
                                 datetime.fromisoformat(expected))

    def test_weather_point_uses_only_rounded_coordinates(self):
        site = dict(lat=27.123456, lon=-113.567891, name="Test site")
        self.assertEqual(weather_point(site), (27.12, -113.57))
        self.assertEqual((site["lat"], site["lon"]), (27.123456, -113.567891))


class ForecastResponse(unittest.TestCase):
    init = datetime(2026, 12, 31, 12)
    points = [(27.12, -113.57), (24.65, -110.23)]
    fields = ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")

    def sample(self):
        times = [(self.init + timedelta(hours=i)).isoformat(timespec="minutes")
                 for i in range(216)]
        cells = []
        for index, (lat, lon) in enumerate(self.points):
            cell = dict(latitude=lat + .01, longitude=lon - .01, utc_offset_seconds=0,
                        hourly_units=dict(zip(self.fields, ["km/h", "°", "km/h"])),
                        hourly=dict(time=times.copy(),
                                    wind_speed_10m=[0.0] + [14.5 + index] * 215,
                                    wind_direction_10m=[0] + [270 + index] * 215,
                                    wind_gusts_10m=[None] + [21.2 + index] * 215))
            if index:
                cell["location_id"] = index
            cells.append(cell)
        return cells

    def parse(self, cells):
        return parse_run(json.dumps(cells).encode("utf-8"), self.init, self.points)

    def test_previous_issue_is_optional_exact_and_read_only(self):
        lat,lon = self.points[0]
        rows = [dict(id="bc-a",lat=lat,lon=lon,forecast_point="rounded")]
        with TemporaryDirectory() as tmp, patch("outlook.fetch") as fetch, patch("outlook.now") as clock:
            folder = Path(tmp)
            clock.return_value = self.init+timedelta(hours=7)
            fetch.return_value = json.dumps(self.sample()[0]).encode()
            first = outlook(folder, rows, True)
            path, = (folder/"forecasts").glob("*.json.gz")
            current = dict(first,init="2027-01-01T00:00:00Z",fetched="2027-01-01T07:00:00Z")
            clock.return_value += timedelta(hours=12)
            self.assertEqual(api.previous_issue(folder,rows,current),first)
            for other in (None,dict(current,failed=True),dict(current,init="2027-01-01T12:00:00Z"),
                          dict(current,fetched=first["fetched"])):
                self.assertIsNone(api.previous_issue(folder,rows,other))
            self.assertIsNone(api.previous_issue(folder,[dict(rows[0],lat=28)],current))
            data = json.loads(gzip.decompress(path.read_bytes()))
            data["batches"][0]["sha256"] = "bad"
            for raw in (api.pack(data),b"truncated"):
                path.write_bytes(raw)
                self.assertIsNone(api.previous_issue(folder,rows,current))
                self.assertEqual(path.read_bytes(),raw)
            fetch.assert_called_once()

    def test_private_cache_reuse_and_recovery(self):
        rows = [dict(id="bc-a", lat=27.123456, lon=-113.567891, forecast_point="rounded"),
                dict(id="bc-b", lat=27.123457, lon=-113.567891, forecast_point="rounded"),
                dict(id="bc-c", lat=29.0, lon=-112.0)]
        with TemporaryDirectory() as tmp, patch("outlook.fetch") as fetch, patch("outlook.now") as clock:
            folder = Path(tmp)
            clock.return_value = self.init + timedelta(hours=7)
            fetch.return_value = json.dumps(self.sample()[0]).encode()
            self.assertIsNone(outlook(folder, rows[2:], True))
            self.assertIsNone(outlook(folder, rows))
            fetch.assert_not_called()
            first = outlook(folder, rows, True)
            self.assertEqual(set(first["data"]), {"bc-a", "bc-b"})
            params = parse_qs(urlsplit(fetch.call_args.args[0]).query)
            self.assertEqual(params["latitude"], ["27.12"])
            self.assertEqual(params["longitude"], ["-113.57"])
            self.assertEqual(first, outlook(folder, rows, True))
            self.assertEqual(first, outlook(folder, rows))
            fetch.assert_called_once()

            path, = (folder/"forecasts").glob("*.json.gz")
            path.write_bytes(b"truncated")
            self.assertEqual(outlook(folder, rows, True), first)
            self.assertEqual(fetch.call_count, 2)
            clock.return_value += timedelta(hours=12)
            fetch.side_effect = TimeoutError
            expected = dict(first, failed=True, failedUpdate=dict(
                init="2027-01-01T00:00:00Z", at="2027-01-01T07:00:00Z"))
            self.assertEqual(outlook(folder, rows, True), expected)
            self.assertEqual(outlook(folder, rows), expected)
            self.assertEqual(len(list((folder/"forecasts").glob("*.json.gz"))), 1)
            rows[0]["lat"] += 1
            with self.assertRaisesRegex(RuntimeError, "Previous atlas left intact"):
                outlook(folder, rows, True)

    def test_preserves_grid_locations_values_units_and_order(self):
        for explicit_id in [False, True]:
            cells = self.sample()
            if explicit_id:
                cells[0]["location_id"] = 0
            result = self.parse(cells)
            self.assertEqual(len(result), len(cells))
            for row, cell in zip(result, cells):
                self.assertEqual((row["lat"], row["lon"]), (cell["latitude"], cell["longitude"]))
                for output, source in zip(("speed", "direction", "gust"), self.fields):
                    self.assertEqual(row[output], cell["hourly"][source])

    def test_rejects_wrong_cell_metadata(self):
        with self.assertRaises(ValueError):
            self.parse(self.sample()[:1])
        for key, wrong in [("location_id", 0), ("latitude", 27.12),
                           ("longitude", -115.8), ("utc_offset_seconds", -25200)]:
            with self.subTest(key=key):
                cells = self.sample()
                cells[1][key] = wrong
                with self.assertRaises(ValueError):
                    self.parse(cells)

    def test_rejects_incorrect_units_or_lengths(self):
        for field in self.fields:
            with self.subTest(unit=field):
                cells = self.sample()
                cells[0]["hourly_units"][field] = "mph"
                with self.assertRaises(ValueError):
                    self.parse(cells)
        for field in ("time", *self.fields):
            with self.subTest(length=field):
                cells = self.sample()
                cells[1]["hourly"][field].pop()
                with self.assertRaises(ValueError):
                    self.parse(cells)

    def test_rejects_shifted_or_repeated_hour(self):
        for lead in (0, 100, 215):
            with self.subTest(lead=lead):
                cells = self.sample()
                times = cells[1]["hourly"]["time"]
                times[lead] = times[lead - 1 if lead else 1]
                with self.assertRaises(ValueError):
                    self.parse(cells)

    def test_rejects_missing_or_out_of_range_data(self):
        for field, lead, value in [
            ("wind_speed_10m", 0, None),
            ("wind_direction_10m", 0, None),
            ("wind_gusts_10m", 1, None),
            ("wind_speed_10m", 215, None),
            ("wind_speed_10m", 145, -1.5),
            ("wind_direction_10m", 151, 361),
            ("wind_direction_10m", 80, -1),
            ("wind_gusts_10m", 60, -10),
            ("wind_speed_10m", 91, "15.5"),
            ("wind_direction_10m", 24, float("nan")),
        ]:
            with self.subTest(field=field, lead=lead, value=value):
                cells = self.sample()
                cells[1]["hourly"][field][lead] = value
                with self.assertRaises(ValueError):
                    self.parse(cells)


class RefreshRecovery(unittest.TestCase):
    init = datetime(2026, 12, 31, 12)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cache = self.root/"forecasts"
        self.rows = [dict(id="bc-"+str(i), lat=27+i/100, lon=-113.0, forecast_point="rounded")
                     for i in range(41)]
        self.time = self.init+timedelta(hours=7)
        self.requests = []
        for target,func in [("outlook.fetch",self.fetch),("outlook.now",lambda:self.time)]:
            mock = patch(target, side_effect=func)
            mock.start()
            self.addCleanup(mock.stop)

    def fetch(self, url):
        q = parse_qs(urlsplit(url).query)
        points = list(zip(q["latitude"][0].split(","),q["longitude"][0].split(",")))
        t = datetime.fromisoformat(q["run"][0])
        self.requests.append((t,len(points)))
        times = [(t+timedelta(hours=i)).isoformat(timespec="minutes") for i in range(216)]
        cells = []
        for i,(lat,lon) in enumerate(points):
            cells.append(dict(location_id=i,latitude=float(lat),longitude=float(lon),utc_offset_seconds=0,
                              hourly_units=dict(zip(api.FIELDS,["km/h","°","km/h"])),
                              hourly=dict(time=times,wind_speed_10m=[t.day]*216,
                                          wind_direction_10m=[0]*216,wind_gusts_10m=[None]+[35]*215)))
        return json.dumps(cells).encode()

    def interrupt(self, error=TimeoutError):
        def drop(url):
            if len(self.requests)==1:
                raise error("No signal")
            return self.fetch(url)
        self.requests.clear()
        with patch("outlook.fetch", side_effect=drop):
            return outlook(self.root,self.rows,True)

    def pending(self):
        path, = (self.cache/"pending").glob("*.json.gz")
        return path

    def test_research_download_resumes_without_replacing_or_exposing_raw_batches(self):
        t = self.init+timedelta(hours=25)
        def drop(url):
            if self.requests:
                raise TimeoutError
            return self.fetch(url)
        with patch("camp_history.now",return_value=t):
            with self.assertRaises(TimeoutError):
                history.read_late(self.root,self.rows,self.init,drop)
            self.assertIsNone(history.read_late(self.root,self.rows,self.init))
        path, = (self.root/"history").rglob("*.gz")
        first = path.read_bytes()
        with self.assertRaises(FileExistsError):
            history.publish(path,b"do not replace")
        self.assertEqual(path.read_bytes(),first)
        with patch("camp_history.now",return_value=t+timedelta(hours=1)):
            record = history.read_late(self.root,self.rows,self.init,self.fetch)
            self.assertEqual(record,history.read_late(self.root,self.rows,self.init,self.fetch))
        self.assertEqual([n for _,n in self.requests],[40,1])
        self.assertEqual(len(record["grids"]),41)
        self.assertEqual([r["fetched"] for r in record["receipts"]],
                         [(t+timedelta(hours=h)).isoformat()+"Z" for h in (0,1)])
        self.assertNotIn("data",record)
        self.assertIsNone(outlook(self.root,self.rows))
        self.assertFalse(list(self.cache.glob("*.gz")))
        with self.assertRaisesRegex(ValueError,"Research archive"):
            api.decode(json.loads(gzip.decompress(first)),self.init,api.request_points(self.rows)[1])

    def test_recovery_rejects_live_slots_changed_checksums_and_future_receipts(self):
        with patch("camp_history.now",return_value=self.time):
            with self.assertRaisesRegex(ValueError,"live window"):
                history.read_late(self.root,self.rows,self.init,self.fetch)
        self.assertFalse(self.requests)
        t = self.init+timedelta(hours=25)
        with patch("camp_history.now",return_value=t):
            history.read_late(self.root,self.rows,self.init,self.fetch)
            path = sorted((self.root/"history").rglob("*.gz"))[0]
            original = json.loads(gzip.decompress(path.read_bytes()))
            for key,value in (("sha256","invalid"),("fetched",(t+timedelta(minutes=1)).isoformat()+"Z"),
                              ("fetched",self.time.isoformat()+"Z"),("url","bad")):
                changed = dict(original,batch=dict(original["batch"],**{key:value}))
                path.write_bytes(api.pack(changed))
                with self.assertRaises(ValueError):
                    history.read_late(self.root,self.rows,self.init,self.fetch)
            self.assertEqual(len(self.requests),2)
            outlook(self.root,self.rows,True)
            with self.assertRaisesRegex(ValueError,"Original issue exists"):
                history.read_late(self.root,self.rows,self.init,self.fetch)

    def test_resume_only_missing_group_across_year_boundary_and_preserve_receipt_times(self):
        first = outlook(self.root,self.rows,True)
        self.time += timedelta(hours=12)
        expected = dict(first, failed=True, failedUpdate=dict(
            init="2027-01-01T00:00:00Z", at="2027-01-01T07:00:00Z"))
        self.assertEqual(self.interrupt(),expected)
        self.assertEqual(outlook(self.root,self.rows),expected)
        self.assertEqual(len(list(self.cache.glob("*.json.gz"))),1)
        stage = self.pending()
        partial = json.loads(gzip.decompress(stage.read_bytes()))
        self.assertEqual(len(partial["batches"]),1)
        captured = self.time.isoformat()+"Z"
        self.time += timedelta(hours=2)
        self.assertEqual(outlook(self.root,self.rows),expected)
        updated = outlook(self.root,self.rows,True)
        self.assertEqual(self.requests,[(self.init+timedelta(hours=12),n) for n in (40,1)])
        self.assertFalse(stage.exists())
        self.assertEqual(updated["fetched"],self.time.isoformat()+"Z")
        self.assertTrue(all(r["speed"]==[1]*216 for r in updated["data"].values()))
        complete = json.loads(gzip.decompress((self.cache/stage.name).read_bytes()))
        self.assertNotIn("failed_at",complete)
        self.assertNotIn("failedUpdate",updated)
        self.assertEqual(complete["batches"][0],partial["batches"][0])
        self.assertEqual([b["fetched"] for b in complete["batches"]],[captured,updated["fetched"]])
        self.assertEqual(outlook(self.root,self.rows),updated)

    def test_interrupted_before_receipt_retains_warning_and_old_snapshot(self):
        first = outlook(self.root,self.rows,True)
        self.time += timedelta(hours=12)
        with patch("outlook.fetch",side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):
            outlook(self.root,self.rows,True)
        self.assertEqual(outlook(self.root,self.rows),dict(first,failed=True))
        self.time += timedelta(hours=12)
        self.assertEqual(outlook(self.root,self.rows),dict(first,failed=True))
        fresh = outlook(self.root,self.rows,True)
        self.assertFalse(fresh["failed"])
        self.assertEqual(fresh["init"],"2027-01-01T12:00:00Z")
        self.time += timedelta(hours=12)
        self.assertEqual(outlook(self.root,self.rows),fresh)

    def test_no_partial_publication_even_when_all_batches_arrived(self):
        write = api.atomic_write
        def stop(path,body):
            if path.parent==self.cache:
                raise OSError("Disk unavailable")
            write(path,body)
        with patch("outlook.atomic_write",side_effect=stop),self.assertRaises(RuntimeError):
            outlook(self.root,self.rows,True)
        self.assertFalse(list(self.cache.glob("*.json.gz")))
        with self.assertRaises(RuntimeError):
            outlook(self.root,self.rows)
        self.requests.clear()
        self.time += timedelta(minutes=20)
        restored = outlook(self.root,self.rows,True)
        self.assertEqual(self.requests,[])
        self.assertEqual(restored["fetched"],"2026-12-31T19:00:00Z")
        self.assertEqual(len(restored["data"]),41)

    def test_wrong_run_or_different_last_point_never_resumes_a_prefix(self):
        with self.assertRaises(KeyboardInterrupt):
            self.interrupt(KeyboardInterrupt)
        stage = self.pending()
        for change in ("roster","run"):
            with self.subTest(change=change):
                self.requests.clear()
                rows = [dict(s) for s in self.rows]
                if change=="roster":
                    rows[-1]["lat"] += .01
                else:
                    self.time += timedelta(hours=12)
                result = outlook(self.root,rows,True)
                self.assertFalse(result["failed"])
                self.assertEqual([n for _,n in self.requests],[40,1])
                self.assertTrue(stage.exists())

    def test_untrusted_staging_is_replaced_only_with_revalidated_data(self):
        for field in ("body","url","fetched","points_sha256","truncated"):
            with self.subTest(field=field):
                with self.assertRaises(RuntimeError):
                    self.interrupt()
                stage = max((self.cache/"pending").glob("*.json.gz"))
                saved = json.loads(gzip.decompress(stage.read_bytes()))
                if field=="points_sha256":
                    saved[field] = "wrong"
                else:
                    saved["batches"][0][field] = "2099-01-01T01:00:00Z"
                stage.write_bytes(b"broken" if field=="truncated" else api.pack(saved))
                self.requests.clear()
                self.assertFalse(outlook(self.root,self.rows,True)["failed"])
                self.assertEqual([n for _,n in self.requests],[40,1])
                self.time += timedelta(hours=12)
                # Change the last point to give the next case a cold cache.
                self.rows[-1]["lat"] += .01

    def test_do_not_replace_a_previous_atlas_after_a_roster_change(self):
        outlook(self.root,self.rows,True)
        previous = self.root/"index.html"
        previous.write_text("Previous atlas")
        self.rows[-1]["lat"] += .1
        self.requests.clear()
        with self.assertRaisesRegex(RuntimeError, "Previous atlas left intact"):
            outlook(self.root,self.rows)
        self.assertEqual(previous.read_text(),"Previous atlas")
        self.assertFalse(self.requests)

    def test_invalid_second_batch_never_publishes_or_replaces_the_first(self):
        def invalid(url):
            raw = self.fetch(url)
            if len(self.requests)==1:
                return raw
            body = json.loads(raw)
            body[0]["hourly"]["wind_gusts_10m"][-1] = None
            return json.dumps(body).encode()
        with patch("outlook.fetch",side_effect=invalid),self.assertRaises(RuntimeError):
            outlook(self.root,self.rows,True)
        self.assertFalse(list(self.cache.glob("*.json.gz")))
        self.requests.clear()
        result = outlook(self.root,self.rows,True)
        self.assertEqual(self.requests,[(self.init,1)])
        self.assertEqual(len(result["data"]),41)

    def test_missing_wind_explanation_survives_rebuild_and_clears_on_retry(self):
        first = outlook(self.root,self.rows,True)
        self.time += timedelta(hours=12)
        self.requests.clear()

        def incomplete(url):
            cells = json.loads(self.fetch(url))
            if len(cells)==1:
                cells[0]["hourly"]["wind_direction_10m"][73] = None
            return json.dumps(cells).encode()

        with patch("outlook.fetch",side_effect=incomplete):
            latest = outlook(self.root,self.rows,True)
        attempt = dict(init="2027-01-01T00:00:00Z", at="2027-01-01T07:00:00Z")
        self.assertEqual(latest,dict(first,failed=True,missingWind=True,failedUpdate=attempt))
        self.time += timedelta(minutes=17)
        self.assertEqual(outlook(self.root,self.rows),latest)
        pending = json.loads(gzip.decompress(self.pending().read_bytes()))
        self.assertEqual(len(pending["batches"]),1)
        self.assertNotIn("missing_wind",pending["batches"][0])
        expected = dict(first,failed=True,failedUpdate=dict(attempt,at="2027-01-01T07:17:00Z"))
        with patch("outlook.fetch",side_effect=TimeoutError):
            self.assertEqual(outlook(self.root,self.rows,True),expected)
        self.assertEqual(outlook(self.root,self.rows),expected)
        updated = outlook(self.root,self.rows,True)
        self.assertFalse(updated["failed"])
        self.assertNotIn("missingWind",updated)
        self.assertNotIn("failedUpdate",updated)
        self.assertEqual([n for _,n in self.requests],[40,1,1])

    def test_missing_values_in_first_group_stop_before_second_request(self):
        first = outlook(self.root,self.rows,True)
        self.time += timedelta(hours=12)
        self.requests.clear()

        def trailing_gap(url):
            cells = json.loads(self.fetch(url))
            for c in cells:
                for key in api.FIELDS:
                    c["hourly"][key][73:] = [None]*(api.HOURS-73)
            return json.dumps(cells).encode()

        failed = dict(first,failed=True,failedUpdate=dict(
            init="2027-01-01T00:00:00Z", at="2027-01-01T07:00:00Z"))
        with patch("outlook.fetch",side_effect=trailing_gap):
            self.assertEqual(outlook(self.root,self.rows,True),dict(failed,missingWind=True))
        self.assertEqual([n for _,n in self.requests],[40])
        self.assertEqual(json.loads(gzip.decompress(self.pending().read_bytes()))["batches"],[])
        self.time += timedelta(hours=12)
        self.assertEqual(outlook(self.root,self.rows),failed)

    def test_unknown_or_impossible_attempt_times_never_replace_the_pause_or_saved_receipt(self):
        first = outlook(self.root,self.rows,True)
        self.time += timedelta(hours=12)
        self.interrupt()
        marker = self.pending()
        prefix = json.loads(gzip.decompress(marker.read_bytes()))
        self.time += timedelta(minutes=5)
        for value in [None, "2027-01-01T7:00:00Z", "bad", 0, [], "2027-01-01T05:59:59Z",
                      "2027-01-01T06:59:59Z", "2027-01-01T07:05:01Z"]:
            with self.subTest(value=value):
                changed = dict(prefix,failed_at=value,missing_wind=True)
                if value is None:
                    del changed["failed_at"]
                marker.write_bytes(api.pack(changed))
                self.assertEqual(outlook(self.root,self.rows),dict(first,failed=True,missingWind=True))

    def test_failed_request_uses_actual_stop_time_and_newer_untimed_marker_wins(self):
        first = outlook(self.root,self.rows,True)
        self.time += timedelta(hours=12)
        def drop(url):
            self.time += timedelta(seconds=32)
            raise TimeoutError
        with patch("outlook.fetch",side_effect=drop):
            result = outlook(self.root,self.rows,True)
        self.assertEqual(result,dict(first,failed=True,failedUpdate=dict(
            init="2027-01-01T00:00:00Z", at="2027-01-01T07:00:32Z")))
        self.time += timedelta(hours=12)
        with patch("outlook.fetch",side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):
            outlook(self.root,self.rows,True)
        self.assertEqual(outlook(self.root,self.rows),dict(first,failed=True))

    def test_corrupt_final_cache_never_displaces_known_good_fallback(self):
        first = outlook(self.root,self.rows,True)
        self.time += timedelta(hours=12)
        outlook(self.root,self.rows,True)
        path = max(self.cache.glob("*.json.gz"))
        record = json.loads(gzip.decompress(path.read_bytes()))
        record["batches"][1]["fetched"] = (self.time-timedelta(minutes=1)).isoformat()+"Z"
        path.write_bytes(api.pack(record))
        self.assertEqual(outlook(self.root,self.rows),dict(first,failed=True))
        self.requests.clear()
        self.assertFalse(outlook(self.root,self.rows,True)["failed"])
        self.assertEqual([n for _,n in self.requests],[40,1])

    def test_rejected_bytes_are_excluded_from_the_timed_retry(self):
        previous = outlook(self.root,self.rows,True)
        self.time += timedelta(hours=12)
        with patch("outlook.fetch",return_value=b"invalid-forecast"):
            result = outlook(self.root,self.rows,True)
        self.assertEqual(result,dict(previous,failed=True,failedUpdate=dict(
            init="2027-01-01T00:00:00Z", at="2027-01-01T07:00:00Z")))
        raw = gzip.decompress(self.pending().read_bytes())
        self.assertNotIn(b"invalid-forecast",raw)
        self.assertEqual(json.loads(raw)["batches"],[])

    def test_conflicting_values_across_batches_require_a_fresh_set(self):
        def overlap(url,conflict):
            cells = json.loads(self.fetch(url))
            if len(cells)==1:
                cells[0]["latitude"] = self.rows[-2]["lat"]
                if conflict:
                    cells[0]["hourly"]["wind_direction_10m"][16] = 12
            return json.dumps(cells).encode()
        with patch("outlook.fetch",side_effect=lambda u:overlap(u,True)),self.assertRaises(RuntimeError):
            outlook(self.root,self.rows,True)
        marker = json.loads(gzip.decompress(self.pending().read_bytes()))
        self.assertEqual(marker["batches"],[])
        self.assertEqual(marker["failed_at"],"2026-12-31T19:00:00Z")
        self.assertFalse(list(self.cache.glob("*.json.gz")))
        self.requests.clear()
        with patch("outlook.fetch",side_effect=lambda u:overlap(u,False)):
            good = outlook(self.root,self.rows,True)
        self.assertEqual([n for _,n in self.requests],[40,1])
        self.assertEqual(good["data"]["bc-39"]["direction"],good["data"]["bc-40"]["direction"])


if __name__ == "__main__":
    unittest.main()
