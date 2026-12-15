"""Read a private Baja station archive offline. Run python research/inspect_archive.py."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import sys

HOME = Path(__file__).resolve().parents[1] / "data" / "archive"

# One row per model run. A forecast retrieved after its target cannot count.
CYCLES = """
SELECT f.init_utc, r.fetched_utc, substr(r.sha256,1,12) AS digest,
       count(*) AS slots, count(f.speed_kmh) AS speeds,
       sum(f.speed_kmh IS NOT NULL AND f.valid_utc > r.fetched_utc) AS future
FROM forecast f JOIN raw r ON r.key=f.source_key
GROUP BY f.init_utc, f.source_key ORDER BY f.init_utc DESC
"""

# Reduce each side to one row per station and hour BEFORE joining. The number
# of forecasts for that hour is still useful, so keep it as a weight.
COVERAGE = """
WITH targets AS (
    SELECT f.station, f.valid_utc, count(*) AS issues
    FROM forecast f JOIN raw r ON r.key=f.source_key
    WHERE f.speed_kmh IS NOT NULL AND f.valid_utc > r.fetched_utc
    GROUP BY f.station, f.valid_utc
), first_seen AS (
    SELECT o.station, o.valid_utc, min(r.fetched_utc) AS first_receipt
    FROM observation o JOIN raw r ON o.source_key=r.key
    WHERE o.valid_utc BETWEEN ? AND ? AND substr(o.valid_utc,15,2)='00'
    GROUP BY o.station, o.valid_utc
), reports AS (
    SELECT station, substr(valid_utc,1,13)||':00:00' AS hour_utc,
           count(*) AS samples,
           count(CASE WHEN first_receipt>=valid_utc THEN speed_kmh END) AS speeds
    FROM latest_observation JOIN first_seen USING(station,valid_utc)
    GROUP BY station, hour_utc
)
SELECT t.station, sum(issues) AS forecasts, count(*) AS hours,
       count(CASE WHEN t.valid_utc<=? THEN 1 END) AS elapsed,
       sum(CASE WHEN samples=1 AND speeds=1 THEN issues ELSE 0 END) AS matches,
       count(CASE WHEN samples=1 AND speeds=1 THEN 1 END) AS matched_hours,
       count(CASE WHEN samples>1 THEN 1 END) AS ambiguous_hours
FROM targets t LEFT JOIN reports o ON o.station=t.station AND o.hour_utc=t.valid_utc
GROUP BY t.station
"""


def station_flags(db, panel, as_of):
    """Mirror the collector's two recency checks at the last stored receipt."""
    def hours_ago(n):
        return (datetime.fromisoformat(as_of) - timedelta(hours=n)).isoformat()

    flags = dict.fromkeys(panel, "no_recent_speed")
    for station, last, peak in db.execute("""
            SELECT station, max(valid_utc), max(speed_kmh) FROM latest_observation
            WHERE speed_kmh IS NOT NULL AND valid_utc BETWEEN ? AND ?
            GROUP BY station""", (hours_ago(48), as_of)):
        if last >= hours_ago(24):
            flags[station] = "all_zero" if peak == 0 else "recent"
    # Older archives have no hold table. An identity hold supersedes recency.
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='station_holds'").fetchone():
        for station, in db.execute("SELECT station FROM station_holds"):
            flags[station] = "identity_hold"
    return flags


def inspect(folder=HOME):
    path = (Path(folder) / "wind.sqlite3").resolve()
    if not path.is_file():
        raise FileNotFoundError(f"No station archive at {path}")
    # Never initialize a missing database. Use one consistent read transaction.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        panel = db.execute("SELECT info FROM raw WHERE key='panel'").fetchone()
        cycles = [dict(row) for row in db.execute(CYCLES)]
        as_of, last_obs = db.execute("""
            SELECT max(fetched_utc), max(CASE WHEN key LIKE 'obs/%' THEN fetched_utc END)
            FROM raw""").fetchone()
        flags = station_flags(db, json.loads(panel[0]), as_of) if panel else {}
        run = None
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='collection_runs'").fetchone():
            latest = db.execute("""SELECT id,started_utc,finished_utc,outcome,report
                                   FROM collection_runs ORDER BY id DESC LIMIT 1""").fetchone()
            if latest:
                run = dict(latest)
                run["report"] = json.loads(run["report"] or "{}")
        if not run and (not panel or not cycles):
            raise ValueError("Archive needs a station panel and at least one forecast cycle")
        first = min((row["fetched_utc"] for row in cycles), default=as_of)
        totals = {"all": Counter(), "screened": Counter()}
        for row in db.execute(COVERAGE, (first, as_of, as_of)):
            values = dict(row)
            station = values.pop("station")
            totals["all"].update(values)
            if flags[station] == "recent":
                totals["screened"].update(values)
    return dict(as_of=as_of, last_obs=last_obs, cycles=cycles, flags=flags, run=run, **totals)


def show(data):
    cycles, counts = data["cycles"], Counter(data["flags"].values())
    print("All times UTC. Latest accepted receipt", data["as_of"] or "none")
    print("Latest accepted observation download", data["last_obs"] or "unknown")
    run = data["run"]
    if run:
        print("Latest collection attempt", run["id"], run["started_utc"], run["outcome"],
              "finished", run["finished_utc"] or "unknown")
        report = run["report"]
        print("Outstanding forecast cycles", report.get("forecast_backlog","unknown"))
        for source, reason in report.get("errors", {}).items():
            print(source, reason)
        if "error" in report:
            print("Collection aborted", report["error"])
        for station, reason in report.get("identity_holds", {}).items():
            print("Location excluded", station, reason)
    if not cycles:
        print("No accepted forecast cycles yet. Coverage unavailable.")
        return
    print(f"{len(cycles)} cycles. Showing up to eight latest. Speeds exclude nulls.")
    print("Initialization       Retrieved            Raw SHA-256   Slots  Speeds  Future")
    for row in cycles[:8]:
        print("{init_utc}  {fetched_utc}  {digest}  {slots:5}  {speeds:6}  {future:6}".format(**row))
    print("Future means the target hour starts strictly after forecast retrieval.")
    print(f"Station screen at last receipt   {counts['recent']} recent   {counts['identity_hold']} held   "
          f"{counts['no_recent_speed']} without speed in 24 h   {counts['all_zero']} all zero in 48 h")
    for label in ("identity_hold", "no_recent_speed", "all_zero"):
        names = sorted(k for k, flag in data["flags"].items() if flag == label)
        if names:
            print(label, ", ".join(names))
    print("All cycles, all UTC hours. Screened includes only stations marked recent above.")
    print("A station identity hold excludes that ID for all dates from the screened counts.")
    for label in ("all", "screened"):
        c = data[label]
        print(f"{label:8}  {c['matches']}/{c['forecasts']} future forecast speeds matched   "
              f"{c['matched_hours']}/{c['hours']} distinct station hours matched")
        print(f"          {c['elapsed']} station hours reached by last receipt   "
              f"{c['hours']-c['elapsed']} still ahead   {c['ambiguous_hours']} ambiguous")
    print("Match one valid speed report in minute 00, including seconds. Use the latest revision.")
    print("Exclude timestamps later than their first receipt, even if a revision arrived later.")
    print("Multiple reports in that minute are ambiguous. Off-hour airport reports do not match.")
    print("Unmatched hours can be pending or missing. Overlapping runs reuse observations.")
    print("This snapshot measures coverage only. Current flags cannot select historical training data.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=HOME, help="Folder containing wind.sqlite3")
    try:
        show(inspect(parser.parse_args().folder))
    except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
        print("Station archive unavailable.", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
