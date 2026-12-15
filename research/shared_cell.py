"""Retrospective La Paz report contrasts. No network, camp data or winter evaluation."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
from itertools import product
import json
from math import isfinite
from pathlib import Path
import sqlite3
from statistics import mean
from urllib.parse import parse_qs, urlsplit

import acquire
import airport_screen as air
import collect
from collect import require
import contrast
from evaluate import KMH, distance
import exposure
import exposure_sources as source
import exposure_study as model
from prospective import digest
import stability
import station_screen as coast

ROOT = source.ROOT.parent / "shared-cell-v1"
DESIGN = "b4bc3508dbc62e08d81b659d5cceeee84c3dd5417b5ca36f23c6669f903a90e3"
SCREEN = "58d56e031ca80fdb1c61bd33ca8c46baeddb02e2e209120c5074d6b50500108a"
ISSUES = "d44c8a1882ea7c1752141d28fe4c984ec79fdf78ee4efcec1e139474d49ff3b6"
A, B = "MMLP", "LA_PAZ"
TRAIN = tuple(coast.START + timedelta(weeks=i) for i in range(4))
TEST = tuple(coast.START + timedelta(weeks=i) for i in range(5, 8))
METHODS = ("shared", "both", "opposite", "constant", "hour")
HALF_KNOT = 0.5 * 1.852 / KMH


def checked_report(folder, prefix, expected):
    path = folder / (prefix + "-" + expected[:20] + ".json")
    require(source.sha(path) == expected, "Changed " + prefix + " report")
    return json.loads(path.read_bytes())


def select_pair(screen, cells):
    airports = [r["airport"] for r in screen["airports"] if r["shift_min"] == 0
                and r["tolerance_min"] == 20 and r["cap_m"] == 100 and r["eligible"]]
    stations = [k for k, v in screen["baseline"]["stations"].items()
                if v["state"] in ("candidate", "reference")]
    pairs = [(a, b) for a, b in product(airports, stations) if cells[a] == cells[b]]
    require(pairs == [(A, B)], "Review selection of the La Paz pair")


def forecasts(xy, cell):
    expected = {t.strftime("ifs_%Y%m%d_%H.json"): t for t in TRAIN + TEST}
    manifest = (model.PILOT / "manifest.jsonl").read_text().splitlines()
    files = sorted([r for r in map(json.loads, manifest) if r["file"] in expected],
                   key=lambda r: r["file"])
    require(digest(files) == ISSUES, "Unexpected pilot issues")
    result = {}
    for rec in files:
        path = model.PILOT / rec["file"]
        init = expected[rec["file"]]
        stamp = datetime.fromisoformat(rec["fetched_utc"])
        require(stamp.tzinfo and coast.END.replace(tzinfo=timezone.utc) <= stamp <= datetime.now(timezone.utc)
                and path.stat().st_size == rec["bytes"] and source.sha(path) == rec["sha256"],
                "Wrong forecast receipt")
        query = parse_qs(urlsplit(rec["url"]).query)
        require(rec["url"].split("?")[0] == acquire.RUNS and query["models"] == ["ecmwf_ifs"]
                and query["cell_selection"] == ["land"] and query["forecast_hours"] == ["168"]
                and query["run"] == [init.isoformat(timespec="minutes")] and query["timezone"] == ["GMT"]
                and query["wind_speed_unit"] == ["kmh"], "Wrong run or units")
        coords = list(zip(*(map(float, query[k][0].split(",")) for k in ("latitude", "longitude")),
                          strict=True))
        points = json.loads(path.read_bytes())
        names = acquire.PILOT + acquire.AIRPORTS
        require(len(coords) == len(points) == len(names), "Forecast count changed")
        pair = []
        for k in (A, B):
            i = names.index(k)
            require(coords[i] == xy[k] and points[i]["location_id"] == i, "Changed forecast identity")
            pair.append(points[i])
        for t, row in common_weather(init, cell, pair):
            require(t not in result, "Repeated target")
            result[t] = row
    return result, files


def common_weather(init, cell, pair):
    times = [init + timedelta(hours=n) for n in range(168)]
    units = dict(time="iso8601", wind_speed_10m="km/h", wind_direction_10m="°", wind_gusts_10m="km/h")
    require(len(pair) == 2 and pair[0]["hourly"] == pair[1]["hourly"], "Unequal weather")
    for p in pair:
        require((p["latitude"], p["longitude"]) == cell and p["utc_offset_seconds"] == 0
                and p["hourly_units"] == units, "Different forecast point, zone or units")
    hourly = pair[0]["hourly"]
    require(hourly["time"] == [t.isoformat(timespec="minutes") for t in times], "Unexpected valid time")
    for k in collect.FIELDS:
        # All seven pilot issues omit the initialization gust at both points.
        values = hourly[k]
        require(len(values) == len(times), "Incomplete field")
        if k == "wind_gusts_10m" and values[0] is None:
            values = values[1:]
        limit = 360 if k == "wind_direction_10m" else 500
        require(all(type(v) in (float, int) and 0 <= v <= limit for v in values), "Invalid hourly forecast")
    for n, t in enumerate(times):
        if t.hour in model.base.HOURS:
            yield t, dict(init=init, valid=t, speed=hourly["wind_speed_10m"][n] / KMH,
                          angle=hourly["wind_direction_10m"][n])


def station_index(db, receipts, meta):
    found = defaultdict(list)
    for key, url, stamp, sha in receipts:
        if not key.startswith("obs/" + B + "/"):
            continue
        require(url.startswith(acquire.SIVEA) and parse_qs(urlsplit(url).query)["nombre_estacion"] ==
                [meta["name"]], "Station URL changed")
        for _, valid, speed, _, _ in collect.parse_sivea(coast.payload(db, key, sha), B, meta):
            t = datetime.fromisoformat(valid)
            if coast.START <= t < coast.END:
                found[t.replace(second=0)].append((t, datetime.fromisoformat(stamp), speed))
    return found


def match(times, indexed, station):
    rows, used_airport, used_station = {}, set(), set()
    for t in sorted(times):
        require(t not in rows, "Repeated target")
        delta, speed, reason = air.closest(indexed.get(t), 20)
        row = rows[t] = dict(reason=reason)
        if delta is None:
            continue
        mark = air.scheduled(delta, False)
        airport = t + timedelta(minutes=delta)
        minute = t + timedelta(minutes=mark)
        require(airport not in used_airport and minute not in used_station and abs(mark-delta) <= 5,
                "Reused or distant time")
        used_airport.add(airport)
        used_station.add(minute)
        row.update(airport_min=delta, station_min=mark)
        candidates = station.get(minute, [])
        if not air.usable(candidates):
            row.update(reason="station")
            continue
        stamp, receipt, value = max(candidates, key=lambda r: r[1])
        row.update(a=speed / KMH, b=value / KMH, minutes=abs(delta-mark),
                   station_utc=stamp.isoformat(), station_receipt=receipt.isoformat())
    return rows


def history(training):
    by_hour = {h: [] for h in model.base.HOURS}
    for t, r in training.items():
        require(coast.START <= t < coast.START + 4*model.WEEK, "Training date outside October issues")
        if r["reason"] == "matched":
            by_hour[t.hour].append(r["a"] - r["b"])
    require(min(map(len, by_hour.values())) >= 20, "Insufficient paired history")
    return dict(constant=mean(v for group in by_hour.values() for v in group),
                hour={h: mean(group) for h, group in by_hour.items()},
                counts={h: len(group) for h, group in by_hour.items()})


def models(xy, screen):
    study = checked_report(source.ROOT, "transfer", contrast.REPORT)
    for name in ("exposure", "exposure_study"):
        require(source.sha(Path(__file__).with_name(name + ".py")) == study["code_sha256"][name],
                "Review feature or model changes")
    fold = study["studies"]["six"]["folds"]["south"]
    require(fold["donors"] == ["PLAYASROSARITO", "SANQUINTIN", "SAN_FELIPE"], "Wrong donors")
    profiles, maps = exposure.geography(coast.MAPS, xy)
    require(all(v == study["panels"][B][k] for k, v in profiles[B].items())
            and all(profiles[k]["center_m"] == screen["siting"][k]["surface"] for k in xy),
            "Profile drift")
    return profiles, maps, fold["models"]


def predict(weather, profiles, fits, local):
    x, y = [model.features(weather, profiles[k]) for k in (A, B)]
    require(model.predict(fits["direction"], x) == model.predict(fits["direction"], y),
            "A site-blind prediction separated the pair")
    gap = dict(shared=0., constant=local["constant"], hour=local["hour"][weather["valid"].hour])
    outside = {}
    for key, prefix in (("both", ""), ("opposite", "reverse_")):
        fit = fits[key]
        gap[key] = model.predict(fit, x) - model.predict(fit, y)
        outside[key] = any(not fit["minimum"][term] <= features[term] <= fit["maximum"][term]
                           for features in (x, y) for term in (prefix+"hill", prefix+"sea"))
    return dict(gap=gap, outside=outside)


def signed(x):
    return 1 if x > 1e-9 else -1 if x < -1e-9 else 0


def large(x):
    return signed(x) if abs(x) >= 2 else 0


def threshold(a, b):
    """Which report alone exceeds 9 mph, and does the split persist at both extremes?"""
    if a > 9 >= b:
        return "airport", a - HALF_KNOT > 9
    if b > 9 >= a:
        return "smn", a + HALF_KNOT <= 9
    return "neither", False


def case(targets, predictions, reports, exact):
    """Average complete predictions, then check the daily paired support."""
    require(len(targets) in (1, 24), "Wrong target count")
    if len(targets) == 24:
        require(targets[0].weekday() in (0, 3) and targets[0].hour == 16 and
                all(t == targets[0] + timedelta(days=i//8, hours=i%8) for i, t in enumerate(targets)),
                "Wrong three-day calendar")
    guesses = {k: mean(predictions[t]["gap"][k] for t in targets) for k in METHODS}
    support = []
    for i in range(0, len(targets), 8):
        block = targets[i:i+8]
        group = [reports[t] for t in block if reports[t]["reason"] == "matched"
                 and (not exact or reports[t]["minutes"] == 0)]
        if len(group) < min(len(block), 6):
            return None
        support.append(group)

    def difference(shift):
        return mean(mean(max(0., r["a"] + shift) - r["b"] for r in day) for day in support)

    gap = difference(0.)
    require(all(map(isfinite, (gap, *guesses.values()))), "Invalid comparison")
    first = support[0][0]
    return dict(actual=gap, gap=guesses, complete=sum(map(len, support)) == len(targets),
                robust=bool(large(gap)) and large(difference(-HALF_KNOT)) == large(difference(HALF_KNOT)),
                straddles=threshold(first["a"], first["b"])[0] != "neither" if len(targets) == 1 else None)


def score(rows, method):
    comparisons = [(r["gap"][method], r["actual"]) for r in rows]
    errors = [p - y for p, y in comparisons]
    return dict(method=method, mae=round(mean(map(abs, errors)), 4) if errors else "",
                bias=round(mean(errors), 4) if errors else "",
                right=sum(signed(p)*signed(y) == 1 for p, y in comparisons),
                wrong=sum(signed(p)*signed(y) == -1 for p, y in comparisons),
                forecast_tie=sum(signed(p) == 0 for p, y in comparisons),
                calls=sum(bool(large(p)) for p, y in comparisons),
                confirmed=sum(large(p)*large(y) == 1 for p, y in comparisons))


def summarize(weeks, predictions, reports, exact, duration):
    groups = []
    for init in weeks:
        targets = [init + timedelta(days=d, hours=h) for d in range(7) for h in model.base.HOURS]
        if duration == 1:
            groups.extend([t] for t in targets)
        else:
            groups.extend((targets[:24], targets[24:48]))
    rows = [r for g in groups if (r := case(g, predictions, reports, exact)) is not None]
    meta = dict(clock="exact" if exact else "scheduled", targets=duration,
                week=weeks[0].date().isoformat() if len(weeks) == 1 else "all",
                possible=len(groups), paired=len(rows))
    obs = dict(**meta, complete=sum(r["complete"] for r in rows),
               airport_higher=sum(signed(r["actual"]) == 1 for r in rows),
               smn_higher=sum(signed(r["actual"]) == -1 for r in rows),
               ties=sum(signed(r["actual"]) == 0 for r in rows),
               airport_by_2=sum(large(r["actual"]) == 1 for r in rows),
               smn_by_2=sum(large(r["actual"]) == -1 for r in rows),
               robust_2=sum(r["robust"] for r in rows),
               straddles_9=sum(r["straddles"] for r in rows) if duration == 1 else "",
               mean_abs=round(mean(abs(r["actual"]) for r in rows), 4) if rows else "")
    return obs, [dict(**meta, **score(rows, k)) for k in METHODS]


def diagnostics(predictions, reports):
    """Follow-up on report resolution and the different numbers of zero speeds."""
    for exact in (False, True):
        kept = {t: r for t, r in reports.items() if r["reason"] == "matched"
                and (not exact or r["minutes"] == 0)}
        for positive in (False, True):
            times = [t for t, r in kept.items() if not positive or min(r["a"], r["b"]) > 0]
            rows = [case([t], predictions, reports, exact) for t in times]
            splits = [threshold(kept[t]["a"], kept[t]["b"]) for t in times]
            yield dict(clock="exact" if exact else "scheduled", subset="positive" if positive else "all",
                       paired=len(rows), airport_zero=sum(kept[t]["a"] == 0 for t in times),
                       smn_zero=sum(kept[t]["b"] == 0 for t in times),
                       gap_2=sum(bool(large(r["actual"])) for r in rows),
                       straddles_9=sum(r["straddles"] for r in rows),
                       airport_only_above_9=sum(side == "airport" for side, _ in splits),
                       smn_only_above_9=sum(side == "smn" for side, _ in splits),
                       robust_split_9=sum(stable for _, stable in splits),
                       **{k+"_mae": score(rows, k)["mae"] for k in METHODS},
                       **{k+"_outside": sum(predictions[t]["outside"][k] for t in times)
                          for k in ("both", "opposite")},
                       **{"minute_"+str(m): sum(kept[t]["minutes"] == m for t in times)
                          for m in range(6)})


def run():
    require(contrast.text_hash(Path(__file__).with_name("shared_cell_design.md")) == DESIGN,
            "Study plan changed")
    air.design()
    screen = checked_report(air.ROOT, "coverage", SCREEN)
    uri = (collect.HOME / "wind.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        panel, held, receipts = coast.inputs(db)
        require(not set(held).intersection({A, B, "PLAYASROSARITO", "SANQUINTIN", "SAN_FELIPE"}),
                "Station hold affects the study")
        heights, cells = coast.positions(db, panel, held, receipts)
        heights.update(air.catalog(db, panel, receipts))
        select_pair(screen, cells)
        xy = {k: (panel[k]["lat"], panel[k]["lon"]) for k in (A, B)}
        require(all(heights[k] == screen["siting"][k]["catalog"] for k in xy), "Elevation drift")
        airports, records = air.read_airports(db)
        indexed = air.index_reports(airports[A])
        station = station_index(db, receipts, panel[B])
    weather, issues = forecasts(xy, cells[A])
    train = match([t for t, w in weather.items() if w["init"] in TRAIN], indexed, station)
    local = history(train)
    profiles, maps, fits = models(xy, screen)
    predictions = {t: predict(w, profiles, fits, local) for t, w in weather.items() if w["init"] in TEST}
    require(len(predictions) == 168 and len(train) == 224, "Incomplete study")
    reports = match(predictions, indexed, station)
    observed, scores = [], []
    for exact, duration, weeks in product((False, True), (1, 24), (TEST, *((t,) for t in TEST))):
        row, metrics = summarize(weeks, predictions, reports, exact, duration)
        observed.append(row)
        scores.extend(metrics)
    with closing(sqlite3.connect(uri, uri=True)) as db:
        require(collect.holds(db) == held, "Review changed holds")
    names = ("shared_cell", "airport_screen", "station_screen", "collect", "exposure",
             "exposure_study", "exposure_sources", "evaluate", "acquire", "prospective")
    return dict(design=DESIGN, screen=SCREEN, transfer=contrast.REPORT,
                receipts=receipts+records, issues=issues, geography=maps, holds=sorted(held),
                separation_km=distance(xy[A], xy[B]), cell=cells[A], profiles=profiles,
                code={k: contrast.text_hash(Path(__file__).with_name(k + ".py")) for k in names},
                software={k: version(k) for k in ("pillow", "numpy", "shapely", "pyshp")},
                training={t.isoformat(): r for t, r in train.items()}, local=local,
                test={t.isoformat(): dict(report=reports[t], **p) for t, p in predictions.items()},
                observed=observed, scores=scores, diagnostics=list(diagnostics(predictions, reports)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--save", action="store_true")
    action.add_argument("--verify", action="store_true")
    tables = ("observed", "scores", "diagnostics")
    action.add_argument("--csv", choices=tables)
    args = parser.parse_args()
    report = run()
    if args.save:
        ROOT.mkdir(exist_ok=True, parents=True)
        print("Private report", stability.save(ROOT, report).name)
    elif args.csv:
        print(contrast.table(report[args.csv]), end="")
    else:
        for key in tables:
            if args.verify:
                path = Path(__file__).with_name("summary") / ("shared_" + key + ".csv")
                require(path.read_text(encoding="utf-8") == contrast.table(report[key]), "Changed " + key)
            print(key, len(report[key]), "rows")
            print(contrast.table([r for r in report[key] if r.get("week", "all") == "all"]), end="")
