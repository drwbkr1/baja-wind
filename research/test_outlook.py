"""Offline checks for campsite forecast selection and provider responses."""
from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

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
            self.assertEqual(outlook(folder, rows, True), dict(first, failed=True))
            self.assertEqual(outlook(folder, rows), first)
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


if __name__ == "__main__":
    unittest.main()
