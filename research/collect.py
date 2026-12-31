"""Continuous research archive for a fixed panel of public Baja weather stations."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import sqlite3
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from acquire import AIRPORTS, IEM, RUNS, SIVEA
from evaluate import CORE, distance, number
import report_clock
from quality import (AUDIT_SCHEMA, IdentityConflict, IncompleteForecast, describe, holds, log_rejection,
                     record_hold, start_run, finish_run, verify_audit)

HOME = Path(__file__).resolve().parents[1] / "data" / "archive"
SIX = timedelta(hours=6)
FIELDS = ["wind_speed_10m", "wind_direction_10m", "wind_gusts_10m"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS raw (
  key TEXT PRIMARY KEY, fetched_utc TEXT NOT NULL, url TEXT NOT NULL,
  sha256 TEXT NOT NULL, compressed BLOB NOT NULL, info TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS forecast (
  init_utc TEXT, station TEXT, lead_h INTEGER, valid_utc TEXT,
  cell_lat REAL, cell_lon REAL, speed_kmh REAL, from_deg REAL, gust_kmh REAL,
  source_key TEXT REFERENCES raw(key), PRIMARY KEY(init_utc,station,lead_h)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS observation (
  station TEXT, valid_utc TEXT, speed_kmh REAL, from_deg REAL, gust_kmh REAL,
  source_key TEXT REFERENCES raw(key), PRIMARY KEY(station,valid_utc,source_key)) WITHOUT ROWID;
CREATE VIEW IF NOT EXISTS latest_observation AS
  SELECT station, valid_utc, speed_kmh, from_deg, gust_kmh, source_key FROM (
    SELECT o.*, ROW_NUMBER() OVER (PARTITION BY station,valid_utc ORDER BY source_key DESC) AS rn
    FROM observation o
  ) WHERE rn=1;
CREATE TABLE IF NOT EXISTS events (
  at_utc TEXT, source_key TEXT, outcome TEXT, detail TEXT);
"""


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def stamp(t):
    return t.isoformat(timespec="seconds")


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def connect(folder):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "wind.sqlite3", timeout=30)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA + AUDIT_SCHEMA)
    return db


def verify(db):
    require(db.execute("PRAGMA quick_check").fetchone() == ("ok",), "SQLite integrity")
    require(not db.execute("PRAGMA foreign_key_check").fetchone(), "Dangling source record")
    for key, digest, packed in db.execute("SELECT key,sha256,compressed FROM raw"):
        require(hashlib.sha256(gzip.decompress(packed)).hexdigest() == digest, key + " hash")
    verify_audit(db)
    # A completely lost cycle has no rows to group. Start from the raw receipts.
    sources = {k for k, in db.execute("SELECT key FROM raw WHERE key LIKE 'ifs/%'")}
    sites = set(roster(db)) if sources else set()
    seen = {}
    for key, init, station, n, lo, hi in db.execute("""
            SELECT source_key,init_utc,station,count(*),min(lead_h),max(lead_h)
            FROM forecast GROUP BY source_key,init_utc,station"""):
        require(key == "ifs/"+init and (n, lo, hi) == (168, 0, 167), init+" shape")
        seen.setdefault(key,set()).add(station)
    require(sources == set(seen), "Missing or unexpected normalized forecast cycle")
    for key in sources:
        require(seen[key] == sites, key+" station mismatch")


def fetch(url):
    for attempt in range(3):
        time.sleep([0.6, 3, 10][attempt])
        try:
            with urlopen(url, timeout=35) as response:
                return response.read()
        except HTTPError as e:
            if e.code < 500 or attempt == 2:
                raise
        except (TimeoutError, OSError):
            if attempt == 2:
                raise


def record(db, key, data, url, fetched, info):
    db.execute("INSERT INTO raw VALUES (?,?,?,?,?,?)", (
        key, stamp(fetched), url, hashlib.sha256(data).hexdigest(),
        gzip.compress(data, compresslevel=5, mtime=0), json.dumps(info, ensure_ascii=False)))


def exists(db, key):
    return db.execute("SELECT 1 FROM raw WHERE key=?", (key,)).fetchone() is not None


def roster(db):
    return json.loads(db.execute("SELECT info FROM raw WHERE key='panel'").fetchone()[0])


def setup(db):
    if exists(db, "panel"):
        return
    url = SIVEA + "getTodasEstaciones.php"
    raw = fetch(url)
    when = now()
    panel = {}
    for s in json.loads(raw.decode("utf-8-sig")):
        if s["estado"] not in ("Baja California", "Baja California Sur"):
            continue
        k = s["estacion_m"].strip()
        entry = dict(lat=float(s["latitud"]), lon=float(s["longitud"]), name=s["nombre_estacion"],
                     state=s["estado"], agency=s["organismo"])
        require(k and panel.setdefault(k, entry) == entry, "Conflicting station ID " + k)
    require(set(CORE) <= panel.keys(), "SIVEA catalog missing pilot stations")
    iem_url = IEM + "geojson/network/MX__ASOS.geojson"
    airports = fetch(iem_url)
    features = {f["id"]: f for f in json.loads(airports)["features"]}
    for k in AIRPORTS:
        a = features[k]
        lon, lat = a["geometry"]["coordinates"][:2]
        panel[k] = dict(lat=lat, lon=lon, name=a["properties"]["sname"], agency="IEM")
    for k, s in panel.items():
        require(22 < s['lat'] < 34 and -120 < s['lon'] < -108, k + " outside panel area")
    with db:
        record(db, "airports", airports, iem_url, now(), AIRPORTS)
        record(db, "panel", raw, url, when, dict(sorted(panel.items())))


def latest_eligible(t):
    """Most recent six-hour issue after allowing six hours for publication."""
    cutoff = t-SIX
    return cutoff.replace(hour=(cutoff.hour//6)*6, minute=0, second=0, microsecond=0)


def due_cycles(t, first, saved, failures=None):
    last = latest_eligible(t)
    start = first if first is not None else last-3*SIX
    missing = [last-i*SIX for i in range((last-start)//SIX+1) if stamp(last-i*SIX) not in saved]
    if failures and len(missing)>8:
        # A repeatedly unavailable issue must not monopolize recovery after downtime.
        missing[1:] = sorted(missing[1:], key=lambda dt: failures.get(stamp(dt), ""))
    return missing[:8], max(0, len(missing)-8)


def forecast_queue(db, t, first):
    """Read accepted keys and retry history. Return the next batch and deferred count."""
    saved = {key[4:] for key, in db.execute("SELECT key FROM raw WHERE key LIKE 'ifs/%'")}
    failures = {key[4:]:attempted for key,attempted in db.execute(
        "SELECT source_key,max(at_utc) FROM events WHERE outcome='error' AND source_key LIKE 'ifs/%' GROUP BY source_key")}
    return due_cycles(t, first, saved, failures)


def observation_queue(db, t, panel):
    """Yield missing daily keys and whether the collector already handled a hold."""
    for k in ["IEM"]+[s for s in panel if s not in AIRPORTS]:
        key = "obs/"+k+"/"+t.date().isoformat()
        if exists(db, key):
            continue
        handled = k in holds(db) and db.execute(
            "SELECT 1 FROM events WHERE source_key=? AND outcome='held'", (key,)).fetchone() is not None
        yield k, key, handled


def parse_run(data, init, panel):
    grid = json.loads(data)
    require(isinstance(grid, list) and len(grid) == len(panel), "Incomplete IFS panel")
    expected = [(init+timedelta(hours=h)).isoformat(timespec="minutes") for h in range(168)]
    horizon = 145 if init.hour in (6,18) else 168
    rows, missing = [], {}
    for i, (station, meta) in enumerate(panel.items()):
        cell = grid[i]
        require(cell.get("location_id", 0) == i and cell["utc_offset_seconds"] == 0, "Order or offset")
        xy = cell["latitude"], cell["longitude"]
        require(distance((meta["lat"], meta["lon"]), xy) < 40, "Check IFS grid for "+station)
        values = cell["hourly"]
        require(values["time"] == expected, "Mismatched forecast initialization")
        for key, unit in zip(FIELDS, ["km/h","°","km/h"]):
            require(cell["hourly_units"][key] == unit and len(values[key]) == 168, key+" schema")
        for h, valid in enumerate(expected):
            v = [values[key][h] for key in FIELDS]
            for j, x in enumerate(v):
                if x is None:
                    if h < horizon and not (j == 2 and h == 0):
                        missing.setdefault(station, {}).setdefault(FIELDS[j], []).append(h)
                else:
                    require(math.isfinite(x) and 0 <= x <= (360 if j == 1 else 500), "Invalid IFS value")
            rows.append((stamp(init), station, h, valid+":00", *xy, *v))
    if missing:
        raise IncompleteForecast(missing)
    return rows


def forecast_url(init, panel):
    params = dict(latitude=",".join(str(s["lat"]) for s in panel.values()),
                  longitude=",".join(str(s["lon"]) for s in panel.values()),
                  hourly=",".join(FIELDS), models="ecmwf_ifs", run=init.isoformat(timespec="minutes"),
                  forecast_hours=168, cell_selection="land", wind_speed_unit="kmh", timezone="GMT")
    return RUNS+"?"+urlencode(params)


def save_run(db, init, panel):
    url = forecast_url(init, panel)
    data = fetch(url)
    when = now()
    key = "ifs/"+stamp(init)
    try:
        rows = parse_run(data, init, panel)
    except Exception as exc:
        log_rejection(db, key, data, url, stamp(when), exc, stations=list(panel))
        raise
    with db:
        record(db, key, data, url, when, dict(stations=list(panel), speed_slots=sum(r[6] is not None for r in rows)))
        db.executemany("INSERT INTO forecast VALUES (?,?,?,?,?,?,?,?,?,?)", (r+(key,) for r in rows))


def replay_forecasts(db, checked):
    """After the shape and hash audit, reproduce each accepted forecast in memory."""
    panel = roster(db) if exists(db, "panel") else {}
    issues = rows = 0
    for key, fetched, url, packed, meta in db.execute("""
            SELECT key,fetched_utc,url,compressed,info FROM raw
            WHERE key LIKE 'ifs/%' ORDER BY key"""):
        init, receipt = datetime.fromisoformat(key[4:]), datetime.fromisoformat(fetched)
        require(init.tzinfo is None and key=="ifs/"+stamp(init) and init==latest_eligible(init+SIX),
                key+" invalid initialization")
        require(receipt.tzinfo is None and stamp(receipt)==fetched and init+SIX<=receipt<=checked,
                key+" invalid receipt time")
        info = json.loads(meta)
        require(isinstance(info,dict) and panel and info.get("stations")==list(panel),
                key+" station order mismatch")
        require(url==forecast_url(init,panel), key+" request mismatch")
        expected = parse_run(gzip.decompress(packed),init,panel)
        require(info.get("speed_slots")==sum(r[6] is not None for r in expected),
                key+" speed count mismatch")
        # The primary key starts with init_utc. A source_key scan per issue
        # would read the entire growing archive on every iteration.
        stored = db.execute("""SELECT init_utc,station,lead_h,valid_utc,cell_lat,cell_lon,
                                     speed_kmh,from_deg,gust_kmh,source_key
                              FROM forecast WHERE init_utc=? ORDER BY station,lead_h""", (stamp(init),))
        columns = [field[0] for field in stored.description]
        for original, actual in zip(sorted(expected), stored, strict=True):
            values = original+(key,)
            if values != tuple(actual):
                field = next(name for name,a,b in zip(columns,values,actual) if a!=b)
                raise ValueError(f"{key} {original[1]} lead {original[2]} {field} differs from receipt")
        issues += 1
        rows += len(expected)
    return issues, rows


def verify_archive(db):
    """Offline operational audit. Keep winter enrollment and scoring separate."""
    verify(db)
    checked = now()
    return replay_forecasts(db, checked), replay_observations(db, checked)


def parse_sivea(data, k, meta):
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    require(len(rows) >= 10 and rows[2][1].strip() == meta["name"].strip()
            and rows[3][1] == meta["state"], "SIVEA identity "+k)
    actual = (float(rows[5][1]), float(rows[6][1]))
    expected = (meta["lat"], meta["lon"])
    require(all(math.isfinite(v) for v in actual), "Invalid station coordinates")
    if any(abs(x-y) >= .001 for x,y in zip(actual, expected)):
        raise IdentityConflict(k, expected, actual)
    headers = [x.lower() for x in rows[9]]
    require(headers[1] == "fecha utc", "SIVEA timestamps")
    si = headers.index("rapidez de viento (km/h)")
    gi = headers.index("rapidez de ráfaga (km/h)")
    di = next(i for i, x in enumerate(headers) if x.startswith("dirección del viento"))
    for r in rows[10:]:
        if not r:
            continue
        yield k, stamp(datetime.fromisoformat(r[1])), number(r[si],150), number(r[di],360), number(r[gi],200)


def metar_url(start, end):
    params = dict(station=AIRPORTS, data=["sknt", "drct", "gust"],
                  year1=start.year, month1=start.month, day1=start.day, year2=end.year,
                  month2=end.month, day2=end.day, tz="Etc/UTC", format="onlycomma",
                  latlon="no", elev="no", missing="M", trace="T", direct="no", report_type=3)
    return IEM+"cgi-bin/request/asos.py?"+urlencode(params, doseq=True)


def parse_metar(data):
    def speed(s):
        x = number(s, 150)
        return x*1.852 if x is not None else None
    for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        require(r["station"] in AIRPORTS, "Unexpected airport")
        yield (r["station"], stamp(datetime.fromisoformat(r["valid"])),
               speed(r["sknt"]), number(r["drct"],360), speed(r["gust"]))


def clean(rows, fetched):
    unique, conflicts = {}, set()
    for r in rows:
        require(datetime.fromisoformat(r[1]) <= fetched + timedelta(minutes=15), "Future observation")
        key = r[:2]
        if key in unique and unique[key] != r:
            conflicts.add(key)
        unique[key] = r
    return [r for k,r in unique.items() if k not in conflicts], len(conflicts)


def observation_url(k, panel, t, gap, refresh):
    if k == "IEM":
        days = max(90 if refresh else 7, gap + 1)
        return metar_url(t - timedelta(days=days), t + timedelta(days=1))
    return SIVEA + "getReporteEstacion.php?" + urlencode(
        dict(tipo=3 if refresh else 2, nombre_estacion=panel[k]["name"]))


def observation_receipt(record, panel, previous, checked):
    """Check one daily source against the roster, request, clock and receipt metadata."""
    key, fetched, url, packed, metadata = record
    _, k, label = key.split("/")
    require(k == "IEM" or (k in panel and k not in AIRPORTS), key + " unknown observation source")
    day, when = datetime.fromisoformat(label), datetime.fromisoformat(fetched)
    require(label == day.date().isoformat() and when.tzinfo is None and fetched == stamp(when)
            and day <= when <= checked, key + " invalid receipt time")
    info = json.loads(metadata)
    require(isinstance(info, dict) and "days_since_fetch" in info, key + " incomplete metadata")
    gap, last = info["days_since_fetch"], previous.get(k)
    if last is None:
        require(gap is None, key + " missing previous receipt")
        gap = 90
    else:
        # The key dates the start of collection. A download may finish after midnight.
        latest_start = min(when, day + timedelta(days=1, seconds=-1))
        require(type(gap) is int and max(0, (day - last).days) <= gap <= (latest_start - last).days,
                key + " inconsistent receipt sequence")
    previous[k] = when
    # A quiet station can trigger a longer request even after a recent fetch.
    modes = (True,) if gap >= 6 or day.day == 1 else (False, True)
    allowed = {observation_url(k, panel, day, gap, mode): mode for mode in modes}
    require(url in allowed, key + " observation request mismatch")
    data = gzip.decompress(packed)
    parsed = parse_metar(data) if k == "IEM" else parse_sivea(data, k, panel[k])
    rows, conflicts = clean(parsed, when)
    require(rows or (k != "IEM" and allowed[url]), key + " empty report without long station request")
    require(all(r[0] in panel for r in rows), key + " station outside panel")
    for field, value in (("rows", len(rows)), ("conflicts", conflicts),
                         ("latest", max((r[1] for r in rows), default=None))):
        require(field in info and type(info[field]) is type(value) and info[field] == value,
                f"{key} {field} mismatch")
    return rows, conflicts


def check_observation_sources(db):
    """Historical receipts survive a location hold. They must remain excluded."""
    bad = db.execute("""SELECT e.source_key FROM events e LEFT JOIN raw r ON r.key=e.source_key
                        WHERE e.outcome='ok' AND e.source_key GLOB 'obs/*'
                        AND (r.key IS NULL OR r.fetched_utc>e.at_utc) LIMIT 1""").fetchone()
    if bad:
        raise ValueError(bad[0] + " successful observation event lacks a timely receipt")
    # The original archive format predates station holds and quarantine.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='quarantine'").fetchone():
        return
    held = holds(db)
    for key, reason, info in db.execute("""SELECT source_key, reason, info FROM quarantine
                                          WHERE source_key GLOB 'obs/*'"""):
        if reason.startswith("IdentityConflict ") or json.loads(info).get("held"):
            require(key.split("/")[1] in held, key + " missing station hold")
    for k, detected in db.execute("SELECT station,detected_utc FROM station_holds"):
        require(not db.execute("SELECT 1 FROM located_observation WHERE station=? LIMIT 1",
                               (k,)).fetchone(), k + " held reports available for location analysis")
        require(not db.execute("SELECT 1 FROM raw WHERE key GLOB ? AND fetched_utc>? LIMIT 1",
                               ("obs/" + k + "/*", detected)).fetchone(), k + " receipt after hold")


def replay_observations(db, checked):
    """Check every accepted version, including old corrections and unchanged overlaps."""
    panel = roster(db) if exists(db, "panel") else {}
    check_observation_sources(db)
    counts, previous = Counter(), {}
    for record in db.execute("""SELECT key,fetched_utc,url,compressed,info FROM raw
                                WHERE key GLOB 'obs/*' ORDER BY key"""):
        key = record[0]
        rows, conflicts = observation_receipt(record, panel, previous, checked)
        counts["receipts"] += 1
        counts["conflicts"] += conflicts
        for station, valid, speed, direction, gust in rows:
            values = speed, direction, gust
            # Indexed predecessor lookup bounds memory to one download. Earlier
            # versions have their own checks. A final census catches all extras.
            matches = db.execute("""SELECT source_key,speed_kmh,from_deg,gust_kmh FROM observation
                                    WHERE station=? AND valid_utc=? AND source_key<=?
                                    ORDER BY source_key DESC LIMIT 2""", (station, valid, key)).fetchall()
            current = matches.pop(0) if matches and matches[0][0] == key else None
            if matches and values == matches[0][1:]:
                require(current is None, f"{key} {station} {valid} redundant observation version")
                counts["unchanged"] += 1
                continue
            require(current is not None, f"{key} {station} {valid} missing observation version")
            if values != current[1:]:
                fields = ("speed_kmh", "from_deg", "gust_kmh")
                field = next(name for name, a, b in zip(fields, values, current[1:]) if a != b)
                raise ValueError(f"{key} {station} {valid} {field} differs from receipt")
            counts["revisions" if matches else "first"] += 1
    total = db.execute("SELECT count(*) FROM observation").fetchone()[0]
    require(total == counts["first"] + counts["revisions"], "Unexpected stored observation version")
    return counts


def save_obs(db, k, panel, t):
    prefix = "obs/"+k+"/"
    key = prefix + t.date().isoformat()
    previous = db.execute("SELECT max(fetched_utc) FROM raw WHERE key GLOB ?", (prefix+"*",)).fetchone()[0]
    gap = (t-datetime.fromisoformat(previous)).days if previous else 90
    ids = AIRPORTS if k == "IEM" else [k]
    def reported_age(site):
        last = db.execute("SELECT max(valid_utc) FROM observation WHERE station=?", (site,)).fetchone()[0]
        return (t-datetime.fromisoformat(last)).days if last else 90
    # Recover upstream delays and periodically revisit older observations for corrections.
    age = max(reported_age(site) for site in ids)
    refresh = max(gap, age) >= 6 or t.day == 1
    hold = holds(db).get(k)
    while True:
        url = observation_url(k, panel, t, gap, refresh)
        data = fetch(url)
        when = now()
        try:
            parsed = parse_metar(data) if k == "IEM" else parse_sivea(data, k, panel[k])
            rows, conflicts = clean(parsed, when)
            if k == "IEM":
                require(rows, "No airport data")
        except Exception as exc:
            log_rejection(db, key, data, url, stamp(when), exc)
            if hold and isinstance(exc, IdentityConflict):
                return "held"
            raise
        if rows or refresh:
            break
        # A quiet station may have no reports for a week. Check its 90-day file.
        refresh = True
    if hold:
        log_rejection(db, key, data, url, stamp(when), ValueError(hold), held=True)
        return "held"
    with db:
        record(db, key, data, url, when, dict(rows=len(rows), conflicts=conflicts,
               latest=max((r[1] for r in rows), default=None), days_since_fetch=gap if previous else None))
        # Keep changes to overlapping reports as new versions. Raw payloads retain every original field.
        db.execute("CREATE TEMP TABLE IF NOT EXISTS pending (station,valid_utc,speed,dir,gust)")
        db.execute("DELETE FROM pending")
        db.executemany("INSERT INTO pending VALUES (?,?,?,?,?)", rows)
        db.execute("""INSERT INTO observation
            SELECT p.*,? FROM pending p
            LEFT JOIN observation o ON o.station=p.station AND o.valid_utc=p.valid_utc AND
              o.source_key=(SELECT max(source_key) FROM observation WHERE station=p.station AND valid_utc=p.valid_utc)
            WHERE o.source_key IS NULL OR o.speed_kmh IS NOT p.speed OR o.from_deg IS NOT p.dir
            OR o.gust_kmh IS NOT p.gust""", (key,))


def status(db, t, panel):
    results = {}
    for k in panel:
        last = db.execute("""SELECT valid_utc FROM observation WHERE station=?
            ORDER BY valid_utc DESC LIMIT 1""", (k,)).fetchone()
        readings = db.execute("""SELECT valid_utc, speed_kmh FROM latest_observation
            WHERE station=? AND valid_utc BETWEEN ? AND ?""", (k, stamp(t-timedelta(hours=48)), stamp(t))).fetchall()
        valid = [(v,x) for v,x in readings if x is not None]
        if not valid or max(v for v,x in valid) < stamp(t-timedelta(hours=24)):
            flag = "no_recent_speed"
        elif max(x for v,x in valid) == 0:
            flag = "all_zero"
        else:
            flag = "recent"
        results[k] = dict(last_report=last[0] if last else None, speed_samples_48h=len(valid), status=flag)
    return results


def collect(db, folder):
    t = now()
    run_id = start_run(db, stamp(t))
    try:
        return collect_due(db, folder, t, run_id)
    except Exception as exc:
        finish_run(db, run_id, stamp(now()), "aborted", {"error": type(exc).__name__})
        raise


def collect_due(db, folder, t, run_id):
    errors = {}
    def attempt(key, job):
        try:
            outcome = job() or "ok"
            msg = outcome
        except Exception as e:
            outcome = "error"
            msg = describe(e)
            errors[key] = msg
        with db:
            db.execute("INSERT INTO events VALUES (?,?,?,?)", (stamp(now()),key,outcome,msg))
        print(key, msg, flush=True)

    setup(db)
    panel = roster(db)
    with db:
        # The same Los Cabos report history was served at two distinct locations.
        # This also covers archives created before rejected responses were kept.
        if "CABOS" in panel:
            record_hold(db, "CABOS", "2026-12-15T00:19:30",
                        "Conflicting Los Cabos locations. Require independent siting evidence.")
        db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT)")
        first = due_cycles(t, None, set())[0][-1]
        db.execute("INSERT OR IGNORE INTO settings VALUES ('first',?)", (stamp(first),))
    first = datetime.fromisoformat(db.execute("SELECT value FROM settings WHERE key='first'").fetchone()[0])
    todo, remaining = forecast_queue(db, t, first)
    for init in todo:
        attempt("ifs/"+stamp(init), lambda: save_run(db, init, panel))
    held_sources = []
    for k, key, handled in observation_queue(db, t, panel):
        if not handled:
            attempt(key, lambda: save_obs(db, k, panel, t))
        if k in holds(db):
            held_sources.append(key)
    health = status(db, now(), panel)
    blocked = holds(db)
    for k in blocked.keys() & health.keys():
        health[k]["status"] = "identity_hold"
    flags = {k:s["status"] for k,s in health.items() if s["status"] != "recent"}
    clocks = report_clock.snapshot(db, CORE, panel, blocked, now())
    runs = db.execute("SELECT count(*),max(key) FROM raw WHERE key LIKE 'ifs/%'").fetchone()
    latest = runs[1][4:] if runs[1] else None
    report = dict(run_id=run_id, started_utc=stamp(t), finished_utc=stamp(now()), cycles=runs[0], latest=latest,
                  panel_size=len(panel), recent=len(health)-len(flags),
                  core_flags=sorted(set(flags).intersection(CORE)),
                  core_report_advisories=report_clock.advisories(clocks),
                  identity_holds=blocked, held_sources=held_sources,
                  added=len(todo)-sum(k.startswith("ifs/") for k in errors),
                  forecast_backlog=remaining+sum(k.startswith("ifs/") for k in errors),
                  errors=errors, flags=flags, stations=health)
    tmp = folder/"status.tmp"
    tmp.write_text(json.dumps(report, indent=2), encoding="utf-8")
    tmp.replace(folder/"status.json")
    failed = bool(errors or report["core_flags"] or remaining)
    finish_run(db, run_id, report["finished_utc"], "incomplete" if failed else
               "held" if blocked else "ok", report)
    print(json.dumps({k:v for k,v in report.items() if k != "stations"}))
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=HOME)
    parser.add_argument("--verify", action="store_true",
                        help="Check downloads, forecast values and observation history offline, read-only")
    args = parser.parse_args()
    if args.verify:
        require((args.folder / "wind.sqlite3").is_file(), "No archive")
    connection = (sqlite3.connect((args.folder.resolve() / "wind.sqlite3").as_uri()+"?mode=ro", uri=True)
                  if args.verify else connect(args.folder))
    try:
        if args.verify:
            connection.execute("BEGIN")
            (issues, rows), obs = verify_archive(connection)
            print(f"Archive integrity verified. Matched {rows} forecast rows to {issues} accepted issues.")
            print(f"Checked {obs['receipts']} observation downloads. Matched {obs['first']} first reports "
                  f"and {obs['revisions']} revisions. Verified {obs['unchanged']} unchanged repeats "
                  f"and {obs['conflicts']} excluded conflicts.")
        else:
            raise SystemExit(collect(connection, args.folder))
    finally:
        connection.close()
