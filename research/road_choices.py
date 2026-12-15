"""Can the frozen offline road graph compare the wind picks? No road recommendations."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import csv
from datetime import datetime, timedelta
import json
from math import ceil, floor, isclose
from pathlib import Path
import subprocess
import sys

from collect import require
from outlook import digest
import drive_study as drive
import road_study as roads
import stability
import trip_trial as trial

DESIGN = "946507e733d2e1866e9283f0edd95127bd6502d25d486c67acf6a3e31de27545"
GRAPH = "425f4287180a00b973a334ad9ef7c1e0ebfe7ba5322389365e98d84fd1abea8a"
SNAPSHOT = roads.ROOT / "dec15"
ROSTER = drive.REVIEW.with_name("campsites-pre-access-20261215.csv")
PROFILES = ("roads", "include_tracks")
HOURS = (12, 15)
KEY = ("week_utc", "starts", "profile", "setup")
FIELDS = (*KEY, "origins", "move", "multiple", "candidates", "unmatched", "disconnected", "ford_sensitive",
          "mapped", "area", "surface_missing", "close_endpoints", "cell_pairs", "lead_mapped",
          "comparable", "all_mapped", "direct_pass", "plus50_pass", "graph_pass", "distance_short",
          "both_pass", "other_only", "shorter_equal_hours")
SUPPORT = ("starts", "profile", "candidates", "distinct", "unmatched", "disconnected", "ford_sensitive",
           "mapped", "mapped_uses", "most_used", "precise_mapped")


def check_graph(sites, rebuild=False):
    raw = (SNAPSHOT / "road-study-v1.json").read_bytes()
    require(digest(raw) == GRAPH, "Road snapshot changed")
    report = json.loads(raw)
    require(report["roster_sha256"] == digest(ROSTER.read_bytes()), "Wrong road roster")
    for code in roads.STATES:
        _, receipt = roads.verify(SNAPSHOT, code)
        require(receipt == report["states"][code]["source"], "Different state extract")
    if rebuild:
        with redirect_stdout(sys.stderr):
            rebuilt = roads.run(SNAPSHOT, ROSTER)
        for field in ("sites", "states", "pairs", "summary", "osm_version", "roster_sha256"):
            require(json.loads(json.dumps(rebuilt[field])) == report[field], "Graph failed to reproduce")
    prior = roads.panel(roads.read_sites(ROSTER))
    require(len(prior) == 24 and len(sites) == 23 and sites.keys() < prior.keys(), "Wrong camp set")
    for k, s in sites.items():
        require(all(s[f] == prior[k][f] for f in ("state", "lat", "lon", "precision", "coast")),
                "Road endpoint moved")
    pairs = {(r["origin"], r["destination"]): r for r in report["pairs"]}
    require(len(pairs) == len(report["pairs"]) == 92 and roads.summarize(report["pairs"]) == report["summary"],
            "Road pair coverage mismatch")
    eligible = {}
    for pair in roads.comparisons(sites):
        key = pair["origin"], pair["destination"]
        row = pairs[key]
        require(all(row[k] == v for k, v in pair.items()), "Different directed pair")
        require(all(row[p]["status"] in ("mapped", "unmatched_pin", "unconnected") for p in PROFILES),
                "Unexpected route state")
        require(all((row[p]["status"] == "mapped") == ("network_km" in row[p]) for p in PROFILES),
                "Missing or unexpected graph length")
        eligible[key] = row
    require(len(eligible) == 80, "Wrong number of eligible road links")
    return report, eligible


def lengths(direct, network):
    """Cost inputs in whole km. Never impute a disconnected trip."""
    if network is None:
        return None
    return ceil(direct), ceil(direct)+50, ceil(max(direct, network))


def compare(counts, choices):
    """One opening, wind order preserved. None means no measured graph length."""
    counts.update(origins=1, move=bool(choices), multiple=len(choices)>1, candidates=len(choices))
    if not choices or choices[0] is None:
        return
    lead = choices[0]
    others = [r for r in choices[1:] if r is not None]
    passing = [r for r in others if r["pass"]]
    counts.update(lead_mapped=1, comparable=bool(others), all_mapped=len(choices)>1 and None not in choices,
                  both_pass=lead["pass"] and bool(passing), other_only=not lead["pass"] and bool(passing),
                  shorter_equal_hours=lead["pass"] and any(o["km"] < lead["km"] and o["net"] >= lead["net"]
                                                         for o in passing))


def qualification(sites, scores, a, edges):
    """Rank from the raw wind scores independently of the JavaScript preview."""
    home = scores[a]
    order = []
    available = False
    for b, s in sites.items():
        if (a, b) not in edges or s["fee_status"] not in ("free_verified", "free_reported"):
            continue
        if home["cell"] == scores[b]["cell"]:
            continue
        available = True
        km = edges[a, b]["direct_km"]
        if trial.outcome(home, scores[b], km)["passed"]:
            order.append((-floor(scores[b]["daytime"]-.05*km+.5), km, b))
    return ("move" if order else "stay" if available else "watch"), [b for _, _, b in sorted(order)]


def check_drive(candidate, edge, home, away):
    km = edge["direct_km"]
    gain = away["daytime"]-home["daytime"]
    require(isclose(km, candidate["km"]) and isclose(gain, candidate["gain"]), "Distance or gain mismatch")
    limit = candidate["bounds"]["limit"]
    require(15+.05*limit <= gain < 15+.05*(limit+1), "Road cutoff mismatch")
    hours = {h: trial.outcome(home, away, km, h) for h in range(9, 18)}
    require(candidate["bounds"] == dict(limit=limit, low=hours[17]["net"], high=hours[9]["net"],
            outcome="enough" if hours[17]["passed"] else "conditional",
            latest=max(h for h, r in hours.items() if r["passed"])), "Setup range mismatch")
    expected = {(k, h) for p in PROFILES for k in lengths(km, edge[p].get("network_km")) or () for h in HOURS}
    for test in candidate["tests"]:
        k, h = test["km"], test["hour"]
        expected.remove((k, h))
        result = trial.outcome(home, away, k, h)
        outcome = "enough" if result["passed"] else "distance" if result["short"] else "hours"
        require((test["net"], test["outcome"]) == (result["net"], outcome), "Preview disagrees with hourly winds")
    require(not expected, "Incomplete road trials")


def measure(edge, profile, h, home, away, counts, cells):
    road = edge[profile]
    if road["status"] != "mapped":
        counts.update(unmatched=road["status"] == "unmatched_pin", disconnected=road["status"] == "unconnected",
                      ford_sensitive=bool(road.get("ford_sensitive")))
        return None
    cells.add((home["cell"], away["cell"]))
    direct, extra, graph = lengths(edge["direct_km"], road["network_km"])
    result = trial.outcome(home, away, graph, h)
    counts.update(mapped=1, area=edge["area"], surface_missing=road["km_by_tag"]["surface_unlisted"] > 0,
                  close_endpoints=max(road["origin_gap_km"], road["destination_gap_km"]) <= .25,
                  direct_pass=trial.outcome(home, away, direct, h)["passed"],
                  plus50_pass=trial.outcome(home, away, extra, h)["passed"], graph_pass=result["passed"],
                  distance_short=result["short"])
    return {"km": graph, "pass": result["passed"], "net": result["net"]}


def weekly(data, edges, blocks):
    sites = {s["id"]: s for s in data["sites"]}
    groups, pairs = defaultdict(Counter), defaultdict(set)
    require(len(blocks) == 32, "Incomplete issues")
    for w, week in enumerate(data["weeks"]):
        for i in range(0, 8, 2):
            run = week[i]
            block = blocks[4*w+i//2]
            require(run["init"] == block["init"], "Issue mismatch")
            start = datetime.fromisoformat(run["init"]).date()
            dates = [start+timedelta(days=k) for k in (1, 2, 3)]
            scores = {k: trial.score(run, s, dates) for k, s in sites.items()}
            pending = set(sites)
            for opening in block["openings"]:
                a = opening["origin"]
                pending.remove(a)
                require([datetime.strptime(d, "%b %d, %Y").date() for d in opening["dates"]] == dates, "Wrong dates")
                kind, order = qualification(sites, scores, a, edges)
                require((opening["kind"], [d["id"] for d in opening["drives"]]) == (kind, order),
                        "Wrong candidate set or order")
                for d in opening["drives"]:
                    check_drive(d, edges[a, d["id"]], scores[a], scores[d["id"]])
                for profile in PROFILES:
                    for hour in HOURS:
                        key = week[0]["init"][:10], "mon" if i == 0 else "tue-thu", profile, hour
                        counts = groups[key]
                        choices = [measure(edges[a, b], profile, hour, scores[a], scores[b], counts, pairs[key])
                                   for b in order]
                        compare(counts, choices)
            require(not pending, "Missing origin")
    with (trial.SUMMARY / "drives.csv").open(encoding="utf-8", newline="") as f:
        ref = {(r["week_utc"], r["starts"]): r for r in csv.DictReader(f)
               if (r["radius_km"], r["extra_km"], r["setup"]) == ("100", "50", "12")}
    require(len(ref) == 16 and len(groups) == 64, "Incomplete weeks")
    for key, c in sorted(groups.items()):
        old = ref[key[:2]]
        require(all(int(old[k]) == c[new] for k, new in (("origins", "origins"), ("move", "move"),
                                                        ("another", "multiple"))), "Opening totals differ")
        require(c["candidates"] == c["unmatched"]+c["disconnected"]+c["mapped"], "Road coverage mismatch")
        c["cell_pairs"] = len(pairs[key])
        yield {**dict(zip(KEY, key)), **{k: c[k] for k in FIELDS[len(KEY):]}}


def support(edges, blocks):
    """Follow-up after seeing coverage. Count one directed camp pair across all weeks."""
    for starts in ("mon", "tue-thu", "all"):
        uses = Counter((o["origin"], d["id"]) for b in blocks
                       if starts == "all" or (datetime.fromisoformat(b["init"]).weekday() == 0) == (starts == "mon")
                       for o in b["openings"] for d in o["drives"])
        for profile in PROFILES:
            statuses = Counter(edges[k][profile]["status"] for k in uses)
            connected = [k for k in uses if edges[k][profile]["status"] == "mapped"]
            yield dict(starts=starts, profile=profile, candidates=sum(uses.values()), distinct=len(uses),
                       unmatched=statuses["unmatched_pin"], disconnected=statuses["unconnected"],
                       ford_sensitive=sum(bool(edges[k][profile].get("ford_sensitive")) for k in uses),
                       mapped=len(connected), mapped_uses=sum(uses[k] for k in connected),
                       most_used=max((uses[k] for k in connected), default=0),
                       precise_mapped=sum(not edges[k]["area"] for k in connected))


def run(rebuild=False):
    spec = Path(__file__).with_name("road_choices_design.md").read_text(encoding="utf-8")
    require(digest(spec.encode()) == DESIGN, "Road comparison design changed")
    manifest, data = drive.inputs()
    graph, edges = check_graph({s["id"]: s for s in data["sites"]}, rebuild)
    links = [[a, b, *(r[p].get("network_km") for p in PROFILES)] for (a, b), r in edges.items()]
    raw = subprocess.run(["node", str(Path(__file__).with_suffix(".js"))],
                         input=json.dumps(dict(**data, links=links), allow_nan=False).encode(),
                         capture_output=True, check=True, timeout=120)
    playback = json.loads(raw.stdout)
    names = ("road_choices.py", "road_choices.js", "road_study.py", "road_sources.py", "trip_trial.py",
             "evaluate.py", "planner.js", "wind.js", "stability.js")
    code = {k: digest(Path(__file__).with_name(k).read_bytes()) for k in names}
    return dict(design=DESIGN, graph=GRAPH, receipts={k: v["source"] for k, v in graph["states"].items()},
                manifest=manifest, code=code, playback=playback, rows=list(weekly(data, edges, playback["blocks"])),
                support=list(support(edges, playback["blocks"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Recheck both graphs in memory with Pyosmium")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--verify", action="store_true")
    actions.add_argument("--save", action="store_true")
    actions.add_argument("--support", action="store_true", help="Print the distinct pair follow-up")
    args = parser.parse_args()
    report = run(args.rebuild)
    csv_text = drive.table(report["rows"], FIELDS)
    pairs = drive.table(report["support"], SUPPORT)
    if args.verify:
        require((trial.SUMMARY / "road_choices.csv").read_text(encoding="utf-8") == csv_text, "Results differ")
        require((trial.SUMMARY / "road_support.csv").read_text(encoding="utf-8") == pairs, "Support differs")
        print("Verified all 64 weekly rows and six route counts against frozen maps, winds and drive baseline")
    elif args.save:
        folder = drive.OUTPUT.parent / "road-choices-v1"
        folder.mkdir(exist_ok=True, parents=True)
        print("Private report", stability.save(folder, report).name)
    elif args.support:
        print(pairs, end="")
    else:
        print(csv_text, end="")
