"""Paired five-day station decisions on two issue dates. Offline development weeks only."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
from hashlib import sha256
import json
from math import fsum
import platform
import sqlite3

import collect
from collect import require, stamp
import local_hours as lh
from local_hours import HERE, table
import start_update as archive
from start_update import DAY, HOUR
import two_hours as two
import week_match as wm

ROOT = lh.ROOT.parent / "drive-update-v1"
DESIGN = "6b3295c5d5a7e244ae2c8edc56cb5dfbb28652ee05fe5b6ba393736bfbca91a1"
FROZEN = "bd68a377970b4445e7235051c39467f383ed50f17b328c2e06bc454a86699c95"
POLICIES = ("keep", "confirm", "replan")
CHANGES = (("confirm", "keep", "cancel"), ("replan", "confirm", "add"), ("replan", "keep", "change"))


def on_time(init, received, sector):
    require(sector in ("north","south"), "Unknown clock")
    cutoff = init + (16 if sector == "north" else 15)*HOUR
    return init + 6*HOUR <= received < cutoff


def tuesdays(db, index, xy):
    """Recheck the historical requests and operational December series before using direction."""
    historical, manifest = archive.load_updates(xy)
    dec = wm.LAST + DAY
    live = archive.archived_runs(db, index, collect.roster(db))
    timely = {str(init.date()):{s:on_time(init, live[init][0], s) for s in ("north","south")}
              for init in (wm.LAST,dec)}
    require(not any(any(v.values()) for v in timely.values()), "Revisit December availability")
    result = {}
    for monday in wm.WEEKS:
        tue = monday + DAY
        if tue == dec:
            body = archive.read_body(db, index, "ifs/" + stamp(tue))
            order, speeds = list(collect.roster(db)), live[tue][1]
        else:
            name, _ = archive.request(xy, tue)
            body = (archive.ROOT/name).read_bytes()
            receipt, = (r for r in manifest[1] if r["file"] == name)
            require(sha256(body).hexdigest() == receipt["sha256"], "Tuesday payload changed")
            order, speeds = sorted(lh.SECTORS), historical[tue]
        result[tue] = lh.validate(json.loads(body), tue, order)
        for k, grid in result[tue].items():
            require(grid["wind_speed_10m"] == speeds[k], "Tuesday speeds do not match the original series")
    return result, manifest, timely


def replace_wind(row, grid, profile):
    """init identifies the Monday plan. wind_init identifies the new weather, 24 hours newer."""
    require(not {"n","passed","y","mean"}.intersection(row), "Observed values in predictors")
    issue = row["init"] + DAY
    valid = row["valid"]
    lead = (valid - issue) // HOUR
    require(row["init"] in wm.WEEKS and 0 <= lead < 168 and valid == issue + lead*HOUR and
            grid["time"][lead] == valid.isoformat(timespec="minutes") and valid < archive.LOCK,
            "Wrong Tuesday lead or clock")
    r = dict(row, wind_init=issue, speed=grid["wind_speed_10m"][lead]/lh.KMH,
             angle=grid["wind_direction_10m"][lead])
    wind = lh.study.features(dict(r, init=issue), profile)
    r["x"] = {k:wind[k] if k in wind else v for k,v in row["x"].items()}
    require(set(row["x"]) - set(wind) == {"day", *(f"local{h}" for h in lh.HOURS)} and
            r["x"]["day"] == r["day"] and r["x"][f'local{r["hour"]}'] == 1,
            "Planned dates or model features changed")
    return r


def policies(old, new):
    original, revised = old >= 5-1e-10, new >= 5-1e-10
    return dict(keep=original, confirm=original and revised, replan=revised)


def decisions(original, updated, monday):
    """Reproduce the Monday means, changing only the wind and preserving each origin."""
    def calendar(rows):
        groups = defaultdict(dict)
        for r in rows:
            key = r["day"], r["hour"]
            group = groups[r["init"],r["station"]]
            require(key not in group, "Repeated hour")
            group[key] = r
        slots = {(d,h) for d in range(1,6) for h in lh.HOURS}
        require(set(groups) == {(w,k) for w in two.TEST for k in lh.SECTORS} and
                all(set(group) == slots for group in groups.values()), "Missing station hours")
        return groups

    earlier, later = calendar(original), calendar(updated)
    def estimate(points, case, label):
        w = case["init"]
        stay = points[w,case["origin"]].values()
        move = [r for (d,h),r in points[w,case["target"]].items() if d > 1 or h >= 12]
        require(len(move) == 37, "Wrong travel hours")
        return {m:fsum(r[label][m] for r in move)-fsum(r[label][m] for r in stay) for m in lh.METHODS}

    cases = []
    for old in monday:
        if old["init"] == wm.LAST:
            continue
        key = {k:old[k] for k in ("init","sector","origin","target")}
        require(all(estimate(earlier, old, label) == old[label] for label in wm.LABELS),
                "Original gain changed")
        new = {label:estimate(later, old, label) for label in wm.LABELS}
        choices = {label:{m:policies(old[label][m],new[label][m]) for m in lh.METHODS}
                   for label in wm.LABELS}
        cases.append(dict(**key, decisions=choices, monday=old, tuesday=new))
    require(len(cases) == 40, "Drive count changed")
    return cases


def prepare(db):
    require(sha256((HERE/"drive_update_design.md").read_text(encoding="utf8").encode()).hexdigest()
            == DESIGN, "Drive update design changed")
    original, monday, meta = wm.prepare(db)
    require(meta["prediction_digest"] == wm.FROZEN, "Original predictions changed")
    xy, _, profiles, _ = lh.sources()
    grids, records, timely = tuesdays(db, meta["inputs"], xy)
    updated = []
    for row in original:
        k = row["station"]
        grid = grids[row["init"]+DAY][k]
        if row["init"] == wm.LAST:
            lead = (row["valid"]-wm.LAST-DAY)//HOUR
            require(0 <= lead < 168 and grid["time"][lead] == row["valid"].isoformat(timespec="minutes"),
                    "Invalid December availability panel")
            continue
        r = replace_wind(row, grid, profiles[k])
        for label, name in zip(wm.LABELS, ("six","omit"), strict=True):
            r[label] = wm.probabilities(r, meta["models"][name])
            for rate in ("local_rate","donor_rate"):
                require(r[label][rate] == row[label][rate], "Hourly reference changed")
        require(r["sector"] == "north" or r["prob"] == r["omit"], "Southern fit changed")
        updated.append(r)
    original = [r for r in original if r["init"] in two.TEST]
    cases = decisions(original, updated, monday)
    return original, updated, cases, dict(**meta, update_design=DESIGN, tuesdays=records, timely=timely)


def matched_hours(original, updated, metadata):
    """Only historical scheduled readings. The late pair has no evaluation labels here."""
    require(two.digest(original) == wm.EARLIER, "Historical predictors changed")
    readings = lh.observed(original, metadata["pilot"])
    require(two.projection(readings, "station valid n passed") == two.REPORTS, "Observation panel changed")
    index = {(r["station"],r["valid"]):r for r in updated}
    require(len(index) == len(readings) == 1200, "Mismatched update panel")
    return [dict(r, update=index[r["station"],r["valid"]]) for r in readings]


def travel(cases, hours, label, method):
    """Apply signed trip weights before assigning a shared missing reading its extremes."""
    size = len(cases)
    blocks = {}
    for week in {c["init"] for c in cases}:
        part = wm.intervals(r for r in hours if r["init"] == week)
        blocks.update({(week,k,t):v for (k,t),v in part.items()})
    result, weights = dict(starts=size), {}
    for policy in POLICIES:
        net = Counter()
        counts = dict(calls=0, met=0, short=0, unresolved=0, missed=0)
        for c in cases:
            trip = wm.weights([(c["origin"],c["target"])])
            coeff = {(c["init"],k,t):v for (k,t),v in trip.items()}
            low, high = wm.bounds(coeff, blocks)
            if c["decisions"][label][method][policy]:
                net.update(coeff)
                counts["calls"] += 1
                counts["met" if low >= 30 else "short" if high < 30 else "unresolved"] += 1
            else:
                counts["missed"] += low >= 30
        weights[policy] = net
        lo, hi = wm.bounds(net, blocks)
        result.update({policy+"_"+k:v for k,v in counts.items()})
        result[policy+"_low"], result[policy+"_high"] = lo/(6*size), hi/(6*size)
    for left, right, name in CHANGES:
        change = wm.difference(weights[left], weights[right])
        lo, hi = wm.bounds(change, blocks)
        delta = result[left+"_calls"] - result[right+"_calls"]
        result[name+"_low"], result[name+"_high"] = lo/(6*size), hi/(6*size)
        result[name+"_cost_low"], result[name+"_cost_high"] = (lo-30*delta)/(6*size), (hi-30*delta)/(6*size)
    return result


def accuracy(group, label, method):
    complete = [r for r in group if r["n"] == 6]
    stats = dict(hours=len(group), complete=len(complete), missing_reports=sum(6-r["n"] for r in group))
    for key in ("monday","tuesday"):
        loss = [lh.brier(r,(r if key=="monday" else r["update"])[label][method]) for r in complete]
        stats[key+"_brier"] = fsum(loss)/len(loss) if loss else None
    return stats


def summarize(hours, cases):
    totals, pair_rows = [], []
    pairs = sorted({tuple(sorted((c["origin"],c["target"]))) for c in cases})
    for sector, pair in [(s,None) for s in wm.SECTORS] + [(lh.SECTORS[a],(a,b)) for a,b in pairs]:
        def inside(row):
            if pair:
                if "station" in row:
                    return row["station"] in pair
                return {row["origin"],row["target"]} == set(pair)
            return sector == "all" or row["sector"] == sector

        for w in (None,) if pair else (None,*two.TEST):
            group = [r for r in hours if inside(r) and (w is None or r["init"] == w)]
            trips = [c for c in cases if inside(c) and (w is None or c["init"] == w)]
            for label in wm.LABELS if sector == "north" and not pair else ("prob",):
                for method in lh.METHODS:
                    row = dict(issue="all" if w is None else str(w.date()), sector=sector,
                               donors="all" if label == "prob" else "omit_cabo_pulmo", method=method,
                               **accuracy(group,label,method), **travel(trips,group,label,method))
                    if pair:
                        pair_rows.append(dict(a=pair[0], b=pair[1], **row))
                    else:
                        totals.append(row)
    return dict(results=totals, pairs=pair_rows)


def check_previous(rows):
    keys = ("issue","sector","donors","method")
    def key(row):
        return tuple(row[k] for k in keys)
    current = {key(r):r for r in rows if r["issue"] != "all"}
    with (HERE/"summary"/"week_match_weekly.csv").open(encoding="utf8") as stream:
        for prior in csv.DictReader(stream):
            if prior["method"] == "stay" or prior["issue"] == str(wm.LAST.date()):
                continue
            r = current.pop(key(prior))
            for k in ("calls","met","short","missed","unresolved"):
                require(r["keep_"+k] == int(prior[k]), "Monday decision changed")
            for k in ("starts","hours","complete","missing_reports"):
                require(r[k] == int(prior[k]), "Monday coverage changed")
            for new,old in (("keep_low","matched_low"),("keep_high","matched_high"),("monday_brier","brier")):
                require(format(r[new],".6f") == prior[old], "Monday gain or hourly error changed")
    require(not current, "Incomplete cross-check of Monday results")


def run():
    import numpy
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        original, updated, cases, meta = prepare(db)
    require(two.digest([original,updated,cases]) == FROZEN, "Changed update decisions before scoring")
    hours = matched_hours(original,updated,meta)
    results = summarize(hours,cases)
    check_previous(results["results"])
    require(two.digest([original,updated,cases]) == FROZEN, "Changed decisions during scoring")
    sources = ("drive_update.py","week_match.py","start_update.py","local_hours.py","two_hours.py",
               "wind.js","prospective.py","paired_errors.py","evaluate.py","sampling.py","collect.py",
               "acquire.py","exposure_sources.py","exposure.py","exposure_study.py","move_study.py","stability.py")
    detail = json.loads(json.dumps(dict(hours=hours, cases=cases),default=two.encode))
    return dict(**meta, updated_digest=FROZEN, python=platform.python_version(), numpy=numpy.__version__,
                hashes={k:lh.sha(HERE/k) for k in sources}, **detail, **results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = run()
    for kind, name in (("results","drive_update.csv"),("pairs","drive_update_pairs.csv")):
        path = HERE/"summary"/name
        data = table(report[kind])
        if args.verify or (args.save and path.exists()):
            require(path.read_text(encoding="utf8") == data, "Changed drive update results")
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as out:
                out.write(data)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        print("Private report",lh.stability.save(ROOT,report).name)
    print(table([r for r in report["results"] if r["sector"] == "all" and r["issue"] == "all"]),end="")


if __name__ == "__main__":
    main()
