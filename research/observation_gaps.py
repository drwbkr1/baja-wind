"""Locate gaps in paired wind coverage without scoring or exporting observations."""
import argparse
from contextlib import closing
from datetime import datetime
from itertools import combinations, product
import json
from pathlib import Path
import sqlite3

import collect
from collect import require
import drive_study as drive
from evaluate import distance
import nearby
from outlook import digest
import road_choices as choices
import stability
import station_screen as screen

DESIGN = "3edbe71b900c54dd7121b84bc7154f32ed07af45096fc299d136a34e56fe01d1"
SCREEN = "279d81e9da43f59ce0b0e120a96a41f4a52c395aef94b03554961655f816346d"
SETTINGS = ((10, True), (5, True), (25, True), (10, False), (25, False))
KEY = ("starts", "radius_km", "same_point", "budget")
FIELDS = (*KEY, "added", "area_pins", "tied_sets", "choices", "distinct", "neither", "one", "both",
          "paired", "complete", "mapped", "paired_distinct", "paired_weeks", "multi_openings")
FOLLOW = ("starts", "budget", "tie", "paired", "paired_distinct", "multi_openings",
          "after_travel", "trips_after", "multi_after", "mapped_after")
SUMMARY = Path(__file__).with_name("summary")
FULL = (True,)*24


def station_inputs():
    raw = (screen.ROOT/("screen-"+SCREEN[:20]+".json")).read_bytes()
    require(digest(raw) == SCREEN, "Different station inventory")
    saved = json.loads(raw)
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        panel, held, receipts = screen.inputs(db)
        require(held == saved["holds"] and [list(r) for r in receipts] == saved["receipts"],
                "Station inventory or receipt changed")
        _, cells = screen.positions(db, panel, held, receipts)
        for key, _, _, checksum in receipts:
            if key.startswith("obs/"):
                screen.payload(db, key, checksum)
    require({k: list(v) for k, v in cells.items()} == saved["cells"], "Station geography mismatch")
    require(any(r[0] == "ifs/2026-12-14T12:00:00" for r in receipts), "Missing common grid issue")
    require(screen.csv_output(saved, "stations") == (SUMMARY/"station_screen.csv").read_text(encoding="utf-8"),
            "Station screen differs")
    selected = {}
    for k, s in saved["screens"]["10"]["stations"].items():
        if s["state"] in ("reference", "candidate"):
            mask = saved["timing"][k]["mask"]
            require(not s["flags"] and k not in held and len(mask) == 448 and all(type(v) is bool for v in mask),
                    "Invalid station or availability mask")
            selected[k] = dict(xy=xy(panel[k]), cell=cells[k], group=s["group"], mask=mask)
    require(len(selected) == 7, "Unexpected station set")
    return selected


def xy(s):
    return s["lat"], s["lon"]


def trips():
    report = choices.run()
    for k, name, fields in (("rows", "road_choices", choices.FIELDS), ("support", "road_support", choices.SUPPORT)):
        require(drive.table(report[k], fields) == (SUMMARY/(name+".csv")).read_text(encoding="utf-8"),
                "Road study differs")
    manifest, data = drive.inputs()
    require(manifest == report["manifest"], "Different forecast inputs")
    camps = {s["id"]: s for s in data["sites"]}
    _, edges = choices.check_graph(camps)
    atlas, runs, cells = nearby.inputs()
    require(runs[0]["init"] == "2026-12-14T12:00:00Z", "Wrong December run")
    lookup = {s["id"]: s for s in atlas}
    for k, s in camps.items():
        require(xy(lookup[k]) == xy(s) and lookup[k]["precision"] == s["precision"], "Changed reference pin")
        require(all((r["data"][k]["lat"], r["data"][k]["lon"]) == cells[k]
                    for week in data["weeks"] for r in week), "Different camp grid")
    rows = []
    for block in report["playback"]["blocks"]:
        start = datetime.fromisoformat(block["init"]).date()
        day = (start-screen.START.date()).days
        require(0 <= day <= 52 and day % 7 < 4, "Outside observation clock")
        for o in block["openings"]:
            for d in o["drives"]:
                key = o["origin"], d["id"]
                rows.append(dict(day=day, pair=key, mapped=edges[key]["roads"]["status"] == "mapped"))
    require(len(rows) == 84 and len({(r["day"], r["pair"]) for r in rows}) == 84, "Missing or repeated choice")
    return camps, cells, rows, manifest


def covered(mask):
    require(len(mask) == 24, "Expected three eight-hour days")
    return all(sum(mask[i:i+8]) >= 6 for i in (0, 8, 16))


def potential(a, day, stations, radius, same):
    first = 8*(day+1)  # next local date, indexed on the station screen's fixed UTC clock
    eligible = []
    for s in stations.values():
        if distance(a["xy"], s["xy"]) > radius or (same and a["cell"] != s["cell"]):
            continue
        mask = s["mask"][first:first+24]
        if covered(mask):
            eligible.append(dict(s, mask=mask))
    return eligible


def overlap(left, right):
    best = 0
    for a, b in product(left, right):
        if a["group"] == b["group"] or a["cell"] == b["cell"] or distance(a["xy"], b["xy"]) <= 10:
            continue
        mask = [x and y for x, y in zip(a["mask"], b["mask"], strict=True)]
        if covered(mask):
            best = max(best, sum(mask))
    return int(bool(left))+int(bool(right)), best


def prepare(rows, camps, cells, stations, radius, same):
    # Each candidate instrument covers its own endpoint only. Precompute every pair state.
    sources = {k: dict(xy=xy(s), cell=cells[k], group=("new", k), mask=FULL) for k, s in camps.items()}
    prepared = []
    for r in rows:
        a, b = r["pair"]
        left, right = [potential(sources[k], r["day"], stations, radius, same) for k in (a, b)]
        table = {(i, j): overlap(left+([sources[a]] if i else []), right+([sources[b]] if j else []))
                 for i, j in product((False, True), repeat=2)}
        prepared.append(dict(r, table=table))
    return prepared


def outcomes(rows, added):
    for r in rows:
        a, b = r["pair"]
        endpoints, common = r["table"][a in added, b in added]
        yield dict(day=r["day"], pair=r["pair"], endpoints=endpoints, common=common, mapped=r["mapped"])


def score(matches):
    paired = [r for r in matches if r["common"]]
    return len({r["pair"] for r in paired}), len({r["day"]//7 for r in paired}), len(paired)


def choose(rows, candidates, budget):
    require(rows and all(r["day"] % 7 == 0 for r in rows), "Choose on Mondays only")
    best = None
    for n in range(budget+1):
        for added in combinations(sorted(candidates), n):
            objective = (*score(outcomes(rows, added)), -n)
            if best is None or objective > best:
                best, ties = objective, [added]
            elif objective == best:
                ties.append(added)
    return ties


def counts(matches):
    distinct, weeks, n = score(matches)
    seen, multiple = set(), set()
    for r in matches:
        if r["common"]:
            key = (r["day"], r["pair"][0])
            if key in seen:
                multiple.add(key)
            seen.add(key)
    return dict(choices=len(matches), distinct=len({r["pair"] for r in matches}),
                neither=sum(r["endpoints"] == 0 for r in matches), one=sum(r["endpoints"] == 1 for r in matches),
                both=sum(r["endpoints"] == 2 for r in matches), paired=n,
                complete=sum(r["common"] == 24 for r in matches),
                mapped=sum(bool(r["common"]) and r["mapped"] for r in matches),
                paired_distinct=distinct, paired_weeks=weeks, multi_openings=len(multiple))


def travel_choices(rows, manifest):
    """Follow-up only. Reuse the original noon +50 km test on every candidate."""
    original = drive.run()
    require(original["manifest"] == manifest, "Different drive panel")
    require(drive.table(list(drive.weekly(original["rows"]))) == (SUMMARY/"drives.csv").read_text(encoding="utf-8"),
            "Changed travel baseline")
    by_trip = {}
    for start in original["rows"]:
        if start["radius"] != 100:
            continue
        day = (datetime.fromisoformat(start["init"]).date()-screen.START.date()).days
        case, = [c for c in start["comparisons"] if (c["extra"], c["hour"]) == (50, 12)]
        for d in case["drives"]:
            by_trip[day, (start["origin"], d["id"])] = d["pass"]
    require(by_trip.keys() == {(r["day"], r["pair"]) for r in rows}, "Different trial candidates")
    return by_trip


def run():
    spec = Path(__file__).with_name("observation_design.md").read_text(encoding="utf-8")
    require(digest(spec.encode()) == DESIGN, "Coverage design changed")
    stations = station_inputs()
    camps, cells, rows, manifest = trips()
    results, detail, follow, alternatives = [], [], [], []
    passes = travel_choices(rows, manifest)
    for radius, same in SETTINGS:
        prepared = prepare(rows, camps, cells, stations, radius, same)
        mon = [r for r in prepared if r["day"] % 7 == 0]
        other = [r for r in prepared if r["day"] % 7 != 0]
        for budget in range(4 if (radius, same) == SETTINGS[0] else 1):
            ties = choose(mon, camps, budget)
            added = ties[0]
            for starts, group in (("mon", mon), ("tue-thu", other)):
                matches = list(outcomes(group, added))
                row = dict(starts=starts, radius_km=radius, same_point=int(same), budget=budget,
                           added=len(added), area_pins=sum(camps[k]["precision"] == "area" for k in added),
                           tied_sets=len(ties), **counts(matches))
                results.append(row)
                detail.append(dict(summary=row, selected=added, matches=matches))
                if budget >= 2:
                    for index, pins in enumerate(ties, 1):
                        subset = list(outcomes(group, pins))
                        before = counts(subset)
                        after = counts([r for r in subset if passes[r["day"], r["pair"]]])
                        audit = dict(starts=starts, budget=budget, tie=index, paired=before["paired"],
                                     paired_distinct=before["paired_distinct"], multi_openings=before["multi_openings"],
                                     after_travel=after["paired"], trips_after=after["paired_distinct"],
                                     multi_after=after["multi_openings"], mapped_after=after["mapped"])
                        follow.append(audit)
                        alternatives.append(dict(summary=audit, selected=pins))
    code = {name: digest(Path(__file__).with_name(name+".py").read_bytes()) for name in
            ("observation_gaps", "station_screen", "nearby", "road_choices", "drive_study", "evaluate")}
    return dict(design=DESIGN, screen=SCREEN, graph=choices.GRAPH, atlas=nearby.SNAPSHOT, manifest=manifest,
                code=code, detail=detail, rows=results, follow=follow, alternatives=alternatives)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--save", action="store_true")
    action.add_argument("--verify", action="store_true")
    action.add_argument("--travel", action="store_true")
    args = parser.parse_args()
    report = run()
    table = drive.table(report["rows"], FIELDS)
    follow = drive.table(report["follow"], FOLLOW)
    if args.verify:
        require((SUMMARY/"observation_gaps.csv").read_text(encoding="utf-8") == table, "Results changed")
        require((SUMMARY/"observation_travel.csv").read_text(encoding="utf-8") == follow, "Follow-up changed")
        print("All 16 observation coverage scenarios and six travel comparisons reproduced")
    elif args.save:
        folder = drive.OUTPUT.parent / "observation-gaps-v1"
        folder.mkdir(exist_ok=True, parents=True)
        print("Private report", stability.save(folder, report).name)
    elif args.travel:
        print(follow, end="")
    else:
        print(table, end="")
