"""Matched position sensitivity for reported overnight stops. Offline unless explicitly fetching."""
import argparse
from datetime import datetime, timedelta
import gzip
import json
from math import isclose
from pathlib import Path
import subprocess
from time import sleep

import collect
from collect import require
from evaluate import distance
import grid_choice as grid
from outlook import digest, weather_point, HOURS
import stability
import trip_trial

ROOT = grid.ROOT.parent / "overnights-v1"
DESIGN = "9c6b3589207138f0cd4160dfd11af3142be1607a3b866f9051aaf1a61b95b169"
SELECTED = "47a6b203bc7fb4fb7d83c0ba6a512c9f9e13769c974ce8a58cd7d4346d2b9334"
PRIOR = "20b1ae018db8cb694e9eb048bb8992e856d44f84f4b02cae5352a78018d82fff"
SCENARIOS = ("position", "weather", "both")


def degrees(dms):
    d, m, s = dms
    require(all(type(i) is int for i in (d, m, s)) and 0 < d < 180
            and 0 <= m < 60 and 0 <= s < 60, "Expected whole north or west DMS")
    return d + m / 60 + s / 3600


def position(report, camp):
    require(report["id"] == camp["id"] and report["original"] == [camp["lat"], camp["lon"]]
            and report["forecast_point"] == camp["forecast_point"] == "rounded"
            and camp["precision"] == "area" and camp["review"] == "check_local"
            and camp["kind"] in ("dispersed", "campground"), "Unexpected source, location or forecast consent")
    xy = degrees(report["north"]), -degrees(report["west"])
    require(0 < distance(report["original"], xy) <= 1, "Not a nearby distinct reported position")
    return dict(camp, lat=xy[0], lon=xy[1])


def setup():
    text = Path(__file__).with_name("overnight_design.md").read_text(encoding="utf-8")
    require(digest(text.encode()) == DESIGN, "Changed overnight design")
    raw = (ROOT/"selected.json").read_bytes()
    require(digest(raw) == SELECTED, "Changed reports")
    sample = json.loads(raw)
    require(sample["design"] == DESIGN and json.loads((ROOT/"travel-2019.json").read_bytes()) == sample["receipt"]
            and digest((ROOT/"travel-2019.pdf").read_bytes()) == sample["receipt"]["sha256"], "Wrong source")
    panel, _, sha = stability.panel(grid.ROOT/"panel.csv")
    stability.check_panel(grid.ROOT, sha)
    camps = {s["id"]: s for s in panel}
    require(sha == sample["roster"] and len(camps) == 27, "Unexpected comparison panel")
    stops = {r["page"]: position(r, camps[r["id"]]) for r in sample["reports"]}
    require(len(stops) == len(sample["reports"]) == 4 and len({s["id"] for s in stops.values()}) == 3,
            "Wrong case count")
    original = [camps[s["id"]] for s in stops.values()]
    points = sorted({weather_point(s) for s in original + list(stops.values())})
    targets = dict(enumerate(points))
    old = (grid.ROOT/("report-"+PRIOR[:16]+".json")).read_bytes()
    require(digest(old) == PRIOR, "Changed earlier grid report")
    previous = json.loads(old)
    require(previous["panel_sha256"] == sha and previous["design_sha256"] == grid.DESIGN, "Original panel differs")
    xy, _, _, _ = grid.inputs(grid.PILOT)
    frozen = {r["file"]: r["file_sha256"] for r in previous["receipts"]}
    baselines = {}
    for issue in grid.ISSUES:
        baselines[issue] = {}
        for mode in grid.MODES:
            path = grid.path_for(grid.ROOT, issue, mode)
            raw = path.read_bytes()
            require(digest(raw) == frozen[path.name], "Archived baseline changed")
            records = grid.decode(json.loads(gzip.decompress(raw)), grid.targets(xy, panel, issue), issue, mode)
            baselines[issue][mode] = {k: records[k] for k in camps}
        grid.check_shared(baselines[issue])
    return camps, stops, targets, baselines


def compare_controls(camps, stops, targets, baseline, reply):
    require(list(targets) == list(reply), "Changed request order")
    by_point = {targets[i]: reply[i] for i in targets}
    require(len(by_point) == len(targets), "Repeated request")
    seen = {}
    for g in [*baseline.values(), *reply.values()]:
        require(seen.setdefault(grid.cell(g), g) == g, "Same cell has different weather")
    for stop in stops.values():
        k = stop["id"]
        require(by_point[weather_point(camps[k])] == baseline[k], "Control differs from original archive")
    return {page: by_point[weather_point(s)] for page, s in stops.items()}


def inputs(fetch=False):
    camps, stops, targets, baselines = setup()
    runs, receipts = {}, []
    for init, baseline in baselines.items():
        pair = {}
        for mode in grid.MODES:
            path = grid.path_for(ROOT, init, mode)
            fresh = not path.exists()
            if fresh:
                require(fetch, "Missing forecast reply")
                sleep(7)
                url = grid.query(targets, init, mode)
                try:
                    body = collect.fetch(url)
                except OSError as exc:
                    raise ValueError("Unable to read " + path.stem + " " + str(getattr(exc, "code", type(exc).__name__))) from None
                record = dict(source=stability.SOURCE, url=url, init=collect.stamp(init)+"Z",
                              retrieved_utc=collect.stamp(collect.now())+"Z", body=body.decode("utf-8"),
                              sha256=digest(body))
                blob = gzip.compress(json.dumps(record).encode(), mtime=0)
            else:
                blob = path.read_bytes()
                record = json.loads(gzip.decompress(blob))
            try:
                reply = grid.decode(record, targets, init, mode)
                pair[mode] = compare_controls(camps, stops, targets, baseline[mode], reply)
            except (ValueError, TypeError, KeyError, AttributeError):
                if fresh:
                    grid.save_once(ROOT/("rejected-"+digest(blob)+".json.gz"), blob)
                raise
            if fresh:
                grid.save_once(path, blob)
                print("Verified", path.stem, len(targets), "rounded queries", flush=True)
            receipts.append(dict(file=path.name, file_sha256=digest(blob),
                                 **{k: v for k, v in record.items() if k != "body"}))
        grid.check_shared(pair)
        runs[init] = pair
    return camps, stops, baselines, runs, receipts


def km(a, b):
    return distance((a["lat"], a["lon"]), (b["lat"], b["lon"]))


def verify(plans, camps, scores, dates):
    """Independent planner from raw hours, including the choice set before the move tests."""
    from road_choices import qualification
    edges = {(a, b): dict(direct_km=km(x, y)) for a, x in camps.items()
             for b, y in camps.items() if a != b and km(x, y) <= 100}
    require(len(plans) == len(camps) and {p["id"] for p in plans} == set(camps), "Missing origin")
    for plan in plans:
        a = plan["id"]
        require([datetime.strptime(d, "%b %d, %Y").date() for d in plan["dates"]] == dates, "Calendar mismatch")
        require(all(isclose(plan[k], scores[a][k], abs_tol=1e-9, rel_tol=0)
                    for k in ("daytime", "general", "hours")), "Different scores")
        expected = sorted(b for b, s in camps.items() if (a, b) in edges
                          and s["fee_status"] in ("free_verified", "free_reported")
                          and scores[a]["cell"] != scores[b]["cell"])
        action, order = qualification(camps, scores, a, edges)
        require((action, order, expected, order[0] if order else a) ==
                (plan["kind"], plan["qualified"], plan["available"], plan["target"]), "Different decision")
    return {p["id"]: p for p in plans}


def comparison(a, b, key):
    require(a["id"] == b["id"] and a["dates"] == b["dates"], "Mismatched opening")
    exposed = key == a["id"] or key in a["available"] or key in b["available"]
    decision = (a["kind"], a["target"]) != (b["kind"], b["target"])
    eligible = a["available"] != b["available"]
    order = a["qualified"] != b["qualified"]
    require(exposed or not (decision or order or eligible), "Change outside the tested set")
    return dict(exposed=exposed, options=eligible, order=order, decision=decision,
                action=a["kind"] != b["kind"], switched=a["kind"] == b["kind"] == "move" and decision)


def summary(cases, mode, scenario):
    rows = [(r["init"], r["area"], origin, diff) for r in cases if r["mode"] == mode
            for origin, diff in r["tests"][scenario].items()]
    names = ("exposed", "options", "order", "action", "switched", "decision")
    counts = {k: sum(d[k] for _, _, _, d in rows) for k in names}
    return dict(mode=mode, scenario=scenario, comparisons=len(rows), **counts,
                unique_openings=len({(t, a) for t, _, a, _ in rows}),
                unique_exposed=len({(t, a) for t, _, a, d in rows if d["exposed"]}),
                unique_changed=len({(t, a) for t, _, a, d in rows if d["decision"]}),
                changed_areas=len({k for _, k, _, d in rows if d["decision"]}))


def score_table(cases, mode):
    rows = [r for r in cases if r["mode"] == mode]
    reports = {r["page"] for r in rows}
    areas = {r["area"] for r in rows}
    out = dict(mode=mode, areas=len(areas), reports=len(reports), cases=len(rows),
               distinct_queries=len({q for r in rows for q in r["queries"]}))
    for k in ("query", "point", "hourly"):
        changed = [r for r in rows if r[k]]
        out[k+"_areas"] = len({r["area"] for r in changed})
        out[k+"_reports"] = len({r["page"] for r in changed})
        out[k+"_cases"] = len(changed)
    for k in ("daytime", "general", "hours"):
        values = [r[k] for r in rows]
        out[k+"_changes"] = sum(v > 1e-9 for v in values)
        out[k+"_max_abs"] = round(max(values), 3)
    return out


def analyze():
    camps, stops, baselines, runs, receipts = inputs()
    issues = []
    for init in grid.ISSUES:
        for mode in grid.MODES:
            run = dict(init=collect.stamp(init)+"Z", data=baselines[init][mode], hours=HOURS)
            issues.append(dict(mode=mode, run=run, reported=runs[init][mode]))
    payload = dict(sites=list(camps.values()), stops=stops, issues=issues)
    result = subprocess.run(["node", str(Path(__file__).with_suffix(".js"))],
                            input=json.dumps(payload, allow_nan=False).encode(), capture_output=True,
                            check=True, timeout=120)
    replay = json.loads(result.stdout)
    cases = []
    for src, res in zip(issues, replay["issues"], strict=True):
        run = src["run"]
        require((src["mode"], run["init"]) == (res["mode"], res["init"]), "Different comparison")
        init = datetime.fromisoformat(run["init"])
        dates = [init.date()+timedelta(days=i) for i in range(1, 6)]
        scores = {k: trip_trial.score(run, s, dates) for k, s in camps.items()}
        base = verify(res["base"], camps, scores, dates)
        for page, s in stops.items():
            k = s["id"]
            other = src["reported"][page]
            moved = {**camps, k: s}
            weather = {**scores, k: trip_trial.score(dict(init=run["init"], data={k: other}), s, dates)}
            tests = {}
            for scenario in SCENARIOS:
                plans = verify(res["tests"][str(page)][scenario], camps if scenario == "weather" else moved,
                               scores if scenario == "position" else weather, dates)
                tests[scenario] = {a: comparison(base[a], plans[a], k) for a in camps}
            before = run["data"][k]
            queries = [weather_point(camps[k]), weather_point(s)]
            delta = {f: abs(scores[k][f]-weather[k][f]) for f in ("daytime", "general", "hours")}
            cases.append(dict(area=k, page=page, mode=src["mode"], init=run["init"], km=km(camps[k], s),
                              queries=queries, query=queries[0] != queries[1], point=grid.cell(before) != grid.cell(other),
                              hourly=any(before[f] != other[f] for f in ("speed", "direction", "gust")),
                              **delta, tests=tests))
    files = ("overnight_study.py", "overnight_study.js", "grid_choice.py", "trip_trial.py", "road_choices.py",
             "stability.js", "wind.js", "planner.js", "outlook.py", "evaluate.py")
    return dict(design=DESIGN, selected=SELECTED, prior=PRIOR, receipts=receipts, cases=cases,
                node=replay["node"], tz=replay["tz"],
                code={name: digest(Path(__file__).with_name(name).read_bytes()) for name in files},
                scores=[score_table(cases, m) for m in grid.MODES],
                openings=[summary(cases, m, s) for m in grid.MODES for s in SCENARIOS])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Acquire missing frozen comparisons only")
    mode.add_argument("--verify", action="store_true", help="Compare to public summaries offline")
    mode.add_argument("--save", action="store_true", help="Save a private replay offline")
    args = parser.parse_args()
    if args.fetch:
        print("Verified matched batches", len(inputs(True)[-1]))
    else:
        result = analyze()
        if args.save:
            print("Private replay", stability.save(ROOT, result).name)
        for key in ("scores", "openings"):
            summary_text = grid.table(result[key])
            if args.verify:
                path = trip_trial.SUMMARY/("overnight_"+key+".csv")
                require(path.read_text(encoding="utf-8") == summary_text, "Different counts for "+key)
                print(key, len(result[key]), "rows verified")
            elif not args.save:
                print(summary_text, end="")
