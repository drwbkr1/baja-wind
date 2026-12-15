"""Replay distance cutoffs against screened and optimistic graph assumptions, offline."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from math import floor
from pathlib import Path
import subprocess

from collect import require
import detour
from outlook import digest
import road_choices as previous
import stability

DESIGN = "61cb6d9ecd743a93d0ed218fe143134c415cdd50c5135b97508db005e806d6a1"
GRAPH = "415d1df1cdcd826a2afb31fc9a296d8a0bde329f9f2531f169beaf9858f65f42"
FIVE = "8e79a7f5dce100a021ea0e9e3cc9ee03faae86c6b132aec245094de3f3622d94"
PAIRED = ("starts", "neither", "three_only", "five_only", "different", "same", "unknown", "new_over", "cleared")
OUTPUT = previous.drive.OUTPUT.parent/"detours-v1"
SUMMARY = previous.trial.SUMMARY
PROFILES = ("screen", "wide", "tight")
FIELDS = ("week_utc", "starts", "origins", "move", "choices",
          *(p+"_"+s for p in PROFILES for s in ("missing", "over", "within")),
          "common", "split", "lead_over", "every_over", "lead_split")
SUPPORT = ("starts", "choices", "distinct", "screen_over", "wide_over", "tight_over", "split",
           "max_wide_repeats", "wide_weeks")


def shortcuts(sources, rebuild):
    raw = (OUTPUT/("replay-"+GRAPH[:20]+".json")).read_bytes()
    require(digest(raw) == GRAPH, "Different shortcut snapshot")
    report = json.loads(raw)
    sites = {k: dict(state=s, lat=x, lon=y) for k, (s, x, y) in report["pins"].items()}
    if rebuild:
        regenerated = detour.build(previous.SNAPSHOT, sites)
        require(regenerated["states"] == report["states"], "Shortcut graphs differ")
    return report, detour.check(report, sites, sources)


def thresholds(screen, tight, wide):
    if screen is not None:
        require(tight is not None and tight <= screen+detour.EPS, "Lost a screened trip")
    if tight is not None:
        require(wide is not None and wide <= tight+detour.EPS, "Lost a shortcut")
    return {p: None if v is None else floor(v) for p, v in zip(PROFILES, (screen, wide, tight))}


def judge(lengths, limit):
    states = {p: "missing" if v is None else "over" if v > limit else "within" for p, v in lengths.items()}
    states["split"] = states["screen"] == "over" and states["wide"] == "within"
    return states


def count(openings):
    c = Counter()
    for choices in openings:
        c.update(origins=1, move=bool(choices), choices=len(choices))
        if not choices:
            continue
        c.update(lead_over=choices[0]["wide"] == "over", every_over=all(d["wide"] == "over" for d in choices),
                 lead_split=choices[0]["split"])
        for d in choices:
            for p in PROFILES:
                c[p+"_"+d[p]] += 1
            c.update(common=d["screen"] != "missing" and d["wide"] != "missing", split=d["split"])
    return {k: c[k] for k in FIELDS[2:]}


def summarize(blocks, distances):
    rows, details = [], []
    for i in range(0, len(blocks), 4):
        monday = datetime.fromisoformat(blocks[i]["init"])
        require(monday.weekday() == 0, "Expected Monday")
        for starts, dates in (("mon", [0]), ("tue-thu", [1, 2, 3])):
            openings = []
            for j in dates:
                block = blocks[i+j]
                require(datetime.fromisoformat(block["init"]) == monday+timedelta(days=j), "Mismatched dates")
                for opening in block["openings"]:
                    flags = []
                    for drive in opening["drives"]:
                        pair = opening["origin"], drive["id"]
                        limit = drive["bounds"]["limit"]
                        outcome = judge(distances[pair], limit)
                        flags.append(outcome)
                        details.append(dict(pair=pair, issue=block["init"], week=monday.date().isoformat(),
                                            starts=starts, limit=limit, outcome=outcome, gain=drive["gain"],
                                            km=drive["km"], distances=distances[pair]))
                    openings.append(flags)
            rows.append(dict(week_utc=monday.date().isoformat(), starts=starts, **count(openings)))
    return rows, details


def support(details):
    for starts in ("mon", "tue-thu", "all"):
        items = [d for d in details if starts == "all" or d["starts"] == starts]
        by_pair = Counter(d["pair"] for d in items if d["outcome"]["wide"] == "over")
        over = {p+"_over": len({d["pair"] for d in items if d["outcome"][p] == "over"}) for p in PROFILES}
        yield dict(starts=starts, choices=len(items), distinct=len({d["pair"] for d in items}), **over,
                   split=len({d["pair"] for d in items if d["outcome"]["split"]}),
                   max_wide_repeats=max(by_pair.values(), default=0),
                   wide_weeks=len({d["week"] for d in items if d["outcome"]["wide"] == "over"}))


def five_days(edges, manifest):
    """Run the home screen duration. Reconstruct every local day and wind choice independently."""
    import math
    source, data = previous.drive.inputs()
    require(source == manifest, "Different forecast inputs for five dates")
    sites = {s["id"]: s for s in data["sites"]}
    # Ask only for the wind order and full precision cutoff. No road km are supplied.
    raw = subprocess.run(["node", str(Path(previous.__file__).with_suffix(".js"))],
                         input=json.dumps(dict(**data, days=5, links=list(edges)), allow_nan=False).encode(),
                         capture_output=True, check=True, timeout=120)
    blocks = json.loads(raw.stdout)["blocks"]
    runs = [week[i] for week in data["weeks"] for i in (0, 2, 4, 6)]
    for block, run in zip(blocks, runs, strict=True):
        require(block["init"] == run["init"], "Wrong issue")
        start = datetime.fromisoformat(run["init"]).date()
        dates = [start+timedelta(days=i) for i in range(1, 6)]
        scores = {k: previous.trial.score(run, s, dates) for k, s in sites.items()}
        pending = set(sites)
        for opening in block["openings"]:
            a = opening["origin"]
            pending.remove(a)
            require([datetime.strptime(d, "%b %d, %Y").date() for d in opening["dates"]] == dates,
                    "Different five-day dates")
            actual = (opening["kind"], [d["id"] for d in opening["drives"]])
            require(previous.qualification(sites, scores, a, edges) == actual, "Different five-day ranking")
            for d in opening["drives"]:
                b = d["id"]
                limit = d["bounds"]["limit"]
                gain = scores[b]["daytime"]-scores[a]["daytime"]
                require(math.isclose(d["km"], edges[a, b]["direct_km"]) and math.isclose(d["gain"], gain)
                        and 15+.05*limit <= gain < 15+.05*(limit+1), "Different five-day cutoff")
        require(not pending, "Missing five-day opening")
    return blocks


def paired(three, five, distances):
    counts = {"mon": Counter(), "tue-thu": Counter()}
    for old, new in zip(three, five, strict=True):
        require(old["init"] == new["init"], "Different issues")
        c = counts["mon" if datetime.fromisoformat(old["init"]).weekday() == 0 else "tue-thu"]
        for a, b in zip(old["openings"], new["openings"], strict=True):
            require(a["origin"] == b["origin"], "Different origin")
            x, y = a["drives"], b["drives"]
            if not x or not y:
                c["three_only" if x else "five_only" if y else "neither"] += 1
            elif x[0]["id"] != y[0]["id"]:
                c["different"] += 1
            else:
                c["same"] += 1
                dist = distances[a["origin"], x[0]["id"]]
                flags = tuple(judge(dist, d[0]["bounds"]["limit"])["wide"] for d in (x, y))
                if "missing" in flags:
                    c["unknown"] += 1
                elif flags[0] != flags[1]:
                    c["new_over" if flags[1] == "over" else "cleared"] += 1
    return [dict(starts=k, **{name: c[name] for name in PAIRED[1:]}) for k, c in counts.items()]


def run(rebuild=False):
    text = Path(__file__).with_name("detour_design.md").read_text(encoding="utf-8")
    require(digest(text.encode()) == DESIGN, "Diagnostic design changed")
    follow = Path(__file__).with_name("detour_five.md").read_text(encoding="utf-8")
    require(digest(follow.encode()) == FIVE, "Five-day comparison changed")
    base = previous.run()
    for name, fields, rows in (("road_choices", previous.FIELDS, base["rows"]),
                               ("road_support", previous.SUPPORT, base["support"])):
        require(previous.drive.table(rows, fields) == (SUMMARY/(name+".csv")).read_text(encoding="utf-8"),
                "Original study failed to reproduce")
    report, paths = shortcuts(base["receipts"], rebuild)
    original = previous.roads.panel(previous.roads.read_sites(previous.drive.REVIEW))
    require(len(original) == 23, "Unexpected historical comparison roster")
    for k, pin in detour.identity(original).items():
        require(report["pins"][k] == pin, "Changed endpoint")
    _, edges = previous.check_graph(original)
    distances = {k: thresholds(r["roads"].get("network_km"), *paths.get(k, (None, None)))
                 for k, r in edges.items()}
    three = base["playback"]["blocks"]
    five = five_days(edges, base["manifest"])
    rows, details = [], []
    support_rows = []
    for days, blocks in ((3, three), (5, five)):
        weeks, drives = summarize(blocks, distances)
        rows.extend(dict(days=days, **r) for r in weeks)
        details.extend(dict(days=days, **r) for r in drives)
        support_rows.extend(dict(days=days, **r) for r in support(drives))
    script = """
const P=require('./planner.js'), assert=require('node:assert/strict');
const rows=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
for(const {pair:[a,b],distances:d,limit,km,gain,outcome} of rows){
  const alt={id:b,km,gain,backtrack:false};
  assert.equal(P.roadLimit(alt),limit);
  assert.equal(P.detourRisk({[a+'|'+b]:[d.wide,d.screen]},a,alt),
               outcome.wide==='over'?'over':outcome.split?'split':null);
}
"""
    subprocess.run(["node", "-e", script], input=json.dumps(details, allow_nan=False).encode(),
                   cwd=Path(__file__).parent, check=True, timeout=60)
    code = {name: digest(Path(__file__).with_name(name).read_bytes())
            for name in ("detour_study.py", "detour.py", "road_choices.py")}
    return dict(design=DESIGN, shortcut_sha256=GRAPH, screen_sha256=base["graph"], receipts=base["receipts"],
                code={**base["code"], **code}, manifest=base["manifest"], rows=rows,
                follow=FIVE, support=support_rows, details=details, paired=paired(three, five, distances))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Reread the PBF geometry with Pyosmium")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="Save a private report only")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    study = run(args.rebuild)
    if args.save:
        print("Private report", stability.save(OUTPUT, study).name)
    for key, fields, name in (("rows", ("days", *FIELDS), "map_shortcuts"),
                              ("support", ("days", *SUPPORT), "map_shortcut_support"),
                              ("paired", PAIRED, "map_shortcut_pairs")):
        csv = previous.drive.table(study[key], fields)
        if args.verify:
            require((SUMMARY/(name+".csv")).read_text(encoding="utf-8") == csv, "Different "+name)
            print("Reproduced", name, len(study[key]), "rows")
        elif not args.save:
            print(csv, end="")
