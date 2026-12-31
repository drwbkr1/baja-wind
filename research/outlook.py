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


class MissingWind(ValueError):
    """A required field is explicitly null in a response with the requested clock."""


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
                if x is None:
                    raise MissingWind("Missing "+key+" at lead "+str(i))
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


def atomic_write(path, content, *, replace=None):
    name = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".building-", delete=False) as tmp:
            name = tmp.name
            tmp.write(content)
        (os.replace if replace is None else replace)(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def digest(data):
    return hashlib.sha256(data).hexdigest()


CACHE_ERRORS = (KeyError, ValueError, AttributeError, OSError, TypeError, EOFError, OverflowError, zlib.error)


class GridConflict(ValueError):
    """Two responses disagree about the same model point in one issue."""


def checked_batch(batch, init, group, cells):
    """Common request and grid validation. Each archive enforces its own receipt window."""
    require(request_url(init, group) == batch["url"], "Grid request mismatch")
    raw = batch["body"].encode()
    require(digest(raw) == batch["sha256"], "Forecast checksum mismatch")
    grids = parse_run(raw, init, group)
    for grid in grids:
        cell = grid["lat"], grid["lon"]
        if cells.setdefault(cell, grid) != grid:
            raise GridConflict("Conflicting values at a shared model point")
    return grids


def decode(snapshot, init, points, *, partial=False):
    require("archive_kind" not in snapshot, "Research archive cannot supply an atlas forecast")
    require(snapshot["init"] == init.isoformat()+"Z", "Wrong cached initialization")
    # Completed snapshots from before resumable downloads have only the exact request URLs.
    if partial or "points_sha256" in snapshot:
        require(snapshot["points_sha256"] == digest(json.dumps(points).encode()), "Forecast roster changed")
    batches = snapshot["batches"]
    total = (len(points)+BATCH-1)//BATCH
    require(isinstance(batches, list) and (len(batches)<=total if partial else len(batches)==total),
            "Unexpected forecast batch count")
    series, cells = [], {}
    previous, clock = init, now()
    for i, b in enumerate(batches):
        group = points[i*BATCH:(i+1)*BATCH]
        captured = datetime.strptime(b["fetched"], "%Y-%m-%dT%H:%M:%SZ")
        require(previous <= captured < init+timedelta(hours=24) and captured <= clock,
                "Invalid acquisition time")
        previous = captured
        series.extend(checked_batch(b, init, group, cells))
    if not partial:
        return dict(zip(points, series, strict=True))


def pack(snapshot):
    return gzip.compress(json.dumps(snapshot, allow_nan=False).encode(), mtime=0)


def download(init, points, pending):
    """Persist a validated prefix. Only a complete snapshot may reach the atlas."""
    pending.parent.mkdir(exist_ok=True)
    version = digest(json.dumps(points).encode())
    empty = dict(init=init.isoformat()+"Z", points_sha256=version, batches=[])
    candidate = None
    if pending.is_file():
        try:
            saved = json.loads(gzip.decompress(pending.read_bytes()))
            decode(saved, init, points, partial=True)
            candidate = saved
        except CACHE_ERRORS:
            print("Invalid pending outlook. Restarting this issue.")
    if candidate is None:
        # A durable marker also covers interruption during the first request.
        atomic_write(pending, pack(empty))
        candidate = dict(empty, batches=[])
    elif "missing_wind" in candidate or "failed_at" in candidate:
        # An interrupted retry is not a new receipt. Never publish a failure
        # timestamp in a later successful snapshot.
        candidate.pop("missing_wind", None)
        candidate.pop("failed_at", None)
        atomic_write(pending, pack(candidate))
    batches = candidate["batches"]
    if batches:
        print("Validated forecast batches reused:", len(batches))
    for i in range(len(batches)*BATCH, len(points), BATCH):
        url = request_url(init, points[i:i+BATCH])
        try:
            raw = fetch(url)
            batch = dict(url=url, sha256=digest(raw), body=raw.decode("utf-8"),
                         fetched=now().isoformat()+"Z")
            decode(dict(candidate, batches=[*batches, batch]), init, points, partial=True)
        except Exception as error:
            # Never persist the rejected group. A disagreement also rules out
            # reusing the earlier group, so retry both in that case.
            kept = empty if isinstance(error, GridConflict) else candidate
            marker = dict(kept, failed_at=now().isoformat()+"Z")
            if isinstance(error, MissingWind):
                marker["missing_wind"] = True
            atomic_write(pending, pack(marker))
            raise
        batches.append(batch)
        atomic_write(pending, pack(candidate))
    return candidate


def request_points(rows):
    targets = {r["id"]: weather_point(r) for r in rows if r.get("forecast_point") == "rounded"}
    points = sorted(set(targets.values()))
    version = digest(json.dumps(points).encode())[:20]
    return targets, points, version


def project(rows, targets, snapshot, grids, failed=False):
    data = {}
    for r in rows:
        if r["id"] in targets:
            grid = grids[targets[r["id"]]]
            km = distance((r["lat"], r["lon"]), (grid["lat"], grid["lon"]))
            data[r["id"]] = dict(**grid, km=round(km, 1))
    return dict(init=snapshot["init"], fetched=snapshot["batches"][-1]["fetched"],
                failed=failed, hours=HOURS, data=data)


def cached_issue(folder, rows, init):
    """Read exactly one full issue, with the same validation as an operational build."""
    targets, points, version = request_points(rows)
    name = init.strftime("%Y%m%d_%H")+"_"+version+".json.gz"
    snapshot = json.loads(gzip.decompress((folder/"forecasts"/name).read_bytes()))
    return project(rows, targets, snapshot, decode(snapshot, init, points))


def previous_issue(folder, rows, current):
    """Optional comparison evidence. Do not fetch, backfill gaps or replace today's forecast."""
    if not current or current.get("failed"):
        return None
    try:
        init = datetime.strptime(current["init"], "%Y-%m-%dT%H:%M:%SZ")
        earlier = cached_issue(folder, rows, init-timedelta(hours=12))
        if earlier["fetched"] < current["fetched"]:
            return earlier
    except FileNotFoundError:
        return None
    except CACHE_ERRORS + (RecursionError, IndexError):
        print("Previous issue failed validation. Skipping the comparison.")
    return None


def outlook(folder, rows, refresh=False):
    """Fetch only opted-in, rounded sites. Never substitute another site's cached forecast."""
    targets, points, version = request_points(rows)
    if not targets:
        return None
    cache = folder/"forecasts"
    cache.mkdir(exist_ok=True)
    current = eligible_run(now())
    newest = cache/(current.strftime("%Y%m%d_%H")+"_"+version+".json.gz")

    pending = cache/"pending"/newest.name

    def read_snapshot(path):
        try:
            init = datetime.strptime(path.name[:11], "%Y%m%d_%H")
            candidate = json.loads(gzip.decompress(path.read_bytes()))
            return candidate, decode(candidate, init, points)
        except CACHE_ERRORS:
            print("Invalid cached outlook:", path.name)
            return None, None

    cached = newest.is_file()
    snapshot, grids = read_snapshot(newest) if cached else (None, None)
    failed = cached and snapshot is None and not refresh
    if refresh and snapshot is None:
        try:
            candidate = download(current, points, pending)
            grids = decode(candidate, current, points)
            atomic_write(newest, pack(candidate))
            snapshot = candidate
            try:
                pending.unlink(missing_ok=True)
            except OSError:
                # A valid published snapshot always takes precedence over pending work.
                print("Completed forecast retained. Pending copy could not be removed.")
        except Exception as e:
            # Avoid printing request URLs containing the private list of weather points.
            print("Forecast refresh failed:", type(e).__name__)
            failed = True
    marker = None
    if snapshot is None:
        # An offline rebuild cannot clear a failed or interrupted update. Also
        # retain the warning after rollover until a newer complete issue exists.
        unfinished = max((p.name for p in pending.parent.glob("*_"+version+".json.gz")
                          if p.name<=newest.name), default="")
        for path in sorted(cache.glob("*_"+version+".json.gz"), reverse=True):
            if path.name >= newest.name:
                continue
            snapshot, grids = read_snapshot(path)
            if snapshot is not None:
                if unfinished > path.name:
                    failed = True
                    marker = pending.parent/unfinished
                break
            failed = True
        if snapshot is None:
            existing = (folder/"index.html").is_file() and any(cache.glob("*.json.gz"))
            if existing or refresh or failed or unfinished:
                raise RuntimeError("No complete matching forecast. Run with --refresh. Previous atlas left intact.")
            return None
    result = project(rows, targets, snapshot, grids, failed)
    if marker:
        # This evidence belongs to the attempted issue, never to the complete
        # one being displayed. A rebuild is not an attempt. Older markers have
        # no time and a file modification date cannot establish one.
        try:
            attempt = datetime.strptime(marker.name[:11], "%Y%m%d_%H")
            prefix = json.loads(gzip.decompress(marker.read_bytes()))
            decode(prefix, attempt, points, partial=True)
            if attempt == current and prefix.get("missing_wind") is True:
                result["missingWind"] = True
            at = datetime.strptime(prefix["failed_at"], "%Y-%m-%dT%H:%M:%SZ")
            if (prefix["failed_at"] == at.isoformat()+"Z" and eligible_run(at) == attempt
                    and at <= now() and result["fetched"] <= prefix["failed_at"]
                    and all(batch["fetched"] <= prefix["failed_at"] for batch in prefix["batches"])):
                result["failedUpdate"] = dict(init=prefix["init"], at=prefix["failed_at"])
        except CACHE_ERRORS:
            pass
    return result
