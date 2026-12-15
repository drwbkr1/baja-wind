"""Preregistered station benchmark v1. Inventory is read-only and never reads outcomes."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta
import gzip
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sqlite3
import sys

import collect
from evaluate import distance, KMH

ROOT = Path(__file__).resolve().parents[1]
FIRST = datetime(2026, 12, 21)
WEEK = timedelta(days=7)
FIT_LOCK = FIRST + 5 * WEEK
SCORE_LOCK = FIRST + 10 * WEEK
SECTORS = {"PLAYASROSARITO":"north", "SANQUINTIN":"north", "SAN_FELIPE":"north",
           "CABOPULMO":"south", "TODOSSANTOS_EMA":"south", "LA_PAZ":"south"}
STATIONS = "20ff526c42d2962beef962cb91182e8ace15e3d88dee364a33bb1483227ecf78"
CELLS = "d1cbcb6ae175e1f314935115f4d53122f06f3d15ac5fdb694aa0b0d1aa02fb9a"


def digest(points):
    return hashlib.sha256(json.dumps(points, sort_keys=True).encode()).hexdigest()


def locations(db):
    panel = collect.roster(db)
    xy = {k:(panel[k]["lat"],panel[k]["lon"]) for k in SECTORS}
    if digest(xy) != STATIONS:
        raise ValueError("Station coordinates differ from the frozen protocol")
    return xy


def pairs(xy):
    result = []
    for a,b in combinations(sorted(SECTORS), 2):
        km = distance(xy[a],xy[b])
        if km <= 200:
            result.append((a,b,km))
    return result


def calendar():
    for week in range(9):
        phase = "fit" if week < 4 else "embargo" if week == 4 else "test"
        yield FIRST + week * WEEK, phase


def inventory(db, now):
    """Keep missed slots. No reclassification of a recovered late run as on time."""
    rows = []
    for init, phase in calendar():
        cutoff = init + timedelta(hours=12)
        key = "ifs/"+collect.stamp(init)
        row = dict(init=collect.stamp(init), phase=phase, deadline=collect.stamp(cutoff))
        rows.append(row)
        if phase == "embargo":
            row["status"] = "excluded"
            continue
        saved = db.execute("SELECT fetched_utc,sha256 FROM raw WHERE key=?", (key,)).fetchone()
        if saved is None:
            row["status"] = "pending" if now < cutoff else "missing"
            continue
        fetched = datetime.fromisoformat(saved[0])
        row.update(receipt=saved[0], sha256=saved[1])
        if fetched < init or fetched > now:
            row["status"] = "clock_error"
        elif fetched >= cutoff:
            row["status"] = "late"
        else:
            cells = db.execute("""SELECT DISTINCT station,cell_lat,cell_lon FROM forecast
                            WHERE init_utc=? AND source_key=?""", (row["init"],key))
            stamps = [(k,(lat,lon)) for k,lat,lon in cells if k in SECTORS]
            row["status"] = ("eligible" if len(stamps)==len(SECTORS)
                             and digest(dict(stamps))==CELLS else "grid_change")
    return rows


def check_forecasts(db, schedule):
    """Match every eligible forecast value and target time to its original response."""
    panel = collect.roster(db)
    for issue in schedule:
        if issue["status"] != "eligible":
            continue
        key = "ifs/"+issue["init"]
        packed, = db.execute("SELECT compressed FROM raw WHERE key=?", (key,)).fetchone()
        init = datetime.fromisoformat(issue["init"])
        expected = collect.parse_run(gzip.decompress(packed), init, panel)
        stored = db.execute("""SELECT init_utc,station,lead_h,valid_utc,cell_lat,cell_lon,
                                    speed_kmh,from_deg,gust_kmh
                             FROM forecast WHERE source_key=? ORDER BY station,lead_h""", (key,))
        if sorted(expected) != list(stored):
            raise ValueError("Forecast does not match archived response for "+key)


def load_reports(db, labels, start, end, cutoff):
    """Rebuild a temporary speed table directly from the accepted SIVEA files.

    Operational storage compresses repeated values and omits conflicting rows.
    Keep both here so that the last receipt, including an ambiguous one, wins.
    """
    labels.executescript("""
        CREATE TABLE raw(key TEXT PRIMARY KEY, fetched_utc TEXT);
        CREATE TABLE observation(station TEXT, valid_utc TEXT, speed_kmh REAL, source_key TEXT);
        CREATE INDEX reports ON observation(station,valid_utc);
        CREATE TABLE station_holds(station TEXT PRIMARY KEY);
    """)
    held = collect.holds(db)
    labels.executemany("INSERT INTO station_holds VALUES (?)", [(k,) for k in held])
    panel = collect.roster(db)
    lo, hi = collect.stamp(start), collect.stamp(end)
    receipts = []
    for k in SECTORS:
        if k in held:
            continue
        files = db.execute("""SELECT key,fetched_utc,sha256,compressed FROM raw
               WHERE key GLOB ? AND fetched_utc>=? AND fetched_utc<? ORDER BY key""",
               ("obs/"+k+"/*", collect.stamp(start-timedelta(minutes=15)), collect.stamp(cutoff)))
        for key, fetched, digest, packed in files:
            reports = collect.parse_sivea(gzip.decompress(packed),k,panel[k])
            labels.execute("INSERT INTO raw VALUES (?,?)", (key,fetched))
            labels.executemany("INSERT INTO observation VALUES (?,?,?,?)",
                ((k,t,speed,key) for _,t,speed,_,_ in reports
                 if lo <= t < hi and t[14:16]=="00"))
            receipts.append((key,fetched,digest))
    return receipts


def phase_rows(db, labels_db, schedule, phase):
    from asof import observations
    cutoff = FIT_LOCK if phase == "fit" else SCORE_LOCK
    result = []
    for issue in schedule:
        if issue["phase"] != phase:
            continue
        init = datetime.fromisoformat(issue["init"])
        for station in SECTORS:
            forecast, labels = {}, {}
            if issue["status"] == "eligible":
                forecast = dict(db.execute("""SELECT valid_utc,speed_kmh FROM forecast
                     WHERE init_utc=? AND station=? AND source_key=?""",
                     (issue["init"],station,"ifs/"+issue["init"])))
                labels = observations(labels_db, station, init, init+WEEK, cutoff)
            for day in range(7):
                for hour in range(16,24):
                    valid = init + timedelta(days=day,hours=hour)
                    speed = forecast.get(collect.stamp(valid))
                    observed,reason = labels.get(valid, (None,"issue_"+issue["status"]))
                    result.append(dict(station=station,init=init,valid=valid,
                                       speed=None if speed is None else speed/KMH,
                                       observed=observed,observation_status=reason))
    return result


def transfer(results):
    """Compare spatial predictions without requiring any prior target observations.

    Each sector uses only the other sector's earlier observations. Keep separate
    counts by issue to show how much the result depends on a single weather week.
    """
    from statistics import mean
    methods = ("raw","sector_hour")
    summary = {}
    for sector in ("north","south"):
        hour_rows = [r for r in results["hours"] if SECTORS[r["station"]]==sector
                     and r["observed"] is not None and all(r["predicted"][m] is not None for m in methods)]
        decisions = [r for r in results["decisions"] if SECTORS[r["a"]]==sector
                     and all(r["outcome"][m] for m in methods)]
        def stats(rows, pairs):
            return dict(hours=len(rows), comparisons=len(pairs), methods={
                m:dict(mae_mph=mean(abs(r["predicted"][m]-r["observed"]) for r in rows) if rows else None,
                       counts=dict(Counter(r["outcome"][m] for r in pairs))) for m in methods})
        summary[sector] = stats(hour_rows, decisions)
        summary[sector]["issues"] = {
            init:stats([r for r in hour_rows if r["init"]==init], [r for r in decisions if r["init"]==init])
            for init in sorted({r["init"] for r in results["hours"]})}
    return summary


def reversals(results):
    """How often did a weather forecast overturn the usual ordering correctly?"""
    counts = Counter()
    for row in results["decisions"]:
        usual, raw = row["outcome"]["station_hour"], row["outcome"]["raw"]
        if not usual or not raw:
            continue
        if usual not in ("correct","reversed"):
            counts["usual_or_observed_tie"] += 1
        elif usual == "reversed":
            counts["reversals"] += 1
            counts["detected"] += raw == "correct"
        else:
            counts["usual_order"] += 1
            counts["false_reversals"] += raw == "reversed"
    return dict(counts)


def replay_pilot(folder):
    """Development check on already inspected October and November data only."""
    from benchmark import evaluate
    import evaluate as pilot
    pilot.verify(folder)
    # Read the local catalog directly. A missing archive must never start a download.
    catalog = json.loads((folder/"network.json").read_bytes())
    meta = {s["estacion_m"].strip():s for s in catalog if s["estacion_m"].strip() in SECTORS}
    xy = {k:(float(s["latitud"]),float(s["longitud"])) for k,s in meta.items()}
    forecasts,grids = pilot.forecasts(folder)
    if digest(xy) != STATIONS or digest({k:grids[k] for k in SECTORS}) != CELLS:
        raise ValueError("Pilot geography differs from the benchmark")
    train, test = [], []
    for station in SECTORS:
        obs = pilot.station(folder/(station+".csv"),meta[station])[1]
        for valid in pilot.HOURS:
            init = pilot.START+((valid-pilot.START).days//7)*WEEK
            rows = train if valid < pilot.SPLIT else test
            rows.append(dict(station=station,init=init,valid=valid,
                             speed=forecasts[station].get(valid),observed=obs.get(valid)))
    results = evaluate(train,test,pairs(xy),SECTORS,xy)
    print("Development data only. Eight historical weeks with no embargo.")
    print("Method            MAE mph      Hours    Correct within 200 km    Within 100 km")
    for method, stats in results["speed"].items():
        counts = [results["ranking"][limit][method] for limit in ("200","100")]
        fractions = [str(row["correct"])+"/"+str(row["n"]) for row in counts]
        print(f"{method:16} {stats['mae_mph']:8.3f} {stats['n']:10} {fractions[0]:>24} {fractions[1]:>16}")
    print("Raw IFS versus usual station ordering", reversals(results))
    print("These results describe a few recurring pairs. No camper outcomes were measured.")
    return results


def score(db, schedule, xy, now):
    if now < SCORE_LOCK:
        raise ValueError("Outcome scoring remains sealed until "+collect.stamp(SCORE_LOCK)+" UTC")
    # Refuse to interpret an old offline download as a completed follow-up.
    refreshed = {k: db.execute("""SELECT min(fetched_utc) FROM raw WHERE key GLOB ?
                 AND fetched_utc>=? AND fetched_utc<=?""",
                 ("obs/"+k+"/*",collect.stamp(SCORE_LOCK),collect.stamp(now))).fetchone()[0]
                 for k in SECTORS}
    if not any(refreshed.values()):
        raise ValueError("Refresh the station archive after the score lock")
    from benchmark import evaluate
    collect.verify(db)
    check_forecasts(db,schedule)
    with closing(sqlite3.connect(":memory:")) as labels:
        receipts = load_reports(db,labels,FIRST,SCORE_LOCK-WEEK,SCORE_LOCK)
        train = phase_rows(db,labels,schedule,"fit")
        test = phase_rows(db,labels,schedule,"test")
    # A post-fit hold must never silently reweight a prediction made earlier.
    delayed = [k for k, in db.execute("SELECT station FROM station_holds WHERE detected_utc>=?",
                                     (collect.stamp(FIT_LOCK),)) if k in SECTORS]
    blocked = sorted({SECTORS[k] for k in delayed})
    results = evaluate(train, test, pairs(xy), SECTORS, xy, blocked_donors=blocked)
    files = ["prospective.py","asof.py","benchmark.py","evaluate.py","collect.py","quality.py","protocol.md"]
    fingerprints = {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                    for name in files}
    return dict(protocol="station-v1", scored_utc=collect.stamp(now), schedule=schedule,
                sectors=SECTORS, stations_sha256=STATIONS, cells_sha256=CELLS,
                observation_receipts=receipts, files=fingerprints,
                follow_up_receipts=refreshed, blocked_donor_sectors=blocked,
                fit_lock=collect.stamp(FIT_LOCK), score_lock=collect.stamp(SCORE_LOCK),
                training=train, testing=test, results=results, transfer=transfer(results),
                reversals=reversals(results), identity_holds=collect.holds(db))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--score", action="store_true", help="Write a private result after follow-up closes")
    mode.add_argument("--pilot", action="store_true", help="Replay only the retrospective autumn pilot")
    args = parser.parse_args()
    path = collect.HOME / "wind.sqlite3"
    now = collect.now()
    try:
        if args.pilot:
            replay_pilot(ROOT/"data"/"pilot")
            return 0
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            xy = locations(db)
            schedule = inventory(db,now)
            print("Station study v1. UTC. Forecast receipt must precede 12 UTC on issue day.")
            for row in schedule:
                print(row["init"],row["phase"].ljust(7),row["status"],row.get("receipt",""))
            print(len(pairs(xy)),"pairs within 200 km. Outcome lock", collect.stamp(SCORE_LOCK))
            if not args.score:
                print("Schedule and forecast availability only. No observations were read.")
                return 0
            result = score(db,schedule,xy,now)
        target = ROOT/"data"/"experiments"/"station-v1"
        target.mkdir(parents=True,exist_ok=True)
        dest = target/(now.strftime("%Y%m%dT%H%M%SZ")+".json")
        body = json.dumps(result, default=collect.stamp, ensure_ascii=False, allow_nan=False)
        with dest.open("x",encoding="utf-8") as handle:
            handle.write(body)
        print("Private benchmark report",dest)
        return 0
    except (OSError,sqlite3.Error,ValueError,KeyError) as exc:
        print("Benchmark unavailable.",exc,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
