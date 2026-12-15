"""Read-only atlas context from one completed station collection snapshot."""
from contextlib import closing
from datetime import datetime, timedelta
import gzip
from hashlib import sha256
import json
import sqlite3
import sys
import zlib

import collect
from collect import require, stamp

BAD_DATA = (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError,
            sqlite3.Error, OSError, EOFError, zlib.error)


def last_speed(db, key, station, checked):
    """Keep only timestamps. Resolve corrections before testing for a usable speed."""
    start = stamp(checked - timedelta(hours=48))
    rows = db.execute("""
        SELECT o.valid_utc, o.speed_kmh, o.source_key, r.fetched_utc
        FROM observation AS o JOIN raw AS r ON r.key=o.source_key
        WHERE o.station=? AND o.valid_utc BETWEEN ? AND ? AND r.fetched_utc<=?
        ORDER BY o.valid_utc DESC, r.fetched_utc DESC, o.source_key DESC
    """, (key, start, stamp(checked), stamp(checked)))
    source = "IEM" if station["agency"] == "IEM" else key
    latest = {}
    for valid, value, raw_key, receipt in rows:
        if not raw_key.startswith("obs/"+source+"/"):
            return None
        t, fetched = datetime.fromisoformat(valid), datetime.fromisoformat(receipt)
        if valid != stamp(t) or receipt != stamp(fetched) or t > fetched:
            return None
        if t in latest:
            if latest[t][0] == fetched and latest[t][1] != value:
                return None
            continue
        latest[t] = fetched, value
    usable = [(t, f, v) for t, (f, v) in latest.items() if v is not None and 0 <= v <= 150]
    if not usable or not any(v > 0 for _, _, v in usable):
        return None
    t, fetched, _ = usable[0]
    if checked-t > timedelta(hours=24):
        return None
    return dict(report_utc=stamp(t)+"Z", receipt_utc=stamp(fetched)+"Z")


def points(db, panel, init, checked):
    """Only compare land points from the same initialization as the campsite issue."""
    if not init:
        return {}
    t = datetime.fromisoformat(init.removesuffix("Z"))
    require(init == stamp(t)+"Z" and t.hour in (0, 12) and t == collect.latest_eligible(t+collect.SIX),
            "Unexpected atlas issue")
    receipt = db.execute("SELECT url,fetched_utc,sha256,compressed,info FROM raw WHERE key=?",
                         ("ifs/"+stamp(t),)).fetchone()
    if not receipt:
        return {}
    url, when, digest, packed, info = receipt
    raw = gzip.decompress(packed)
    require(sha256(raw).hexdigest() == digest and url == collect.forecast_url(t, panel)
            and t+collect.SIX <= datetime.fromisoformat(when) <= checked
            and json.loads(info)["stations"] == list(panel), "Inconsistent station issue")
    rows = collect.parse_run(raw, t, panel)
    return {k: [y, x] for _, k, h, _, y, x, *_ in rows if h == 0}


def snapshot(db, init, now):
    run = db.execute("""SELECT id,started_utc,finished_utc,outcome,report
                        FROM collection_runs ORDER BY id DESC LIMIT 1""").fetchone()
    if not run or run[3] not in ("ok", "held", "incomplete"):
        return "", {}
    rid, start, end, _, raw = run
    checked = datetime.fromisoformat(end)
    report = json.loads(raw)
    panel = collect.roster(db)
    require((report["run_id"], report["started_utc"], report["finished_utc"]) == (rid, start, end)
            and datetime.fromisoformat(start) <= checked <= now and stamp(checked) == end
            and set(report["stations"]) == set(panel), "Station check does not match collection")
    blocked = set(collect.holds(db)) | set(report["identity_holds"])
    try:
        cells = points(db, panel, init, checked)
    except BAD_DATA:
        print("Station forecast points unavailable for this issue.", file=sys.stderr)
        cells = {}
    selected = {}
    for k, s in panel.items():
        if k in blocked or report["stations"][k]["status"] != "recent":
            continue
        require(22 < s["lat"] < 34 and -120 < s["lon"] < -108 and s["name"], "Invalid station metadata")
        speed = last_speed(db, k, s, checked)
        if not speed:
            continue
        selected[k] = {**s, **speed}
        if k in cells:
            selected[k].update(point=cells[k], init=init)
    return end, selected


def overlay(folder, init=None):
    archive = folder/"wind.sqlite3"
    if not archive.is_file():
        return "", {}
    try:
        with closing(sqlite3.connect(archive.as_uri()+"?mode=ro", uri=True, timeout=2)) as db:
            db.execute("BEGIN")
            return snapshot(db, init, collect.now())
    except BAD_DATA:
        # An optional layer must never prevent a cached forecast from opening.
        print("Station snapshot unavailable. Building without the station layer.", file=sys.stderr)
        return "", {}
