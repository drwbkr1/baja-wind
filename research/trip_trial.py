"""Recheck a fixed autumn wind move with travel details, a later issue, or both."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
import json
from math import ceil, floor, isclose
from pathlib import Path
import subprocess

from collect import require
from evaluate import distance
from outlook import digest
import drive_study as drive
import stability

DESIGN = "8b34ff2906fa99432279ff3613fa0ba4857dbc5f092262ae63e3264d1f3af4a9"
SUMMARY = Path(__file__).with_name("summary")
KEY = ("week_utc", "starts", "radius_km", "extra_km", "setup")
FIELDS = (*KEY, "origins", "move", "pairs", "across", "warning", "weather_pass", "conditional",
          "travel_pass", "both_pass", "travel_only", "weather_only", "either", "joint_only",
          "restored", "across_short", "distance_short", "hours_short", "repeat")
CLOCK_CHANGE = datetime(2026, 11, 1, 9, tzinfo=timezone.utc)


def score(run, site, dates):
    """Independent fixed offsets for the October and November 2026 panel only."""
    init = datetime.fromisoformat(run["init"])
    grid = run["data"][site["id"]]
    days = {d: [] for d in dates}
    for lead, (v, g) in enumerate(zip(grid["speed"], grid["gust"], strict=True)):
        utc = init + timedelta(hours=lead)
        local = utc - timedelta(hours=8 if site["state"] == "BC" and utc >= CLOCK_CHANGE else 7)
        if local.date() in days:
            value = 100-min(75, 5*max(0, v/1.609344-5))-min(25, max(0, g/1.609344-15))
            days[local.date()].append((local.hour, value))
    day_scores, general, slots = [], [], []
    for d, hours in days.items():
        day = [(h, v) for h, v in hours if 9 <= h < 17]
        other = [v for h, v in hours if h < 9 or h >= 17]
        repeated = site["state"] == "BC" and d == CLOCK_CHANGE.date()
        require([h for h, _ in day] == list(range(9, 17)) and len(other) == 16+repeated, "Local clock mismatch")
        day_scores.append(sum(v for _, v in day)/8)
        general.append(.75*day_scores[-1]+.25*sum(other)/len(other))
        slots.append([h for h, v in day if v >= 80])
    return dict(cell=(grid["lat"], grid["lon"]), daily=day_scores, daytime=sum(day_scores)/len(dates),
                general=sum(general)/len(dates), hours=sum(map(len, slots)), first=slots[0])


def outcome(home, away, km, hour=9):
    gain = away["daytime"]-home["daytime"]
    changes = [b-a for a, b in zip(home["daily"], away["daily"], strict=True)]
    delta = away["hours"]-home["hours"]
    net = delta-sum(h < hour for h in away["first"])
    short = gain < 15+.05*km
    passed = (home["daytime"] < 80 and away["daytime"] >= 60 and not short and
              away["general"]-home["general"] >= 10 and net >= len(changes) and
              sum(x >= 10 for x in changes) > len(changes)/2 and min(changes) >= -10)
    return dict(passed=passed, net=net, short=short, late=delta-len(away["first"]))


def opening(origin, scores, sites, radius):
    def xy(k):
        return sites[k]["lat"], sites[k]["lon"]
    ranked = []
    available = False
    for k, site in sites.items():
        km = distance(xy(origin), xy(k))
        if (site["fee_status"] not in ("free_verified", "free_reported") or km > radius or
                scores[k]["cell"] == scores[origin]["cell"]):
            continue
        available = True
        if outcome(scores[origin], scores[k], km)["passed"]:
            ranked.append((-floor(scores[k]["daytime"]-.05*km+.5), km, k))
    if not ranked:
        return ("stay" if available else "watch"), None, None
    _, km, key = min(ranked)
    return "move", key, km


def classify(travel, weather, joint):
    if joint:
        return "both_pass"
    if not travel and not weather:
        return "either"
    if not travel:
        return "travel_only"
    return "joint_only" if weather else "weather_only"


def confirm(check, result, unknown=False):
    status = "short" if not result["passed"] else "conditional" if unknown and result["late"] < 3 else "enough"
    require(check["outcome"] == status and check["net"] == result["net"] and
            check["low"] == (result["late"] if unknown else result["net"]), "Travel result mismatch")


def weekly(data, report):
    sites = {s["id"]: s for s in data["sites"]}
    require(len(sites) == 23 and len(report) == 32 and all(s["coast"] in ("Pacific", "Gulf") and
            s["review"] == "check_local" and s["kind"] in ("dispersed", "campground") for s in sites.values()),
            "Unexpected panel")
    groups = defaultdict(Counter)
    pairs = defaultdict(set)
    for w, week in enumerate(data["weeks"]):
        for i in range(0, 8, 2):
            run, update = week[i:i+2]
            block = report[4*w+i//2]
            init = datetime.fromisoformat(run["init"])
            require((run["init"], update["init"]) == (block["init"], block["next"]) and
                    datetime.fromisoformat(update["init"])-init == timedelta(hours=12), "Wrong issues")
            dates = [init.date()+timedelta(days=n) for n in (1, 2, 3)]
            first, second = [{k: score(r, s, dates) for k, s in sites.items()} for r in (run, update)]
            require(all(first[k]["cell"] == second[k]["cell"] for k in sites), "Changed grid")
            pending = {(s, r) for s in sites for r in drive.RADII}
            for row in block["rows"]:
                a, radius = row["origin"], row["radius"]
                pending.remove((a, radius))
                key = (week[0]["init"][:10], "mon" if i == 0 else "tue-thu", radius)
                kind, b, km = opening(a, first, sites, radius)
                require(row["kind"] == kind and row.get("destination") == b, "Opening pick mismatch")
                for extra, hour in drive.TESTS:
                    groups[(*key, extra, hour)]["origins"] += 1
                if not b:
                    continue
                require([datetime.strptime(d, "%b %d, %Y").date() for d in row["dates"]] == dates and
                        isclose(km, row["km"]) and row["hours"] == first[b]["hours"]-first[a]["hours"] and
                        isclose(row["gain"], first[b]["daytime"]-first[a]["daytime"]), "Saved drive mismatch")
                weather = outcome(second[a], second[b], km)
                confirm(row["weather"], weather, True)
                across = sites[a]["coast"] != sites[b]["coast"]
                for (extra, hour), test in zip(drive.TESTS, row["trials"], strict=True):
                    group = (*key, extra, hour)
                    pairs[group].add((first[a]["cell"], first[b]["cell"]))
                    road = ceil(km)+extra
                    require((road, hour) == (test["km"], test["hour"]), "Trial assumptions changed")
                    travel = outcome(first[a], first[b], road, hour)
                    joint = outcome(second[a], second[b], road, hour)
                    confirm(test["travel"], travel)
                    require((test["joint"] is None) == row["warning"], "Alert handling mismatch")
                    if not row["warning"]:
                        confirm(test["joint"], joint)
                    t, f, j = travel["passed"], weather["passed"], joint["passed"]
                    counts = groups[group]
                    counts[classify(t, f, j)] += 1
                    counts.update(move=1, across=across, warning=row["warning"], weather_pass=f,
                                  conditional=f and weather["late"] < 3, travel_pass=t, restored=j and not t,
                                  across_short=across and not j, distance_short=joint["short"],
                                  hours_short=joint["net"] < 3, repeat=t and j)
            require(not pending, "Incomplete openings")
    with (SUMMARY/"drives.csv").open(encoding="utf-8", newline="") as stream:
        previous = {tuple(r[k] for k in KEY): r for r in csv.DictReader(stream)}
    require(len(previous) == len(groups) == 128, "Incomplete comparison")
    for key, counts in sorted(groups.items()):
        old = previous[tuple(map(str, key))]
        require(all(int(old[src]) == counts[k] for src, k in (("origins", "origins"), ("move", "move"),
                    ("lead_pass", "travel_pass"), ("lead_repeat", "repeat"))), "Drive baseline changed")
        counts["pairs"] = len(pairs[key])
        yield {**dict(zip(KEY, key)), **{k: counts[k] for k in FIELDS[len(KEY):]}}


def run():
    spec = Path(__file__).with_name("trial_design.md").read_text(encoding="utf-8")
    require(digest(spec.encode()) == DESIGN, "Trial design changed")
    manifest, data = drive.inputs()
    raw = subprocess.run(["node", str(Path(__file__).with_suffix(".js"))],
                         input=json.dumps(dict(**data, tests=drive.TESTS), allow_nan=False).encode(),
                         capture_output=True, check=True, timeout=120)
    blocks = json.loads(raw.stdout)
    code = {k: digest(Path(__file__).with_name(k).read_bytes()) for k in ("trip_trial.py", "trip_trial.js")}
    return dict(design=DESIGN, manifest=manifest, code=code, blocks=blocks, rows=list(weekly(data, blocks)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--verify", action="store_true")
    action.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = run()
    output = drive.table(report["rows"], FIELDS)
    if args.verify:
        require((SUMMARY/"trip_trial.csv").read_text(encoding="utf-8") == output, "Trial tables differ")
        print("All 128 weekly comparisons match the published trials and the earlier drive baseline")
    elif args.save:
        folder = drive.OUTPUT.parent/"trip-trial-v1"
        folder.mkdir(exist_ok=True, parents=True)
        print("Private report", stability.save(folder, report).name)
    else:
        print(output, end="")
