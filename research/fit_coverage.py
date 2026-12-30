"""Read-only matched-day audit for station-v1 fitting. Never load a test issue or score wind."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from benchmark import HOURS
import collect as c
from collect import require, stamp
from paired_errors import table
import prospective as study
from stability import save

HERE = Path(__file__).resolve().parent
SNAPSHOT = datetime(2026, 12, 30, 12)
SNAPSHOT_DIGEST = "84906055acd264e81eadfd6c44e48e0c26a1bfe4f90e4a29e73145a68dfd9d99"
MINIMUM = 20
FIT = tuple(t for t, phase in study.calendar() if phase == "fit")
OPEN = ("pending_issue", "upcoming", "awaiting")
REASONS = ("matched", *OPEN, "gap", "uncovered", "missing_speed", "ambiguous",
           "early_receipt", "identity_hold", "issue_late", "issue_missing", "issue_grid_change")


def inputs(db, work, cutoff):
    """Allow-list four forecast keys and six station histories in an isolated database."""
    work.executescript(c.SCHEMA + c.AUDIT_SCHEMA)
    held = {k:t for k,t in db.execute("SELECT station, detected_utc FROM station_holds")
            if k in study.SECTORS}
    work.executemany("INSERT INTO station_holds VALUES (?,?, 'held')", held.items())
    receipts = []

    def copy(row):
        key, fetched, url, sha, packed, info = row
        require(hashlib.sha256(gzip.decompress(packed)).hexdigest() == sha, "Source digest mismatch")
        work.execute("INSERT INTO raw VALUES(?,?,?,?,?,?)", row)
        receipts.append(dict(key=key, received=fetched, sha256=sha, metadata=study.digest([url, info])))

    limit = stamp(cutoff)
    sources = "SELECT key,fetched_utc,url,sha256,compressed,info FROM raw "
    for key in ["panel"] + ["ifs/" + stamp(t) for t in FIT]:
        row = db.execute(sources + "WHERE key=? AND fetched_utc<?", (key, limit)).fetchone()
        if row:
            copy(row)
            if key != "panel":
                work.executemany("INSERT INTO forecast VALUES(?,?,?,?,?,?,?,?,?,?)",
                                 db.execute("SELECT * FROM forecast WHERE init_utc=?", (key[4:],)))
    require(c.exists(work, "panel"), "No frozen roster before cutoff")
    xy = study.locations(work)
    c.replay_forecasts(work, cutoff)
    schedule = [r for r in study.inventory(work, cutoff) if r["phase"] == "fit"]
    require(all(r["status"] != "clock_error" for r in schedule), "Forecast clock mismatch")
    panel, spans, previous, anchors = c.roster(work), defaultdict(list), {}, {}
    start = stamp(study.FIRST - timedelta(minutes=15))
    for k in sorted(study.SECTORS.keys() - held.keys()):
        pattern = "obs/" + k + "/*"
        last, = db.execute("SELECT max(fetched_utc) FROM raw WHERE key GLOB ? AND fetched_utc<?",
                           (pattern, start)).fetchone()
        if last:
            previous[k] = datetime.fromisoformat(last)
            anchors[k] = last
        files = db.execute(sources + """WHERE key GLOB ? AND fetched_utc>=? AND fetched_utc<?
                                        ORDER BY key""", (pattern, start, limit))
        for row in files:
            copy(row)
            key, fetched, url, _, packed, info = row
            data, _ = c.observation_receipt((key, fetched, url, packed, info), panel, previous, cutoff)
            times = [t for _, t, *_ in data if t <= fetched]
            if times:
                spans[k].append((min(times), max(times)))
    return xy, held, schedule, receipts, spans, anchors


def classify(row, spans, held, cutoff):
    k, t = row["station"], row["valid"]
    if k in held:
        return "identity_hold"
    status = row["observation_status"]
    if status == "issue_pending":
        return "pending_issue"
    if status.startswith("issue_"):
        return status
    require(row["speed"] is not None, "Missing speed on an eligible run")
    end = t + timedelta(minutes=1)
    if end > cutoff:
        return "upcoming"
    if status == "ok":
        require(row["observed"] is not None, "Empty observation counted as present")
        return "matched"
    if status != "missing":
        return status
    # A later receipt alone cannot distinguish a stalled feed from an internal gap.
    if any(lo < stamp(t) and hi >= stamp(end) for lo, hi in spans):
        return "gap"
    if cutoff < study.FIT_LOCK and not any(hi >= stamp(end) for _, hi in spans):
        return "awaiting"
    return "uncovered"


def summarize(slots):
    """One row per station and clock hour. Keep all 28 dates in every denominator."""
    counts = defaultdict(Counter)
    seen = set()
    for s in slots:
        k, t = s["station"], datetime.fromisoformat(s["valid"])
        require((k, t) not in seen and s["reason"] in REASONS, "Duplicate or unexpected slot")
        seen.add((k, t))
        counts[k, t.hour][s["reason"]] += 1
    expected = {(k, init + timedelta(days=d, hours=h)) for k in study.SECTORS
                for init in FIT for d in range(7) for h in HOURS}
    require(seen == expected, "Missing or unexpected station hour")
    report = []
    for (k, hour), n in sorted(counts.items()):
        matched = n["matched"]
        remaining = sum(n[name] for name in OPEN)
        report.append(dict(station=k, hour_utc=hour, **{name:n[name] for name in REASONS},
                           needed=max(0, MINIMUM - matched), remaining=remaining,
                           margin=matched + remaining - MINIMUM))
    return report


def capacity(rows, pairs, held):
    """Conditional training support only. No test observations or simulated wind values."""
    blocked = {study.SECTORS[k] for k,t in held.items() if datetime.fromisoformat(t) >= study.FIT_LOCK}
    scenarios = [("open_dates_match", 0)]
    if any(r["pending_issue"] for r in rows):
        scenarios.append(("miss_one_pending_issue", 7))
    results = []
    for label, loss in scenarios:
        stations = sorted(k for k in study.SECTORS
                          if min(r["margin"] for r in rows if r["station"] == k) >= loss)
        for radius in (100, 200):
            local = transfer = common = total = 0
            for a, b, km in pairs:
                if km > radius:
                    continue
                total += 1
                excluded = {study.SECTORS[a], study.SECTORS[b]}
                donors = [k for k in stations if study.SECTORS[k] not in excluded]
                own = a in stations and b in stations
                other = a not in held and b not in held and len(donors) >= 2 and not (blocked - excluded)
                local += own
                transfer += other
                common += own and other
            excluded_stations = "|".join(sorted(study.SECTORS.keys() - set(stations)))
            results.append(dict(scenario=label, radius_km=radius, stations=len(stations),
                                excluded_from_fit=excluded_stations, pairs=total,
                                local=local, transfer=transfer, all_methods=common))
    return results


def audit(db, cutoff):
    require(cutoff.tzinfo is None and cutoff.microsecond == 0 and study.FIRST <= cutoff <= study.FIT_LOCK,
            "Use whole UTC seconds from first fitting issue through fit lock")
    with closing(sqlite3.connect(":memory:")) as work, closing(sqlite3.connect(":memory:")) as labels:
        xy, held, schedule, receipts, spans, anchors = inputs(db, work, cutoff)
        # Rebuild from full accepted responses, retaining ties and revisions. Never access
        # the operational observation table, which deliberately compresses duplicates.
        study.load_reports(work, labels, study.FIRST, FIT[-1] + study.WEEK, cutoff)
        train = study.phase_rows(work, labels, schedule, "fit")
        slots = [dict(station=r["station"], valid=stamp(r["valid"]),
                      reason=classify(r, spans[r["station"]], held, cutoff)) for r in train]
    rows = summarize(slots)
    names = ("fit_coverage.py", "fit_chart.py", "prospective.py", "asof.py", "benchmark.py", "collect.py",
             "quality.py", "evaluate.py", "acquire.py", "paired_errors.py", "stability.py", "protocol.md")
    return dict(cutoff=stamp(cutoff), files={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in names},
                schedule=schedule, holds=held, previous_receipts=anchors, receipts=receipts, slots=slots, hours=rows,
                scenarios=capacity(rows, study.pairs(xy), held))


def fingerprint(report):
    # Aggregate counts alone cannot identify a changed receipt or a shifted gap.
    return study.digest([report[k] for k in ("cutoff", "previous_receipts", "receipts", "holds", "slots")])


def display(report):
    print("Winter station training only. Receipts strictly before", report["cutoff"], "UTC.")
    print("Forecast issues", "  ".join(r["init"][:10] + " " + r["status"] for r in report["schedule"]))
    print("Matched days by UTC hour. Each hour needs 20 of 28 days.")
    print("Station          ", *HOURS, "  Smallest margin if open dates match")
    for k in sorted(study.SECTORS):
        rows = [r for r in report["hours"] if r["station"] == k]
        margin = min(r["margin"] for r in rows)
        limiting = [r["hour_utc"] for r in rows if r["margin"] == margin]
        print(f"{k:17}", *(f"{r['matched']:2}" for r in rows),
              f"  {margin:+d} at", "all hours" if len(limiting) == len(HOURS) else ", ".join(map(str, limiting)))
    print("Station hours", dict(Counter(s["reason"] for s in report["slots"])))
    print("Open dates include upcoming hours, pending runs and reports still awaited.")
    print("Assume no changes to existing gaps or matches. Training support for fixed pairs only.")
    for r in report["scenarios"]:
        print(r["scenario"], r["radius_km"], "km", r["stations"], "stations",
              "local", r["local"], "transfer", r["transfer"], "all methods", r["all_methods"], "of", r["pairs"],
              "excluded from fit", r["excluded_from_fit"] or "none")
    print("No test outcomes read. No model fitted or scored.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--cutoff", type=datetime.fromisoformat, help="Exclusive UTC time, YYYY-MM-DDTHH:MM:SS")
    mode.add_argument("--verify", action="store_true", help="Reproduce the December 30 noon snapshot")
    parser.add_argument("--save", action="store_true", help="Save a private availability report")
    args = parser.parse_args(argv)
    try:
        now = c.now()
        cutoff = SNAPSHOT if args.verify else args.cutoff or min(now, study.FIT_LOCK)
        require(cutoff.tzinfo is None and cutoff <= now, "Expected a past UTC cutoff without an offset")
        path = c.HOME / "wind.sqlite3"
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            report = audit(db, cutoff)
        if args.verify:
            from fit_chart import draw
            require(fingerprint(report) == SNAPSHOT_DIGEST, "Historical sources, holds or matched hours changed")
            for key in ("hours", "scenarios"):
                expected = (HERE / "summary" / f"fit_{key}.csv").read_text(encoding="utf8")
                require(table(report[key]) == expected, "Changed fitting evidence. Review " + key)
            require(draw(report["hours"]) == (HERE / "summary/fit_hours.svg").read_text(encoding="utf8"),
                    "Changed fitting figure")
        display(report)
        if args.save:
            folder = c.HOME.parent / "experiments" / "fit-coverage-v1"
            folder.mkdir(parents=True, exist_ok=True)
            print("Private availability report", save(folder, report).name)
        return 0
    except (OSError, sqlite3.Error, ValueError, KeyError, IndexError, TypeError) as exc:
        print("Training coverage unavailable.", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
