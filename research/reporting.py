"""Audit La Paz airport wind codes and quantify sensitivity to reporting precision."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
import io
from math import isclose, isfinite
from pathlib import Path
import re
import sqlite3
from statistics import mean
from urllib.parse import urlencode

import acquire
import coastal_minutes as receipt
import collect
from collect import require
import contrast
import shared_cell as study
import stability

ROOT = study.ROOT.parent / "reporting-v1"
DESIGN = "e1740062a3717cc4056c5e39015dee750ff46ee58ef90a5d1c18dfbd03334aac"
PREVIOUS = "c053e8416b0a484d33587a8329f43b868481fd9c771502cd08374f608f7bd2eb"
START = study.TEST[0]
END = study.TEST[-1] + timedelta(weeks=1)
CODES = "a0d349b76dbd22295e566713ca687d4b0e50483fa28a9148a9abf2b0a03f6de5"
KNOT = 1.852 / study.KMH


def source(fetch):
    require(contrast.text_hash(Path(__file__).with_name("reporting_design.md")) == DESIGN,
            "Reporting design changed")
    params = dict(station=study.A, data=["sknt", "drct", "gust", "metar"],
                  year1=START.year, month1=START.month, day1=START.day,
                  year2=END.year, month2=END.month, day2=END.day, tz="Etc/UTC",
                  format="onlycomma", latlon="no", elev="no", missing="M", trace="T",
                  direct="no", report_type=3)
    url = acquire.IEM + "cgi-bin/request/asos.py?" + urlencode(params, doseq=True)
    path = ROOT / "routine.json.gz"
    if fetch and not path.exists():
        ROOT.mkdir(parents=True, exist_ok=True)
        receipt.capture(path, url)
    body, meta = receipt.unpack(path, url)
    require(meta["sha256"] == CODES, "Different METAR snapshot, review before use")
    return body, meta


# Only the leading wind group is relevant. Never search remarks for a substitute.
WIND = re.compile(r"(?P<bearing>VRB|\d{3})(?P<speed>\d{2})(?:G(?P<gust>\d{2}))?KT", re.ASCII)


def decode(text, valid, station=study.A):
    fields = text.split()
    if fields[:1] == ["METAR"]:
        fields.pop(0)
    corrected = fields[:1] == ["COR"]
    if corrected:
        fields.pop(0)
    require(fields[:2] == [station, valid.strftime("%d%H%MZ")], "Station or minute")
    fields = fields[2:]
    if fields[:1] in (["COR"], ["AUTO"], ["RTD"]):
        corrected |= fields.pop(0) == "COR"
    token = fields[0] if fields else ""
    match = WIND.fullmatch(token)
    require(match is not None, "Missing or unsupported primary wind code")
    bearing, speed, gust = match.groups()
    speed = int(speed)
    gust = None if gust is None else int(gust)
    direction = None if bearing == "VRB" else int(bearing)
    require(direction is None or 0 <= direction <= 360 and direction % 10 == 0, "Invalid bearing")
    require(token == "00000KT" or (speed > 0 and direction != 0), "Ambiguous calm")
    require(gust is None or gust >= speed, "Invalid gust")
    return (speed, direction, gust), corrected


def audit(body, old, station=study.A):
    """Check all three weeks against text, decoded fields and the original archive."""
    rows = csv.DictReader(io.StringIO(body.decode("utf-8-sig")))
    require(rows.fieldnames == ["station", "valid", "sknt", "drct", "gust", "metar"], "Changed fields")
    found = defaultdict(set)
    for row in rows:
        t = datetime.strptime(row["valid"], "%Y-%m-%d %H:%M")
        require(row["station"] == station and START <= t < END and None not in row, "Unexpected row")
        found[t].add(tuple(row[k] for k in ("sknt", "drct", "gust", "metar")))
    passed, losses, counts = {}, {}, Counter()
    for t in sorted(set(old) | set(found)):
        if t not in old or t not in found:
            losses[t] = "extra" if t in found else "missing"
            continue
        if len(found[t]) != 1 or len(old[t]) != 1:
            losses[t] = "conflict"
            continue
        *numbers, text = next(iter(found[t]))
        try:
            values, corrected = decode(text, t, station)
            numeric = tuple(None if v == "M" else float(v) for v in numbers)
        except ValueError:
            losses[t] = "undecodable"
            continue
        speed, direction, gust = values
        archived = (speed * 1.852, direction, gust * 1.852 if gust is not None else None)
        if numeric != values or archived != next(iter(old[t])):
            losses[t] = "mismatch"
            continue
        passed[t] = speed
        counts.update(dict(corrections=int(corrected), zero=int(speed == 0), one=int(speed == 1),
                           variable=int(direction is None), gust=int(gust is not None)))
    counts.update(original=len(old), retrieved=len(found), verified=len(passed))
    return passed, losses, dict(counts)


def inputs(body):
    report = study.checked_report(study.ROOT, "replay", PREVIOUS)
    for name, expected in report["code"].items():
        require(contrast.text_hash(Path(__file__).with_name(name + ".py")) == expected,
                "Changed upstream code " + name)
    uri = (collect.HOME / "wind.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        panel, held, past = study.coast.inputs(db)
        require(sorted(held) == report["holds"], "Review changed holds")
        _, cells = study.coast.positions(db, panel, held, past)
        require(list(cells[study.A]) == list(cells[study.B]) == report["cell"], "Changed grid")
        reports, files = study.air.read_airports(db)
        require([list(r) for r in past + files] == report["receipts"], "Changed receipt list")
        station = study.station_index(db, past, panel[study.B])
    airport = reports[study.A]
    old = defaultdict(set)
    for t, speed, direction, gust in airport:
        if START <= t < END:
            old[t].add((speed, direction, gust))
    codes, losses, counts = audit(body, old)
    expected = [d + timedelta(days=i, hours=h) for d in study.TEST for i in range(7) for h in range(16, 24)]
    paired = study.match(expected, study.air.index_reports(airport), station)
    require({t.isoformat(): r for t, r in paired.items()} ==
            {k: r["report"] for k, r in report["test"].items()}, "Original pair changed")
    predictions = {datetime.fromisoformat(k): r["gap"] for k, r in report["test"].items()}
    records = {}
    for t, row in paired.items():
        if row["reason"] != "matched":
            continue
        t_air = t + timedelta(minutes=row["airport_min"])
        if t_air not in codes:
            continue
        obs = {}
        for shift in (-10, 0, 10):
            mark = t + timedelta(minutes=row["station_min"] + shift)
            values = station.get(mark)
            if study.air.usable(values):
                stamp, _, speed = max(values, key=lambda r: r[1])
                obs[shift] = dict(utc=stamp.isoformat(), mph=speed/study.KMH)
        require(obs[0]["mph"] == row["b"] and isclose(codes[t_air]*KNOT, row["a"], abs_tol=1e-12),
                "Code or station digit differs")
        records[t] = dict(airport=t_air.isoformat(), knots=codes[t_air], marks=obs, minutes=row["minutes"])
    counts.update(targets=len(paired), matched=sum(r["reason"] == "matched" for r in paired.values()),
                  retained=len(records))
    return records, predictions, {t.isoformat(): r for t, r in losses.items()}, counts


@dataclass(frozen=True)
class Gap:
    center: float
    low: float
    high: float

    def __post_init__(self):
        require(isfinite(self.low) and isfinite(self.high) and self.low <= self.center <= self.high,
                "Invalid gap range")


def average(gaps):
    return Gap(*(mean(getattr(g, k) for g in gaps) for k in ("center", "low", "high")))


def airport_range(knots, mode):
    require(type(knots) is int and 0 <= knots < 100, "Expected a two-digit knot speed")
    if mode == "reported":
        return knots*KNOT, knots*KNOT
    if mode == "half":
        return max(0., knots-.5)*KNOT, (knots+.5)*KNOT
    require(mode == "code", "Unknown speed convention")
    if knots == 0:
        return 0., KNOT
    return max(1., knots-.5)*KNOT, (knots+.5)*KNOT


def split(a, b):
    return int(a > 9) - int(b > 9)


def reading(row, mode, shift):
    lo, hi = airport_range(row["knots"], "code" if mode == "both_steps" else mode)
    speed = row["knots"] * KNOT
    b = row["marks"][shift]["mph"]
    require(isfinite(b) and b >= 0, "Invalid SMN speed")
    # Exploratory extension after observing 0.36 km/h increments in the SMN file.
    if mode == "both_steps":
        step = 0.36 / study.KMH
        require(isclose(b/step, round(b/step), abs_tol=1e-8), "SMN step changed")
        b_lo, b_hi = max(0., b - step/2), b + step/2
    else:
        b_lo = b_hi = b
    gap = Gap(speed-b, lo-b_hi, hi-b_lo)
    return gap, (split(speed, b), split(lo, b_hi), split(hi, b_lo))


def errors(gap, forecast, reference=None):
    """Same possible target for both methods. The loss is linear between breakpoints."""
    require(isfinite(forecast) and (reference is None or isfinite(reference)), "Invalid forecast")
    def loss(x):
        return abs(forecast-x) - (0 if reference is None else abs(reference-x))
    # Include the reported value too. A constant difference can vary by a rounding bit.
    points = [gap.low, gap.center, gap.high]
    for x in (forecast, reference):
        if x is not None and gap.low < x < gap.high:
            points.append(x)
    values = list(map(loss, points))
    return Gap(loss(gap.center), min(values), max(values))


def profile(cases, hourly):
    # Gaps at the endpoints have the same sign only when the whole interval does.
    gaps = [g for g, _, _ in cases]
    sides = [(study.signed(g.center), study.signed(g.low), study.signed(g.high)) for g in gaps]
    large = [(study.large(g.center), study.large(g.low), study.large(g.high)) for g in gaps]
    cuts = [c for _, c, _ in cases] if hourly else []
    def tally(triples):
        return (sum(c != 0 for c, _, _ in triples),
                sum(c != 0 and c == a == b for c, a, b in triples),
                sum(a != 0 or b != 0 for _, a, b in triples))
    ordered, robust, _ = tally(sides)
    reaches, holds, possible = tally(large)
    split_n, split_holds, split_possible = tally(cuts) if hourly else ("", "", "")
    return dict(ordered=ordered, order_kept=robust, gap_2=reaches, kept_2=holds, possible_2=possible,
                split_9=split_n, kept_9=split_holds, possible_9=split_possible)


def comparison(cases, key, baseline):
    actual = [errors(g, p[key]) for g, _, p in cases]
    differences = [errors(g, p[key], p[baseline]) for g, _, p in cases]
    def pack(name, values):
        result = average(values) if values else None
        return {name + suffix: round(getattr(result, field), 6) if result else ""
                for field, suffix in (("center", ""), ("low", "_low"), ("high", "_high"))}
    return dict(method=key, reference=baseline, **pack("mae", actual), **pack("difference", differences))


def pool(hours, predictions):
    """No missing reports may change the 24 forecasts. Observations use equal daily weights."""
    result = []
    for init in study.TEST:
        for first in (0, 3):
            daily, targets = [], []
            for d in range(first, first+3):
                times = [init + timedelta(days=d, hours=h) for h in range(16, 24)]
                targets.extend(times)
                available = [hours[t][0] for t in times if t in hours]
                if len(available) >= 6:
                    daily.append(average(available))
            if len(daily) == 3:
                forecasts = {k: mean(predictions[t][k] for t in targets) for k in study.METHODS}
                result.append((average(daily), None, forecasts))
    return result


def joint(shifts):
    """Count original directions that persist at all three SMN marks and airport limits."""
    nominal = shifts[0]
    require(all(hours.keys() == nominal.keys() for hours in shifts.values()), "Different shift support")
    counts = dict(paired=len(nominal), order_kept=0, kept_2=0, kept_9=0)
    for t, (base, split0, _) in nominal.items():
        all_gaps, all_splits = [], []
        for hours in shifts.values():
            gap, cuts, _ = hours[t]
            all_gaps.extend((gap.low, gap.high))
            all_splits.extend(cuts)
        counts["order_kept"] += study.signed(base.center) != 0 and all(
            study.signed(x) == study.signed(base.center) for x in all_gaps)
        counts["kept_2"] += study.large(base.center) != 0 and all(
            study.large(x) == study.large(base.center) for x in all_gaps)
        counts["kept_9"] += split0[0] != 0 and all(x == split0[0] for x in all_splits)
    return counts


def summarize(records, predictions):
    observations, scores, across = [], [], []
    for clock in ("scheduled", "exact"):
        keep = {t: r for t, r in records.items() if clock == "scheduled" or r["minutes"] == 0}
        common = {t: r for t, r in keep.items() if all(k in r["marks"] for k in (-10, 0, 10))}
        for subset, source, modes, marks in (("all", keep, ("reported", "half", "code", "both_steps"), (0,)),
                                              ("common", common, ("code", "both_steps"), (-10, 0, 10))):
            for mode in modes:
                shifts = {}
                for shift in marks:
                    hours = {t: (*reading(r, mode, shift), predictions[t]) for t, r in source.items()}
                    shifts[shift] = hours
                    for targets, cases in ((1, list(hours.values())), (24, pool(hours, predictions))):
                        meta = dict(clock=clock, subset=subset, mode=mode, shift_min=shift,
                                    targets=targets, n=len(cases))
                        observations.append(dict(**meta, **profile(cases, targets == 1)))
                        for key, ref in [*((k, "shared") for k in study.METHODS), ("hour", "constant")]:
                            scores.append(dict(**meta, **comparison(cases, key, ref)))
                if subset == "common":
                    across.append(dict(clock=clock, mode=mode, **joint(shifts)))
    return observations, scores, across


TABLES = ("observations", "errors", "joint")


def run(fetch=False):
    body, meta = source(fetch)
    records, predictions, losses, counts = inputs(body)
    require(not losses and counts["retained"] == counts["matched"],
            f"Review {len(losses)} changed, ambiguous or missing report minutes. No scores produced.")
    aggregates = dict(zip(TABLES, summarize(records, predictions), strict=True))
    code = {k: contrast.text_hash(Path(__file__).with_name(k + ".py"))
            for k in ("reporting", "coastal_minutes", "contrast", "stability")}
    return dict(design=DESIGN, previous=PREVIOUS, code=code, receipt=meta, audit=counts, losses=losses,
                records={t.isoformat(): r for t, r in records.items()}, **aggregates)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Acquire missing public METAR text only")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--save", action="store_true", help="Save a new private replay")
    action.add_argument("--verify", action="store_true", help="Compare every public table")
    action.add_argument("--csv", choices=TABLES)
    args = parser.parse_args()
    report = run(args.fetch)
    if args.csv:
        print(contrast.table(report[args.csv]), end="")
        return
    print(report["audit"])
    if args.save:
        print("Private report", stability.save(ROOT, report).name)
    for key in TABLES:
        if args.verify:
            path = Path(__file__).with_name("summary") / ("reporting_" + key + ".csv")
            require(path.read_text(encoding="utf-8") == contrast.table(report[key]), "Changed " + key)
        print(key, len(report[key]), "rows")
    print(contrast.table(report["joint"]), end="")


if __name__ == "__main__":
    main()
