"""Full-length IFS forecasts for the private atlas, independent of the station panel."""
import gzip
import hashlib
import json
import math
import os
import zlib
from datetime import datetime, timedelta
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode

from collect import FIELDS, RUNS, fetch, now, require
from evaluate import distance

HOURS = 216  # Cover publication latency, today's remainder and seven local calendar days.
BATCH = 40


def eligible_run(t):
    cutoff = t - timedelta(hours=6)
    return cutoff.replace(hour=12 if cutoff.hour >= 12 else 0, minute=0, second=0, microsecond=0)


def weather_point(site):
    return round(site["lat"], 2), round(site["lon"], 2)


def parse_run(raw, init, points):
    records = json.loads(raw)
    if isinstance(records, dict) and len(points) == 1:
        records = [records]
    require(isinstance(records, list) and len(records) == len(points), "Incomplete site response")
    times = [(init + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(HOURS)]
    results = []
    for index, (cell, point) in enumerate(zip(records, points)):
        require(isinstance(cell, dict), "Invalid site response")
        require(cell.get("location_id", 0) == index, "Wrong grid sequence")
        require(cell.get("utc_offset_seconds") == 0, "Expected UTC")
        xy = (cell.get("latitude"), cell.get("longitude"))
        require(all(isinstance(x, (int, float)) and math.isfinite(x) for x in xy)
                and distance(point, xy) < 40, "Unexpected grid position")
        hourly = cell.get("hourly", {})
        require(hourly.get("time") == times, "Wrong model cycle or missing timestamp")
        result = dict(lat=xy[0], lon=xy[1])
        for key, name, unit, upper in zip(FIELDS, ["speed", "direction", "gust"],
                                           ["km/h", "°", "km/h"], [500, 360, 500]):
            require(cell.get("hourly_units", {}).get(key) == unit, "Wrong unit for "+key)
            series = hourly.get(key)
            require(isinstance(series, list) and len(series) == HOURS, "Wrong length for "+key)
            for i, x in enumerate(series):
                if name == "gust" and i == 0 and x is None:
                    continue
                require(type(x) in (float, int) and 0 <= x <= upper, "Invalid "+key+" at lead "+str(i))
            result[name] = series
        results.append(result)
    return results


def request_url(init, points):
    return RUNS + "?" + urlencode(dict(
        latitude=",".join(f"{lat:.2f}" for lat,lon in points),
        longitude=",".join(f"{lon:.2f}" for lat,lon in points),
        hourly=",".join(FIELDS), models="ecmwf_ifs", run=init.isoformat(timespec="minutes"),
        forecast_hours=HOURS, cell_selection="land", wind_speed_unit="kmh", timezone="GMT"))


def atomic_write(path, content):
    name = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".building-", delete=False) as tmp:
            name = tmp.name
            tmp.write(content)
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode(snapshot, init, points):
    require(snapshot["init"] == init.isoformat()+"Z", "Wrong cached initialization")
    require(len(snapshot["batches"]) == (len(points)+BATCH-1)//BATCH, "Missing forecast batch")
    series = []
    for i, b in enumerate(snapshot["batches"]):
        group = points[i*BATCH:(i+1)*BATCH]
        captured = datetime.strptime(b["fetched"], "%Y-%m-%dT%H:%M:%SZ")
        require(init <= captured < init+timedelta(hours=24), "Invalid acquisition time")
        require(request_url(init, group) == b["url"], "Grid request mismatch")
        raw = b["body"].encode()
        require(digest(raw) == b["sha256"], "Forecast checksum mismatch")
        series.extend(parse_run(raw, init, group))
    return dict(zip(points, series))


def download(init, points):
    batches = []
    for i in range(0, len(points), BATCH):
        url = request_url(init, points[i:i+BATCH])
        raw = fetch(url)
        batches.append(dict(url=url, sha256=digest(raw), body=raw.decode("utf-8"),
                            fetched=now().isoformat()+"Z"))
    return dict(init=init.isoformat()+"Z", batches=batches)


def outlook(folder, rows, refresh=False):
    """Fetch only opted-in, rounded sites. Never substitute another site's cached forecast."""
    targets = {r["id"]: weather_point(r) for r in rows if r.get("forecast_point") == "rounded"}
    if not targets:
        return None
    points = sorted(set(targets.values()))
    version = digest(json.dumps(points).encode())[:20]
    cache = folder/"forecasts"
    cache.mkdir(exist_ok=True)
    current = eligible_run(now())
    newest = cache/(current.strftime("%Y%m%d_%H")+"_"+version+".json.gz")

    def read_snapshot(path):
        try:
            init = datetime.strptime(path.name[:11], "%Y%m%d_%H")
            candidate = json.loads(gzip.decompress(path.read_bytes()))
            return candidate, decode(candidate, init, points)
        except (KeyError, ValueError, AttributeError, OSError, TypeError, EOFError, zlib.error):
            print("Invalid cached outlook:", path.name)
            return None, None

    cached = newest.is_file()
    snapshot, grids = read_snapshot(newest) if cached else (None, None)
    failed = cached and snapshot is None and not refresh
    if refresh and snapshot is None:
        try:
            candidate = download(current, points)
            grids = decode(candidate, current, points)
            atomic_write(newest, gzip.compress(json.dumps(candidate).encode(), mtime=0))
            snapshot = candidate
        except Exception as e:
            # Avoid printing request URLs containing the private list of weather points.
            print("Forecast refresh failed:", type(e).__name__)
            failed = True
    if snapshot is None:
        for path in sorted(cache.glob("*_"+version+".json.gz"), reverse=True):
            if path.name >= newest.name:
                continue
            snapshot, grids = read_snapshot(path)
            if snapshot is not None:
                break
            failed = True
    if not snapshot:
        if refresh or failed:
            raise RuntimeError("No complete forecast available. Previous atlas left intact.")
        return None
    data = {}
    for r in rows:
        if r["id"] in targets:
            grid = grids[targets[r["id"]]]
            km = distance((r["lat"], r["lon"]), (grid["lat"], grid["lon"]))
            data[r["id"]] = dict(**grid, km=round(km, 1))
    return dict(init=snapshot["init"], fetched=snapshot["batches"][-1]["fetched"],
                failed=failed, hours=HOURS, data=data)
