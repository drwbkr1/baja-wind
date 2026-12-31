"""Read a private Baja station archive offline. Run python research/inspect_archive.py."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import sys

import collect
import report_clock
from quality import IncompleteForecast, describe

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


def collection_status(db, panel, latest, run, checked):
    """Plan a read-only check at the current UTC clock, separate from receipt-time coverage."""
    status = dict(checked_utc=collect.stamp(checked), state="unknown")
    tables = {name for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not panel or not {"settings", "events", "station_holds"} <= tables:
        return dict(status, reason="Missing station panel or collection metadata")
    row = db.execute("SELECT value FROM settings WHERE key='first'").fetchone()
    if not row or not row[0]:
        return dict(status, reason="Missing first forecast initialization")
    first = datetime.fromisoformat(row[0])
    last = collect.latest_eligible(checked)
    if first.tzinfo or first > last or first != collect.latest_eligible(first+collect.SIX):
        return dict(status, reason="Check first initialization and UTC clock")
    stamps = [latest]
    if run:
        stamps.extend([run["started_utc"], run["finished_utc"]])
    if any(t and t > status["checked_utc"] for t in stamps):
        return dict(status, reason="Archive contains times beyond the current UTC clock")

    batch, deferred = collect.forecast_queue(db, checked, first)
    daily, held = [], []
    for source, _, handled in collect.observation_queue(db, checked, panel):
        (held if handled else daily).append(source)
    # A run in progress may already have written some or all of its receipts.
    if not run or not run["finished_utc"] or run["outcome"] not in ("ok", "held"):
        state = "review"
    else:
        state = "due" if batch or deferred or daily else "caught_up"
    return dict(status, state=state, batch=[collect.stamp(t) for t in batch],
                deferred=deferred, due=len(batch)+deferred, daily=daily, held=held,
                latest_eligible=collect.stamp(last), next_eligible_utc=collect.stamp(last+2*collect.SIX))


def gap_pattern(info, reason, init):
    """Compact only exact, validated station/field patterns. Keep the full error on ambiguity."""
    stations, missing = info.get("stations"), info.get("missing_required_leads")
    if not isinstance(stations, list) or not isinstance(missing, dict) or not missing:
        return None
    if (not all(isinstance(s, str) for s in stations) or len(set(stations)) != len(stations)
            or not missing.keys() <= set(stations)):
        return None
    horizon = 145 if init.hour in (6,18) else 168
    patterns = Counter()
    for fields in missing.values():
        if not isinstance(fields, dict) or not fields or not fields.keys() <= set(collect.FIELDS):
            return None
        for name, leads in fields.items():
            if (not isinstance(leads, list) or not leads or
                    any(type(h) is not int or not 0<=h<horizon for h in leads) or
                    sorted(set(leads)) != leads or (name==collect.FIELDS[2] and leads[0]==0)):
                return None
            patterns[name,tuple(leads)] += 1
    if reason != describe(IncompleteForecast(missing)):
        return None
    affected = f"{len(missing)} of {len(stations)} stations"
    # A common missing suffix is consistent with a partial publication, but cannot prove its cause.
    first = min(leads[0] for field,leads in patterns)
    tail = tuple(range(first,horizon))
    if all(patterns[field,tail]==len(stations) for field in collect.FIELDS):
        return (f"{affected} missing speed, direction and gusts at leads "
                f"{first}-{horizon-1} ({len(tail)} hours each)")
    return (f"{affected} affected, {len(patterns)} field and lead patterns. "
            "See the full report for station details.")


def partial_issues(db, checked, panel):
    """Last three distinct issues with rejected fields, including any later accepted receipt."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='quarantine'").fetchone():
        return []
    records = db.execute("""
        WITH issues AS (
            SELECT source_key, count(*) AS attempts, min(fetched_utc) AS first_seen, max(id) AS last_id
            FROM quarantine WHERE source_key LIKE 'ifs/%' AND reason LIKE 'IncompleteForecast %'
            GROUP BY source_key ORDER BY last_id DESC LIMIT 3
        )
        SELECT i.source_key, i.attempts, i.first_seen, q.fetched_utc, q.reason, q.info, r.fetched_utc
        FROM issues i JOIN quarantine q ON q.id=i.last_id
        LEFT JOIN raw r ON r.key=i.source_key ORDER BY i.last_id DESC""")
    result = []
    for key, attempts, first, last, reason, raw, accepted in records:
        init = datetime.fromisoformat(key[4:])
        times = [init, datetime.fromisoformat(first), datetime.fromisoformat(last)]
        if accepted:
            times.append(datetime.fromisoformat(accepted))
        times.append(checked)
        if (any(t.tzinfo for t in times) or times!=sorted(times) or
                init!=collect.latest_eligible(init+collect.SIX)):
            raise ValueError("Inconsistent incomplete forecast clock for "+key)
        info = json.loads(raw)
        pattern = None
        if isinstance(info,dict) and info.get("stations")==list(panel):
            pattern = gap_pattern(info, reason, init)
        result.append(dict(key=key, attempts=attempts, first=first, last=last, accepted=accepted,
                           pattern=pattern, reason=reason))
    return result


def current_speed_times(db, core, panel, held, checked):
    """Return timestamps only. Do not confuse age now with delay when downloaded."""
    start = collect.stamp(checked-timedelta(hours=24))
    return {key:db.execute("""SELECT max(valid_utc) FROM latest_observation
            WHERE station=? AND valid_utc BETWEEN ? AND ? AND speed_kmh IS NOT NULL""",
            (key,start,collect.stamp(checked))).fetchone()[0] for key in sorted(set(core)&set(panel)-set(held))}


def inspect(folder=HOME, *, check_only=False):
    path = (Path(folder) / "wind.sqlite3").resolve()
    if not path.is_file():
        raise FileNotFoundError(f"No station archive at {path}")
    # Never initialize a missing database. Use one consistent read transaction.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        row = db.execute("SELECT info FROM raw WHERE key='panel'").fetchone()
        checked = collect.now()
        panel = json.loads(row[0]) if row else {}
        as_of, last_obs = db.execute("""
            SELECT max(fetched_utc), max(CASE WHEN key LIKE 'obs/%' THEN fetched_utc END)
            FROM raw""").fetchone()
        run = None
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='collection_runs'").fetchone():
            latest = db.execute("""SELECT id,started_utc,finished_utc,outcome,report
                                   FROM collection_runs ORDER BY id DESC LIMIT 1""").fetchone()
            if latest:
                run = dict(latest)
                run["report"] = json.loads(run["report"] or "{}")
        status = collection_status(db, panel, as_of, run, checked)
        summary = dict(as_of=as_of, last_obs=last_obs, run=run, collection=status,
                       partial=partial_issues(db,checked,panel))
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='station_holds'").fetchone():
            held = collect.holds(db)
            summary["clocks"] = report_clock.snapshot(db,collect.CORE,panel,held,checked)
            if status["state"]!="unknown" and db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='latest_observation'").fetchone():
                summary["current_speeds"] = current_speed_times(db,collect.CORE,panel,held,checked)
        if check_only:
            return summary
        cycles = [dict(row) for row in db.execute(CYCLES)]
        flags = station_flags(db, panel, as_of) if panel else {}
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
    return dict(summary, cycles=cycles, flags=flags, **totals)


def show_collection(data, *, full=False):
    current = data["collection"]
    print("All times UTC. Collection checked", current["checked_utc"])
    if current["state"] == "unknown":
        print("Current work unknown.", current["reason"])
    else:
        print("Forecast cycles due now", current["due"], "through", current["latest_eligible"])
        if current["batch"]:
            print("Next batch in request order", ", ".join(current["batch"]))
        if current["deferred"]:
            print("Additional cycles after this batch", current["deferred"])
        print("Next forecast becomes eligible", current["next_eligible_utc"])
        print("Daily observation requests due now", len(current["daily"]))
        if current["daily"]:
            print("Pending sources", ", ".join(current["daily"]))
        if current["held"]:
            print("Held today and excluded from daily requests", ", ".join(current["held"]))
    print("Latest accepted receipt", data["as_of"] or "none")
    print("Latest accepted observation download", data["last_obs"] or "unknown")
    for line in report_clock.lines(data.get("clocks")):
        print(line)
    speeds = data.get("current_speeds")
    if speeds:
        missing = [key for key,t in speeds.items() if t is None]
        print(f"Core speed timestamps now | {len(speeds)-len(missing)} of {len(speeds)} within 24 h")
        if missing:
            print("  No speed in the last 24 h in this archive |",", ".join(missing))
    summarized = set()
    for issue in data.get("partial", []):
        print("IFS",issue["key"][4:],"incomplete responses",issue["attempts"],
              "first",issue["first"],"last",issue["last"])
        print("  Latest gap |",issue["pattern"] or issue["reason"])
        if full and issue["pattern"]:
            print(" ",issue["reason"])
        if issue["accepted"]:
            print("  Accepted on retry at",issue["accepted"])
        else:
            print("  No accepted receipt for this issue.")
        summarized.add((issue["key"],issue["reason"]))
    run = data["run"]
    if run:
        print("Latest collection attempt", run["id"], run["started_utc"], run["outcome"],
              "finished", run["finished_utc"] or "unknown")
        report = run["report"]
        print("Forecast backlog at that attempt", report.get("forecast_backlog","unknown"))
        if report.get("core_flags"):
            print("Core station flags", ", ".join(report["core_flags"]), "(at that attempt)")
        for source, reason in report.get("errors", {}).items():
            if (source,reason) not in summarized:
                print(source, reason)
        if "error" in report:
            print("Collection aborted", report["error"])
        for station, reason in report.get("identity_holds", {}).items():
            print("Location excluded", station, reason)
    if run and not run["finished_utc"]:
        print("No finish recorded. Check the collector process before retrying.")
    elif current["state"] == "review":
        print("Review the latest attempt. No successful finish confirmed.")
    elif current["state"] == "due":
        print("Collection due. Check for an active collector before starting a manual recovery.")


def show(data):
    show_collection(data, full=True)
    cycles, counts = data["cycles"], Counter(data["flags"].values())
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=HOME, help="Folder containing wind.sqlite3")
    parser.add_argument("--check", action="store_true",
                        help="Show only collection status. Exit 2 for pending work or a run needing review.")
    args = parser.parse_args(argv)
    try:
        data = inspect(args.folder, check_only=args.check)
        if args.check:
            show_collection(data)
            return {"caught_up": 0, "unknown": 1, "due": 2, "review": 2}[data["collection"]["state"]]
        show(data)
    except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
        print("Station archive unavailable.", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
