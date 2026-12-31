"""Two-sided airport wind contrasts in the archived autumn pilot. No network or camp inputs."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from itertools import combinations
import json
from math import cos, isclose, radians, sin
from pathlib import Path
import platform
import sqlite3
from statistics import mean
from urllib.parse import parse_qs, urlsplit

import acquire
import airport_screen as air
from collect import HOME, require
from evaluate import KMH, distance
import exposure_study as model
import local_hours as clock
from paired_errors import table
from reporting import airport_range
import shared_cell as base
from shared_cell import TRAIN, TEST, coast, digest
from stability import save

HERE = Path(__file__).resolve().parent
ROOT = base.ROOT.parent / "airport-turns-v1"
DESIGN = "640a3f923e688ca79f2cae7e455674ebb0c371e35cae58bc54dfba588dc50fea"
REGIONS = {k: "north" if k in ("MMML", "MMTJ") else "south" for k in acquire.AIRPORTS}
COLUMNS = ("speed", "lead", *(f"h{h}" for h in clock.HOURS))
FEATURES = {"clock": COLUMNS, "vector": COLUMNS + ("east", "north")}
METHODS = ("tie", "usual", "hour", "raw", "offset", *FEATURES)
TABLES = {"coverage": "airport_history", "scores": "airport_turns", "moves": "airport_moves"}
PRIMARY = 5


def design():
    air.design()
    note = (HERE / "airport_turns_design.md").read_text(encoding="utf8")
    require(sha256(note.encode()).hexdigest() == DESIGN and TRAIN == clock.TRAIN
            and TEST == clock.ISSUES and model.PENALTY == .1 and clock.LIMIT == 9
            and tuple(clock.HOURS) == tuple(range(9, 17)), "Review airport comparison design")


def candidates(xy, cells):
    pairs = [(a, b) for a, b in combinations(sorted(xy), 2) if distance(xy[a], xy[b]) <= 200]
    require(xy.keys() == REGIONS.keys() and len(pairs) == 4 and
            all(cells[a] != cells[b] and REGIONS[a] == REGIONS[b] for a, b in pairs),
            "Check geographic support and local clocks")
    return pairs


def inputs():
    screen = base.checked_report(air.ROOT, "coverage", base.SCREEN)
    with closing(sqlite3.connect((HOME / "wind.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        panel, held, receipts = coast.inputs(db)
        require(held == screen["holds"] and not set(held).intersection(REGIONS), "Check holds")
        _, cells = coast.positions(db, panel, held, receipts)
        xy = {k: (panel[k]["lat"], panel[k]["lon"]) for k in air.catalog(db, panel, receipts)}
        pairs = candidates(xy, cells)
        reports, files = air.read_airports(db)
    require([list(r) for r in receipts + files] == screen["receipts"], "Different airport inputs")
    flags = {r["airport"]: r["eligible"] for r in screen["airports"]
             if (r["shift_min"], r["tolerance_min"], r["cap_m"]) == (0, 20, 100)}
    return pairs, xy, cells, flags, reports, files


def weather(init, k, point, cell):
    units = dict(time="iso8601", wind_speed_10m="km/h", wind_direction_10m="°", wind_gusts_10m="km/h")
    g = point["hourly"]
    expected = [(init + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(168)]
    require((point["latitude"], point["longitude"]) == cell and point["utc_offset_seconds"] == 0
            and point["hourly_units"] == units and g["time"] == expected, "Wrong point, units or clock")
    for field, limit in (("wind_speed_10m", 500), ("wind_direction_10m", 360)):
        require(len(g[field]) == 168 and all(type(v) in (float, int) and 0 <= v <= limit
                for v in g[field]), "Invalid wind series")
    for day, hour, valid in clock.targets(init, REGIONS[k]):
        lead = (valid - init) // timedelta(hours=1)
        speed = g["wind_speed_10m"][lead] / KMH
        angle = radians(g["wind_direction_10m"][lead])
        x = dict(speed=speed, lead=lead, east=-speed*sin(angle), north=-speed*cos(angle))
        x.update({f"h{h}": int(hour == h) for h in clock.HOURS})
        yield dict(station=k, init=init.date().isoformat(), day=day, hour=hour,
                   utc=valid.isoformat(), speed=speed, x=x)


def forecasts(xy, cells):
    runs = {t.strftime("ifs_%Y%m%d_%H.json"): t for t in TRAIN + TEST}
    manifest = (model.PILOT / "manifest.jsonl").read_text().splitlines()
    files = sorted([r for r in map(json.loads, manifest) if r["file"] in runs], key=lambda r: r["file"])
    # The shared-cell digest fixes the entire seven receipts, including model, run, URL and units.
    require(digest(files) == base.ISSUES, "Changed issue list")
    rows = []
    for rec in files:
        path = model.PILOT / rec["file"]
        init = runs[rec["file"]]
        stamp = datetime.fromisoformat(rec["fetched_utc"])
        require(stamp.tzinfo and coast.END.replace(tzinfo=timezone.utc) <= stamp <= datetime.now(timezone.utc)
                and path.stat().st_size == rec["bytes"] and base.source.sha(path) == rec["sha256"],
                "Wrong forecast receipt")
        query = parse_qs(urlsplit(rec["url"]).query)
        coords = list(zip(*(map(float, query[k][0].split(",")) for k in ("latitude", "longitude")),
                          strict=True))
        points = json.loads(path.read_bytes())
        names = acquire.PILOT + acquire.AIRPORTS
        require(len(coords) == len(points) == len(names), "Forecast count changed")
        for k in sorted(xy):
            i = names.index(k)
            require(coords[i] == xy[k] and points[i]["location_id"] == i, "Changed forecast identity")
            rows.extend(weather(init, k, points[i], cells[k]))
    require(len({(r["station"], r["utc"]) for r in rows}) == len(rows) == 6*7*40, "Target mismatch")
    return rows, files


def index(reports):
    dates = defaultdict(lambda: defaultdict(set))
    for when, *fields in reports:
        require(when.tzinfo is None and not when.second and not when.microsecond, "Use whole UTC minutes")
        offset = (when.minute + 30) % 60 - 30
        if abs(offset) <= 20:
            dates[(when - timedelta(minutes=offset)).isoformat()][offset].add(tuple(fields))
    return dates


def observed(row, indexed):
    minutes, speed, reason = air.closest(indexed.get(row["utc"]), 20)
    out = dict(row, minutes=minutes, reason=reason, observed=None)
    if speed is not None:
        knots = round(speed / 1.852)
        require(isclose(speed, knots*1.852, abs_tol=1e-10), "Noninteger airport speed")
        out.update(observed=speed / KMH, interval=airport_range(knots, "code"))
    return out


def fit(rows):
    require({r["init"] for r in rows} == {t.date().isoformat() for t in TRAIN}
            and len({(r["station"], r["utc"]) for r in rows}) == len(rows) == 6*160,
            "Use unique training hours only")
    valid = [r for r in rows if r["observed"] is not None]
    sites, transfer = {}, {}
    for k in sorted(REGIONS):
        group = [r for r in valid if r["station"] == k]
        hours = {str(h): [r["observed"] for r in group if r["hour"] == h] for h in clock.HOURS}
        require(min(map(len, hours.values())) >= 5, "Too few examples for site history")
        sites[k] = dict(n=len(group), hour={h: mean(xs) for h, xs in hours.items()},
                        offset=mean(r["observed"] - r["speed"] for r in group))
    for region in sorted(clock.CLOCKS):
        donors = [r for r in valid if REGIONS[r["station"]] != region]
        transfer[region] = dict(n=len(donors), **{name: model.ridge(donors, cols)
                                                  for name, cols in FEATURES.items()})
    return dict(local=sites, transfer=transfer)


def predict(row, models):
    require("observed" not in row and row["init"] in {t.date().isoformat() for t in TEST},
            "Use evaluation forecasts only")
    site = models["local"][row["station"]]
    donor = models["transfer"][REGIONS[row["station"]]]
    pred = dict(hour=site["hour"][str(row["hour"])], raw=row["speed"],
                offset=max(0., row["speed"] + site["offset"]))
    pred.update({k: model.predict(donor[k], row["x"]) for k in FEATURES})
    return dict(row, pred=pred)


def large(gap):
    return int(gap >= 2) - int(gap <= -2)


def paired(rows, a, b):
    by_station = {k: {r["utc"]: r for r in rows if r["station"] == k} for k in (a, b)}
    require(by_station[a].keys() == by_station[b].keys(), "Unequal pair clocks")
    for utc, left in by_station[a].items():
        right = by_station[b][utc]
        require(all(left[k] == right[k] for k in ("init", "day", "hour")), "Misaligned pair")
        yield left, right


def observed_gap(left, right, tolerance):
    if left["observed"] is None or right["observed"] is None:
        return None
    if abs(left["minutes"] - right["minutes"]) > tolerance:
        return None
    a, b = left["observed"], right["observed"]
    lo, hi = left["interval"]
    lower, upper = right["interval"]
    return dict(init=left["init"], day=left["day"], utc=left["utc"], actual=a-b,
                robust=int(lo-upper >= 2) - int(lower-hi >= 2),
                calm=int(a <= clock.LIMIT) - int(b <= clock.LIMIT))


def matches(pairs, tolerance):
    return [g for left, right in pairs if (g := observed_gap(left, right, tolerance)) is not None]


def history(rows):
    counts = [sum(large(r["actual"]) == side for r in rows) for side in (1, -1)]
    weeks = [len({r["init"] for r in rows if large(r["actual"]) == side}) for side in (1, -1)]
    calm = sum(r["calm"] for r in rows)
    return dict(paired=len(rows), a_large=counts[0], b_large=counts[1],
                a_weeks=weeks[0], b_weeks=weeks[1],
                two_sided=int(len(rows) >= 80 and min(counts) >= 10 and min(weeks) >= 3),
                usual="A" if counts[0] > counts[1] else "B" if counts[1] > counts[0] else "",
                a_calm_advantage=calm, home="A" if calm > 0 else "B" if calm < 0 else "")


def forecasts_for_pair(rows, past):
    hourly, decisions = {}, {}
    home = {"A": 1, "B": -1, "": 0}[past["home"]]
    for init in TEST:
        issue = init.date().isoformat()
        group = [(a, b) for a, b in rows if a["init"] == issue]
        require(len(group) == 40, "Incomplete five-day forecast")
        gains = {m: 0 for m in METHODS if m not in ("tie", "usual")}
        for a, b in group:
            pred = {"tie": 0., "usual": None}
            for key in gains:
                av, bv = a["pred"][key], b["pred"][key]
                pred[key] = av-bv
                gains[key] += home * (int(bv <= clock.LIMIT) - int(av <= clock.LIMIT))
            hourly[a["utc"]] = pred
        if home:
            decisions[issue] = {k: dict(predicted_gain=gains.get(k, ""), move=int(gains.get(k, 0) >= 5))
                                for k in METHODS}
    require(len(hourly) == 120, "Repeated forecast hour")
    return hourly, decisions


def score(rows, hourly, usual, method):
    calls = [({"A": 1, "B": -1, "": 0}[usual] if method == "usual"
              else large(hourly[r["utc"]][method])) for r in rows]
    obs = [large(r["actual"]) for r in rows]
    robust = [r["robust"] for r in rows]
    mae = "" if not rows or method == "usual" else mean(
        abs(r["actual"] - hourly[r["utc"]][method]) for r in rows)
    days = [{(r["init"], r["day"]) for r in rows if large(r["actual"]) == s} for s in (1, -1)]
    result = dict(matched=len(rows), both_days=len(days[0] & days[1]), gap_mae_mph=mae,
                  opposite=sum(x*y == -1 for x, y in zip(obs, calls)))
    recalls = []
    for name, s in (("a", 1), ("b", -1)):
        hits = sum(x == y == s for x, y in zip(obs, calls))
        result.update({name+"_large": obs.count(s), name+"_calls": calls.count(s),
                       name+"_hits": hits, name+"_false": calls.count(s)-hits,
                       name+"_robust": robust.count(s),
                       name+"_robust_hits": sum(x == y == s for x, y in zip(robust, calls))})
        if s in obs:
            recalls.append(hits / obs.count(s))
    result["balanced_recall"] = mean(recalls) if len(recalls) == 2 else ""
    return result


def outcome(rows, home):
    require(home in ("A", "B") and len(rows) <= 40, "Invalid move comparison")
    seen = (1 if home == "B" else -1) * sum(r["calm"] for r in rows)
    missing = 40 - len(rows)
    low, high = seen-missing, seen+missing
    return dict(matched=len(rows), gain_seen=seen, low=low, high=high,
                result="supported" if low >= 5 else "below" if high < 5 else "unresolved")


def experiment(pairs, xy, flags, rows, reports):
    indexed = {k: index(v) for k, v in reports.items()}
    train_dates = {t.date().isoformat() for t in TRAIN}
    train = [observed(r, indexed[r["station"]]) for r in rows if r["init"] in train_dates]
    models = fit(train)
    predicted = [predict(r, models) for r in rows if r["init"] not in train_dates]
    coverage, scores, moves, plans = [], [], [], {}
    for a, b in pairs:
        past = history(matches(paired(train, a, b), PRIMARY))
        coverage.append(dict(a=a, b=b, km=distance(xy[a], xy[b]), a_screen=flags[a],
                             b_screen=flags[b], **past))
        plans[a, b] = forecasts_for_pair(list(paired(predicted, a, b)), past)

    # No November station labels enter predictions, home selection or switch decisions.
    test = [observed(r, indexed[r["station"]]) for r in predicted]
    for meta in coverage:
        a, b = meta["a"], meta["b"]
        hourly, decisions = plans[a, b]
        for tol in (PRIMARY, 0, 10):
            group = matches(paired(test, a, b), tol)
            groups = {"all": group}
            for init in TEST:
                issue = init.date().isoformat()
                subset = [r for r in group if r["init"] == issue]
                if tol == PRIMARY:
                    groups[issue] = subset
                if issue in decisions:
                    check = outcome(subset, meta["home"])
                    for k, v in decisions[issue].items():
                        moves.append(dict(a=a, b=b, minutes=tol, issue=issue, home=meta["home"],
                                          method=k, **v, **check))
            for issue, subset in groups.items():
                for method in METHODS:
                    scores.append(dict(a=a, b=b, minutes=tol, issue=issue, method=method,
                                       **score(subset, hourly, meta["usual"], method)))
    return dict(models=models, training=train, evaluation=test, coverage=coverage, scores=scores, moves=moves)


def run():
    import numpy
    design()
    runtime = clock.check_atlas_clock()
    pairs, xy, cells, flags, reports, receipts = inputs()
    rows, issues = forecasts(xy, cells)
    files = ("airport_turns", "airport_screen", "reporting", "station_screen", "shared_cell",
             "collect", "acquire", "local_hours", "evaluate", "exposure_study", "paired_errors", "wind")
    return dict(design=DESIGN, screen=base.SCREEN, receipts=receipts, issues=issues, node=runtime,
                python=platform.python_version(), numpy=numpy.__version__,
                code={k: base.source.sha(HERE / (k + (".js" if k == "wind" else ".py"))) for k in files},
                **experiment(pairs, xy, flags, rows, reports))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE / "summary" / (name + ".csv"): table(report[key]) for key, name in TABLES.items()}
    for path, text in outputs.items():
        if args.verify or args.save and path.exists():
            require(text == path.read_text(encoding="utf8"), "Changed " + path.name)
    if args.save:
        ROOT.mkdir(parents=True, exist_ok=True)
        save(ROOT, report)
        for path, text in outputs.items():
            if not path.exists():
                with path.open("x", encoding="utf8", newline="") as out:
                    out.write(text)
    print(table(report["coverage"]), end="")
