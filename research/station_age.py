"""Replay report ages for a fixed offline layer. Only publish counts by date."""
import argparse
from contextlib import closing
import csv
from datetime import datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
import sqlite3

from collect import holds, require, roster
from evaluate import distance
from station_context import last_speed
import weekly

PANEL = "c142e73d3ab1a477773e4481d79343596581a5b2765471fae3b83ce791b3242c"
TABLE = Path(__file__).parent / "summary" / "station_age.csv"
OPEN = datetime(2026, 12, 15, 19)
DAY = timedelta(days=1)
OFFSETS = (0, 2, 4, 6)


def snapshot(db, opening, panel, blocked):
    """Use the last completed same-day check by 19 UTC, even on an incomplete run."""
    row = db.execute("""
        SELECT id, started_utc, finished_utc, outcome, report FROM collection_runs
        WHERE finished_utc BETWEEN ? AND ?
        ORDER BY finished_utc DESC, id DESC LIMIT 1
    """, (opening.replace(hour=0).isoformat(), opening.isoformat())).fetchone()
    if not row:
        return None
    key, start, end, status, raw = row
    record = json.loads(raw)
    checked = datetime.fromisoformat(end)
    require((record["run_id"], record["started_utc"], record["finished_utc"]) == (key, start, end)
            and status in ("incomplete", "ok", "held") and datetime.fromisoformat(start) <= checked <= opening
            and end == checked.isoformat() and set(record["stations"]) == set(panel)
            and set(record["identity_holds"]) == blocked, "Unexpected collection metadata")
    reports = {}
    for k, station in panel.items():
        if k in blocked or record["stations"][k]["status"] != "recent":
            continue
        report = last_speed(db, k, station, checked)
        if report:
            reports[k] = datetime.fromisoformat(report["report_utc"].removesuffix("Z"))
    return checked, reports


def counts(opening, layer, sites, panel):
    if layer is None:
        return [opening.date(), ""] + [""] * (3 + 2 * len(OFFSETS))
    checked, reports = layer
    require(checked <= opening and all(checked-DAY <= t <= checked for t in reports.values()),
            "Report outside snapshot")
    points = {k: (panel[k]["lat"], panel[k]["lon"]) for k in reports}
    pins = [(s["lat"], s["lon"]) for s in sites]
    keys = [min(points, key=lambda k: (distance(pin, points[k]), k)) for pin in pins] if points else []
    used = set(keys)
    result = [opening.date(), checked.time(), len(points), len(used), len(keys)]
    for offset in OFFSETS:
        # Keep the original assignment, including when a farther station is newer.
        cutoff = opening + timedelta(hours=offset) - DAY
        archived = {k for k in used if reports[k] <= cutoff}
        result.extend([len(archived), sum(k in archived for k in keys)])
    return result


def replay(folder):
    sites = weekly.profile(folder)["sites"]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["date_utc", "checked_utc", "layer_stations", "used_stations", "camp_pins"] +
                    [f"archived_{unit}_{h}h" for h in OFFSETS for unit in ("stations", "pins")])
    uri = (folder.parent / "archive" / "wind.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        panel, blocked = roster(db), set(holds(db))
        fingerprint = {k: [s["lat"], s["lon"], s["agency"]] for k, s in panel.items()}
        require(hashlib.sha256(weekly.encode(fingerprint)).hexdigest() == PANEL, "Station roster changed")
        for i in range(17):
            opening = OPEN + DAY*i
            writer.writerow(counts(opening, snapshot(db, opening, panel, blocked), sites, panel))
    return out.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    table = replay(weekly.history.ROOT)
    if args.verify:
        require(table == TABLE.read_text(encoding="utf8"), "Report age replay changed")
        print("Verified all 17 dates, including missing checks.")
    else:
        print(table, end="")
