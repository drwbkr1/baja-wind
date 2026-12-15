"""Offline autumn replay of wind speed counts under alternative sampling clocks."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, islice
import json
from math import isfinite
from pathlib import Path
import platform

from benchmark import HOURS, _index
from collect import require
from evaluate import KMH, number
from exposure_sources import sha
import exposure_study as study
from move_study import TERRAIN, frozen
from paired_errors import average, table, windows
from prospective import pairs as station_pairs

DESIGN = "60251e5eff8471b8a2f329aa2ba38adc523ec47e92e034363b062c63b9ec5976"
ROOT = study.PILOT.parent / "experiments" / "sampling-v1"
TRAIN = tuple(study.FIRST + i * study.WEEK for i in range(4))
ISSUES = tuple(study.FIRST + i * study.WEEK for i in (5, 6, 7))
METHODS = ("raw", "offset", "station_hour", "frequency", "direction", "both")
CLOCKS = {"nominal": (0,), "forward": tuple(range(0, 60, 10)), "backward": tuple(range(-50, 1, 10))}
SUPPORT = {"complete": 8, "six_per_day": 6, "intersection": 8}
LIMIT = 9
MARGIN = 3


def read_minutes(handle, targets):
    """Accept any second in the scheduled UTC minute. A repeated minute stays invalid."""
    rows = csv.reader(handle)
    header = [field.lower().strip() for field in next(islice(rows, 9, 10), [])]
    clock, field = "fecha utc", "rapidez de viento (km/h)"
    require(header.count(clock) == header.count(field) == 1, "Ambiguous UTC clock or speed units")
    ti, si = header.index(clock), header.index(field)
    values = {}
    for row in rows:
        t = datetime.fromisoformat(row[ti]).replace(second=0, microsecond=0)
        require(t.tzinfo is None, "Expected naive UTC labels")
        if t not in targets:
            continue
        v = number(row[si], 150) if t not in values and si < len(row) else None
        values[t] = v / KMH if v is not None else None
    return values


def histories(rows):
    """Frequency baseline from eligible training observations only."""
    samples = defaultdict(list)
    for r in rows:
        if r["init"] in TRAIN and r["observed"] is not None and r["speed"] is not None:
            samples[r["station"], r["valid"].hour].append(r["observed"] <= LIMIT)
    require(all(len(samples[k, h]) >= 20 for k in study.CENTERS for h in HOURS),
            "Too few historical hours")
    return {key: Fraction(sum(values), len(values)) for key, values in samples.items()}


def forecasts(saved, test, panel, history):
    """Convert frozen hourly speeds to indicators before looking at subhourly data."""
    result = {}
    for r in saved:
        k, t = r["station"], datetime.fromisoformat(r["valid"])
        source = test.get((k, t))
        pred = r["predicted"]
        require(source and k in panel and (k, t) not in result and
                r["init"] == source["init"].isoformat() and pred["raw"] == source["speed"]
                and r["observed"] == source["observed"], "Mismatched saved prediction")
        values = {"frequency": history[k, t.hour]}
        for method in METHODS:
            if method == "frequency":
                continue
            v = pred[method]
            require(type(v) in (int, float) and isfinite(v) and v >= 0, "Incomplete prediction")
            values[method] = int(v <= LIMIT)
        result[k, t] = values
    require(set(result) == {key for key in test if key[0] in panel}, "Missing station hour")
    return result


def reference(values, t):
    result = {}
    for clock, offsets in CLOCKS.items():
        speeds = [values.get(t + timedelta(minutes=m)) for m in offsets]
        result[clock] = (None if None in speeds else
                         Fraction(sum(v <= LIMIT for v in speeds), len(speeds)))
    return result


def reports(test):
    output = {}
    for k in study.CENTERS:
        hours = {t for station, t in test if station == k}
        targets = {t + timedelta(minutes=m) for t in hours for m in range(-50, 60, 10)}
        with (study.PILOT / (k + ".csv")).open(encoding="utf-8-sig", newline="") as handle:
            values = read_minutes(handle, targets)
        for t in hours:
            require(values.get(t) == test[k, t]["observed"], "Nominal observation differs")
            output[k, t] = reference(values, t)
    return output


def clocks_for(support):
    return tuple(CLOCKS) if support == "intersection" else ("nominal", "forward")


def compare(a, b, times, obs, support):
    """Use exactly the same station hours for every clock in a comparison."""
    clocks = clocks_for(support)
    days = [[t for t in times[i:i+8] if all(obs[k, t][c] is not None
                                            for k in (a, b) for c in clocks)]
            for i in (0, 8, 16)]
    counts = list(map(len, days))
    if min(counts) < SUPPORT[support]:
        return dict(common=counts, gaps=None)
    gaps = {c: sum(Fraction(8, len(day)) * sum(obs[a, t][c] - obs[b, t][c] for t in day)
                   for day in days) for c in clocks}
    return dict(common=counts, gaps=gaps)


def mixed(keys, obs):
    keys = set(keys)
    pairs = [(obs[key]["nominal"], obs[key]["forward"]) for key in keys
             if obs[key]["forward"] is not None]
    passes = sum(int(n) for n, f in pairs)
    return dict(hours=len(keys), complete=len(pairs), nominal_pass=passes,
                later_fail=sum(n == 1 and f < 1 for n, f in pairs),
                nominal_fail=len(pairs) - passes, later_pass=sum(n == 0 and f > 0 for n, f in pairs))


def run():
    design = Path(__file__).with_name("sampling_design.md").read_text(encoding="utf-8")
    require(sha256(design.encode()).hexdigest() == DESIGN, "Sampling design changed")
    xy, _, rows, receipts = study.inputs(study.PILOT)
    original = frozen(study.ROOT / f"transfer-{TERRAIN[:20]}.json", TERRAIN)
    require(original["pilot"] == receipts, "Transfer study uses different pilot")
    require(_index(rows, study.CENTERS)[0] == [*TRAIN, *ISSUES]
            and len(rows) == 7 * 56 * 6, "Unexpected forecast panel")
    test = {(r["station"], r["valid"]): r for r in rows if r["init"] in ISSUES}
    history = histories(rows)
    pairs = station_pairs(xy)
    require(len(pairs) == 4 and all(study.CENTERS[a] == study.CENTERS[b] for a, b, _ in pairs),
            "Unexpected station pairs")
    cases = []
    panels = {"six": set(xy), "omit_cabo_pulmo": set(xy) - {"CABOPULMO"}}
    for label, panel in panels.items():
        pred = forecasts(original["studies"][label]["hours"], test, panel, history)
        for case, times in windows(ISSUES, pairs):
            a, b = case["a"], case["b"]
            if {a, b} <= panel:
                gaps = {m: sum(pred[a, t][m] - pred[b, t][m] for t in times) for m in METHODS}
                cases.append(dict(case, panel=label, predictions=gaps, times=times))

    obs = reports(test)
    hours = []
    for case in cases:
        a, b, times = case["a"], case["b"], case.pop("times")
        case["references"] = {s: compare(a, b, times, obs, s) for s in SUPPORT}
        if case["panel"] == "six":
            hours.extend((k, t) for k in (a, b) for t in times)
    code = ["sampling", "paired_errors", "benchmark", "exposure_study", "move_study", "prospective",
            "collect", "acquire", "evaluate", "exposure_sources"]
    return dict(design=DESIGN, transfer=TERRAIN, pilot=study.RECEIPT_DIGEST,
                python=platform.python_version(), cases=cases, within=mixed(hours, obs),
                software={k: sha(Path(__file__).with_name(k + ".py")) for k in code})


def sign(x):
    return (x > 0) - (x < 0)


def call(x):
    return sign(x) if abs(x) >= MARGIN else 0


def changes(pairs):
    """Changes from the first reference to the second, on the same windows."""
    return dict(first_leads=sum(bool(call(x)) for x, y in pairs),
                second_leads=sum(bool(call(y)) for x, y in pairs),
                gained=sum(not call(x) and bool(call(y)) for x, y in pairs),
                lost=sum(bool(call(x)) and not call(y) for x, y in pairs),
                flipped=sum(call(x) * call(y) < 0 for x, y in pairs),
                rank_reversed=sum(x * y < 0 for x, y in pairs),
                tie_broken=sum(x == 0 and y != 0 for x, y in pairs),
                became_tie=sum(x != 0 and y == 0 for x, y in pairs),
                both_tie=sum(x == y == 0 for x, y in pairs),
                gap_change_h=average(abs(x - y) for x, y in pairs))


def scores(pairs):
    return dict(gap_mae_h=average(abs(p - y) for p, y in pairs),
                correct=sum(p * y > 0 for p, y in pairs),
                reversed=sum(p * y < 0 for p, y in pairs),
                forecast_tie=sum(p == 0 and y != 0 for p, y in pairs),
                reference_tie=sum(p != 0 and y == 0 for p, y in pairs),
                both_tie=sum(p == y == 0 for p, y in pairs),
                signals=sum(bool(call(p)) for p, y in pairs),
                confirmed=sum(call(p) * call(y) > 0 for p, y in pairs),
                worse=sum(call(p) * y < 0 for p, y in pairs),
                missed=sum(bool(call(y)) and call(y) != call(p) for p, y in pairs))


def summaries(report):
    transitions, methods = [], []
    for panel in ("six", "omit_cabo_pulmo"):
        for region in ("all", "north", "south"):
            cases = [c for c in report["cases"] if c["panel"] == panel and
                     (region == "all" or region == c["sector"])]
            for support in SUPPORT:
                rows = [(c["predictions"], c["references"][support]["gaps"]) for c in cases
                        if c["references"][support]["gaps"] is not None]
                group = dict(panel=panel, region=region, support=support,
                             possible=len(cases), n=len(rows))
                clocks = clocks_for(support)
                for x, y in combinations(clocks, 2):
                    transitions.append(dict(group, first=x, second=y,
                                            **changes([(v[x], v[y]) for p, v in rows])))
                for clock in clocks:
                    for m in METHODS:
                        methods.append(dict(group, clock=clock, method=m,
                                            **scores([(p[m], v[clock]) for p, v in rows])))
    return {"within": [report["within"]], "changes": transitions, "methods": methods}


def save(report, folder=ROOT):
    # Fractions are exact strings in the private record. Only summary means use floats.
    raw = json.dumps(report, sort_keys=True, default=str, allow_nan=False).encode()
    path = folder / ("sampling-" + sha256(raw).hexdigest()[:20] + ".json")
    folder.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == raw, "Private report changed")
    else:
        with path.open("xb") as handle:
            handle.write(raw)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="Write the private audit record once")
    mode.add_argument("--csv", choices=("within", "changes", "methods"), help="Print one aggregate")
    mode.add_argument("--verify", action="store_true", help="Compare with published aggregates")
    args = parser.parse_args()
    result = run()
    tables = summaries(result)
    if args.csv:
        print(table(tables[args.csv]), end="")
    elif args.verify:
        for name, rows in tables.items():
            checked = Path(__file__).with_name("summary") / f"sampling_{name}.csv"
            require(checked.read_text(encoding="utf-8") == table(rows), f"Different {name} table")
            print(name, len(rows), "rows verified")
    else:
        print(table(tables["within"]), end="")
        for name in ("changes", "methods"):
            print(table([r for r in tables[name] if r["panel"] == "six" and r["region"] == "all"
                         and (name == "changes" or r["support"] == "complete")]), end="")
        if args.save:
            print("Private report", save(result).name)
