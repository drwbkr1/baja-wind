"""Run a local three-day search through each archived autumn forecast. Offline only."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path
import subprocess

from collect import require
import drive_study as drive
from evaluate import distance
from outlook import digest
import stability

DESIGN = "3894dc28396be82e90606495496c40a6ab9526753e48b076c8db82f88335a4d3"
OUTPUT = stability.ROOT.parent / "local-picks-v1"
RADII = (100, 200)
FIELDS = ("monday_utc", "radius_km", "weight", "centers", "no_point", "one_point", "shared_only",
          "multiple", "north_multiple", "sets", "n")
SCORES = ("different", "in_top", "gap_sum", "hours_sum", "gain_three", "fewer", "lost_four")
COUNTS = ("transitions", "changed", "still_tied", "returned",
          *(label + "_" + field for label in ("next", "last", "friday") for field in SCORES))
COLUMNS = (*FIELDS, *COUNTS)


def validate(result, data):
    """Cross-check straight-line membership, forecast keys, dates, cells and leading scores."""
    sites = {s["id"]: s for s in data["sites"]}
    free = {k: s for k, s in sites.items()
            if s["shore"] == "beach" and s["fee_status"] in ("free_reported", "free_verified")}
    require(len(sites) == 23 and len(free) == 12 and len(result["weeks"]) == 8 and
            result["delay"] == 10 and result["cutoff"] == 80, "Unexpected replay settings")
    def xy(s):
        return s["lat"], s["lon"]
    cells = {}
    for block, week in zip(result["weeks"], data["weeks"], strict=True):
        monday = datetime.fromisoformat(week[0]["init"])
        dates = [(monday + timedelta(days=i)).date() for i in range(4, 7)]
        require([datetime.strptime(s, "%b %d, %Y").date() for s in block["dates"]] == dates,
                "Wrong weekend")
        frames = block["issues"]
        require(len(frames) == 8, "Incomplete week")
        for f, run in zip(frames, week, strict=True):
            require(f["init"] == run["init"] and set(f["forecasts"]) == set(free), "Forecast mismatch")
            seen = {}
            for k, values in f["forecasts"].items():
                cell = values["cell"]
                require(tuple(map(float, cell.split(","))) == xy(run["data"][k]) and
                        cells.setdefault(k, cell) == cell, "Inconsistent grid")
                require(all(type(values[field]) is int and 0 <= values[field] <= limit
                            for field, limit in (("score", 100), ("friday", 100), ("hours", 24))),
                        "Invalid score")
                require(seen.setdefault(cell, values) == values, "Shared forecasts disagree")
        pending = {(k, radius) for k in sites for radius in RADII}
        for row in block["searches"]:
            center, radius = row["center"], row["radius"]
            require((center, radius) in pending, "Duplicate or unknown center")
            pending.remove((center, radius))
            ids = sorted(k for k in free if distance(xy(sites[center]), xy(free[k])) <= radius)
            require(row["state"] == sites[center]["state"] and row["ids"] == ids and
                    row["points"] == sorted({cells[k] for k in ids}), "Search area mismatch")
            if len(row["points"]) < 2:
                require("leaders" not in row and "friday" not in row, "No distinct alternatives")
                continue
            def check_leader(frame, leader, metric):
                options = frame["forecasts"]
                require(leader in ids and options[leader][metric] == max(options[k][metric] for k in ids),
                        "Leader outside search or below top score")
            check_leader(frames[0], row["friday"], "friday")
            for frame, leader in zip(frames, row["leaders"], strict=True):
                check_leader(frame, leader, "score")
        require(not pending, "Missing center")


def run():
    spec = Path(__file__).with_name("local_picks_design.md").read_text(encoding="utf-8")
    require(digest(spec.encode()) == DESIGN, "Weekend design changed")
    manifest, data = drive.inputs()
    result = subprocess.run(["node", str(Path(__file__).with_suffix(".js"))],
                            input=json.dumps(data, allow_nan=False).encode(), capture_output=True,
                            check=True, timeout=120)
    report = json.loads(result.stdout)
    validate(report, data)
    report.update(inputs=manifest, design=DESIGN, code={name: digest(Path(__file__).with_name(name).read_bytes())
                  for name in ("local_picks.py", "local_picks.js")})
    return report


def score(row, issues):
    """Compare points, retaining displayed ties separately from a first-card change."""
    leads = row["leaders"]
    first = issues[0]["forecasts"]
    cells = [first[k]["cell"] for k in leads]
    totals = Counter(transitions=len(cells) - 1,
                     returned=int(cells[0] == cells[-1] and len(set(cells)) > 1))
    for i in range(1, len(cells)):
        if cells[i] != cells[i-1]:
            totals["changed"] += 1
            current = issues[i]["forecasts"]
            if current[leads[i-1]]["score"] == current[leads[i]]["score"]:
                totals["still_tied"] += 1
    for label, pick, end in (("next", leads[0], 1), ("last", leads[0], -1), ("friday", row["friday"], -1)):
        later = issues[end]["forecasts"]
        chosen, best = later[pick], later[leads[end]]
        points = best["score"] - chosen["score"]
        hours = best["hours"] - chosen["hours"]
        stats = dict(different=chosen["cell"] != best["cell"], in_top=points == 0, gap_sum=points,
                     hours_sum=hours, gain_three=hours >= 3, fewer=hours < 0,
                     lost_four=first[pick]["hours"] - chosen["hours"] >= 4)
        totals.update({label + "_" + k: int(v) for k, v in stats.items()})
    return totals


def weekly(report):
    for block in report["weeks"]:
        for radius in RADII:
            searches = [r for r in block["searches"] if r["radius"] == radius]
            multiple = [r for r in searches if len(r["points"]) > 1]
            sets = {}
            for row in sorted(multiple, key=lambda r: r["center"]):
                sets.setdefault(tuple(row["points"]), row)
            coverage = dict(monday_utc=block["issues"][0]["init"][:10], radius_km=radius,
                            centers=len(searches), no_point=sum(not r["points"] for r in searches),
                            one_point=sum(len(r["points"]) == 1 for r in searches),
                            shared_only=sum(len(r["points"]) == 1 and len(r["ids"]) > 1 for r in searches),
                            multiple=len(multiple), north_multiple=sum(r["state"] == "BC" for r in multiple),
                            sets=len(sets))
            for weight, rows in (("sets", sets.values()), ("centers", multiple)):
                totals = Counter()
                for r in rows:
                    totals.update(score(r, block["issues"]))
                yield dict(coverage, weight=weight, n=len(rows), **{k: totals[k] for k in COUNTS})


def table(report):
    return drive.table(weekly(report), COLUMNS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="Save the private replay locally")
    mode.add_argument("--verify", action="store_true", help="Check the published weekly comparison")
    args = parser.parse_args()
    result = run()
    rows = table(result)
    if args.save:
        OUTPUT.mkdir(exist_ok=True, parents=True)
        print("Private report", stability.save(OUTPUT, result).name)
    elif args.verify:
        path = Path(__file__).with_name("summary") / "local_picks.csv"
        require(path.read_text(encoding="utf-8") == rows, "Different weekly totals")
        print("All 32 weekly summaries match the archived forecasts")
    else:
        print(rows, end="")
