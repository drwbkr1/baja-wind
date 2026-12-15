"""Private IFS grid sensitivity experiment. Explicit acquisition, offline replay."""
import argparse
import csv
from datetime import datetime, timedelta
import gzip
import io
import json
from pathlib import Path
import platform
from statistics import mean, median
import subprocess
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlencode

import benchmark
import collect
from collect import require
from evaluate import distance, KMH
from exposure_study import inputs, PILOT, FIRST, WEEK
import outlook
import prospective
import sites
import stability

ROOT = sites.DATA/"experiments"/"grid-v1"
ISSUES = tuple(FIRST+i*WEEK for i in (0,1,2,3,5,6,7))
EXAMPLE = datetime(2026,12,14,12)
MODES = ("land", "nearest")
DESIGN = "f5ee2aaf634d95c52c522c729866f4e646d4216a9bd3f1d24daa975699c2ffb3"


def design():
    source = Path(__file__).with_name("grid_design.md").read_text(encoding="utf-8")
    require(outlook.digest(source.encode())==DESIGN, "Grid design changed")


def targets(xy, camps, init):
    # Explicitly separate public station precision from opted-in rounded camp points.
    require(init in (*ISSUES, EXAMPLE), "Unexpected issue")
    points = {} if init==EXAMPLE else {k:xy[k] for k in sorted(xy)}
    for s in sorted(camps, key=lambda s:s["id"]):
        require(s.get("forecast_point")=="rounded" and s["id"] not in points, "Unapproved or duplicate camp")
        points[s["id"]] = outlook.weather_point(s)
    require(0<len(points)<=outlook.BATCH, "Request size out of range")
    return points


def query(points, init, mode):
    require(mode in MODES, "Unknown grid choice")
    return collect.RUNS+"?"+urlencode(dict(
        latitude=",".join(str(p[0]) for p in points.values()),
        longitude=",".join(str(p[1]) for p in points.values()),
        hourly=",".join(collect.FIELDS), models="ecmwf_ifs", run=init.isoformat(timespec="minutes"),
        forecast_hours=outlook.HOURS, cell_selection=mode, wind_speed_unit="kmh", timezone="GMT"))


def decode(record, points, init, mode):
    require(record["source"]==stability.SOURCE and record["url"]==query(points, init, mode)
            and record["init"]==collect.stamp(init)+"Z", "Wrong source, request or issue")
    receipt = datetime.strptime(record["retrieved_utc"], "%Y-%m-%dT%H:%M:%SZ")
    require(max(init, FIRST+8*WEEK)<=receipt<=collect.now(), "Invalid acquisition clock")
    raw = record["body"].encode("utf-8")
    require(outlook.digest(raw)==record["sha256"], "Response digest changed")
    return dict(zip(points, outlook.parse_run(raw, init, list(points.values())), strict=True))


def cell(grid):
    return grid["lat"],grid["lon"]


def check_shared(pair):
    require(set(pair)==set(MODES) and pair["land"].keys()==pair["nearest"].keys(),
            "Unpaired forecast locations")
    seen = {}
    for grids in pair.values():
        for grid in grids.values():
            require(seen.setdefault(cell(grid), grid)==grid, "Conflicting wind at identical model point")


def path_for(folder, init, mode):
    return folder/(init.strftime("%Y%m%d_%H")+"_"+mode+".json.gz")


def save_once(path, content):
    if path.exists():
        require(path.read_bytes()==content, "Different file already exists")
    else:
        with path.open("xb") as f:
            f.write(content)


def capture(folder, xy, camps):
    for init in (*ISSUES, EXAMPLE):
        points = targets(xy, camps, init)
        pair = {}
        for mode in MODES:
            path = path_for(folder, init, mode)
            if path.is_file():
                record = json.loads(gzip.decompress(path.read_bytes()))
                pair[mode] = decode(record, points, init, mode)
                continue
            sleep(7)
            url = query(points, init, mode)
            try:
                raw = collect.fetch(url)
            except OSError as exc:
                status = str(exc.code) if isinstance(exc, HTTPError) else type(exc).__name__
                raise ValueError("Acquisition stopped at "+path.stem+" ("+status+")") from None
            record = dict(source=stability.SOURCE, url=url, init=collect.stamp(init)+"Z",
                          retrieved_utc=collect.stamp(collect.now())+"Z", body=raw.decode("utf-8"),
                          sha256=outlook.digest(raw))
            payload = gzip.compress(json.dumps(record).encode(), mtime=0)
            try:
                pair[mode] = decode(record, points, init, mode)
            except (ValueError, KeyError, TypeError, AttributeError):
                save_once(folder/("rejected-"+outlook.digest(payload)+".json.gz"), payload)
                raise ValueError("Rejected response for "+path.stem) from None
            save_once(path, payload)
            print(path.stem, len(points), "points", record["retrieved_utc"], flush=True)
        check_shared(pair)


def acquire(roster):
    design()
    xy, _, _, _ = inputs(PILOT)
    camps, _, _ = stability.freeze(ROOT, roster)
    capture(ROOT, xy, camps)


def measure(rows, xy, pairs):
    training = [r for r in rows if r["init"] in ISSUES[:4]]
    scoring = [r for r in rows if r["init"] in ISSUES[4:]]
    require(len(training)==4*len(xy)*56 and len(scoring)==3*len(xy)*56, "Incomplete station panel")
    result = benchmark.evaluate(training, scoring, pairs, prospective.SECTORS, xy)
    require(set(result["eligible"])==set(xy), "Insufficient October calibration data")
    return result


def station_test(xy, original, runs):
    # Rebuild both variants. The original forecast and observations are locked by inputs().
    modes = {mode:[] for mode in MODES}
    for r in original:
        init = r["init"]
        lead = int((r["valid"]-init).total_seconds()//3600)
        for mode in MODES:
            grid = runs[init][mode][r["station"]]
            speed = grid["speed"][lead]/KMH
            if mode=="land":
                require(speed==r["speed"] and grid["direction"][lead]==r["angle"],
                        "Archived wind differs from pilot")
            modes[mode].append(dict(r, speed=speed, angle=grid["direction"][lead]))
    pairs = prospective.pairs(xy)
    have = {mode:measure(rows, xy, pairs) for mode,rows in modes.items()}
    return {key:paired(have["land"][key], have["nearest"][key], key)
            for key in ("hours","decisions")}


def paired(left, right, key):
    """One verified observation and row of paired predictions per station hour or comparison."""
    fields, forecast, observed = (("init","station","valid"), "predicted","observed") if key=="hours" else (
        ("init","start","a","b","km"), "predicted_gap","observed_gap")
    result = []
    for a,b in zip(left, right, strict=True):
        require(all(a[k]==b[k] for k in (*fields,observed)), "Unmatched evaluation rows")
        if key=="decisions":
            require(a["common"]==b["common"], "Different observation support")
        la,ne = a[forecast],b[forecast]
        require(la["station_hour"]==ne["station_hour"], "Hour baseline changed")
        prediction = dict(land=la["raw"],nearest=ne["raw"],land_offset=la["offset"],
                          nearest_offset=ne["offset"],station_hour=la["station_hour"])
        require(all(v is not None for v in prediction.values()), "Missing forecast or calibration")
        row = {k:a[k] for k in fields}
        if key=="decisions":
            row.update(common=a["common"], outcome={k:benchmark._outcome(v,a[observed])
                                                    for k,v in prediction.items()})
        result.append(dict(row, measured=a[observed], predictions=prediction))
    return result


def station_table(data):
    """Separate station and pair groupings. Never add totals across overlapping slices."""
    for metric, rows in data.items():
        speed = metric=="hours"
        groups = {("all","all"):rows}
        for r in rows:
            sites_here = [r["station"]] if speed else [r["a"],r["b"]]
            unit = "+".join(sites_here)
            groups.setdefault(("station" if speed else "pair",unit), []).append(r)
            groups.setdefault(("issue",r["init"][:10]), []).append(r)
            if "CABOPULMO" not in sites_here:
                groups.setdefault(("omit","CABOPULMO"), []).append(r)
            if not speed and r["km"]<=100:
                groups.setdefault(("radius","100km"), []).append(r)
        for (level,unit), subset in groups.items():
            kept = [r for r in subset if r["measured"] is not None]
            for method in rows[0]["predictions"]:
                errors = [r["predictions"][method]-r["measured"] for r in kept]
                correct = sum(r["outcome"][method]=="correct" for r in kept) if not speed else ""
                ties = sum("tie" in r["outcome"][method] for r in kept) if not speed else ""
                yield dict(metric=metric,level=level,unit=unit,method=method,possible=len(subset),n=len(kept),
                           mae_mph=round(mean(map(abs,errors)),4) if errors else "",
                           bias_mph=round(mean(errors),4) if errors else "",correct=correct,ties=ties)


def camp_test(camps, runs):
    js = Path(__file__).with_suffix(".js")
    pairs = []
    for init, grids in runs.items():
        pair = {}
        for mode in MODES:
            data = {}
            for s in camps:
                g = grids[mode][s["id"]]
                data[s["id"]] = dict(g, km=round(distance((s["lat"],s["lon"]),cell(g)),1))
            pair[mode] = dict(init=collect.stamp(init)+"Z", hours=outlook.HOURS, data=data)
        pairs.append(pair)
    payload = json.dumps(dict(sites=camps,pairs=pairs), allow_nan=False).encode()
    replay = json.loads(subprocess.run(["node",str(js)], input=payload, capture_output=True,
                                       check=True, timeout=120).stdout)
    planned = {(p["land"]["init"],s["id"]) for p in pairs for s in camps}
    require(len(replay["plans"])==len(planned)
            and {(r["init"],r["origin"]) for r in replay["plans"]}==planned, "Missing camp comparison")
    return replay


def camp_table(plans):
    for init in (*ISSUES,EXAMPLE):
        rows = [r for r in plans if r["init"]==collect.stamp(init)+"Z"]
        require(rows, "Missing camp issue")
        for scope in ("all","common"):
            pairs = [(r[scope]["land"],r[scope]["nearest"]) for r in rows]
            n = len(rows)
            counts = {mode+"_"+k:sum(r[scope][mode]["kind"]==k for r in rows)
                      for mode in MODES for k in ("watch","stay","move")}
            for mode in MODES:
                require(sum(counts[mode+"_"+k] for k in ("watch","stay","move"))==n,
                        "Unexpected planner action")
            changed = sum(a["alternatives"]!=b["alternatives"] for a,b in pairs)
            require(scope!="common" or not changed, "Unequal fixed choice sets")
            differences = [abs(a["daytime"]-b["daytime"]) for a,b in pairs]
            yield dict(issue_utc=rows[0]["init"],scope=scope,origins=n,
                       changed_grid=sum(a["cell"]!=b["cell"] for a,b in pairs),
                       changed_set=changed, **counts,
                       changed_action=sum(a["kind"]!=b["kind"] for a,b in pairs),
                       lost_move=sum(a["kind"]=="move" and b["kind"]!="move" for a,b in pairs),
                       new_move=sum(a["kind"]!="move" and b["kind"]=="move" for a,b in pairs),
                       switched_move=sum(a["kind"]==b["kind"]=="move" and a["target"]!=b["target"]
                                         for a,b in pairs),median_abs_daytime=round(median(differences),3))


def read_pairs(folder, xy, camps):
    runs, receipts, positions = {}, [], {}
    for init in (*ISSUES,EXAMPLE):
        points = targets(xy, camps, init)
        pair = {}
        for mode in MODES:
            path = path_for(folder, init, mode)
            record = json.loads(gzip.decompress(path.read_bytes()))
            pair[mode] = decode(record, points, init, mode)
            receipts.append(dict(file=path.name, file_sha256=outlook.digest(path.read_bytes()),
                                 **{k:v for k,v in record.items() if k!="body"}))
            for k,g in pair[mode].items():
                coords = positions.setdefault(k,{})
                require(coords.setdefault(mode,cell(g))==cell(g), "Grid assignment changed between runs")
        check_shared(pair)
        runs[init] = pair
    return runs, receipts, positions


def analyze(folder):
    design()
    xy, _, original, pilot = inputs(PILOT)
    camps, _, sha = stability.panel(folder/"panel.csv")
    stability.check_panel(folder,sha)
    runs, receipts, positions = read_pairs(folder, xy, camps)
    land = {k:positions[k]["land"] for k in xy}
    require(prospective.digest(land)==prospective.CELLS, "Study station cells differ from pilot")
    actual = dict(xy, **{s["id"]:(s["lat"],s["lon"]) for s in camps})
    geometry = {k:{m:dict(point=c,km=distance(actual[k], c)) for m,c in v.items()}
                for k,v in positions.items()}
    verification = station_test(xy, original, runs)
    replay = camp_test(camps, runs)
    code = ("grid_choice.py","grid_choice.js","benchmark.py","exposure_study.py","exposure_sources.py",
            "prospective.py","stability.py","stability.js","planner.js","wind.js","sites.py",
            "outlook.py","collect.py","quality.py","evaluate.py","acquire.py")
    hashes = {name:outlook.digest(Path(__file__).with_name(name).read_bytes()) for name in code}
    return dict(design_sha256=DESIGN,panel_sha256=sha,code_sha256=hashes,python=platform.python_version(),
                source=stability.SOURCE,receipts=receipts,pilot=pilot,geometry=geometry,
                station=verification,camping=replay)


def table(rows):
    rows = list(rows)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--fetch",type=Path,metavar="ROSTER",help="Acquire paired forecasts once")
    actions.add_argument("--stations",action="store_true",help="Print aggregate station evaluation CSV")
    actions.add_argument("--camps",action="store_true",help="Print aggregate camping sensitivity CSV")
    actions.add_argument("--save",action="store_true",help="Save private inputs manifest and results")
    args = parser.parse_args()
    if args.fetch:
        acquire(args.fetch)
        return
    report = analyze(ROOT)
    if args.stations:
        print(table(station_table(report["station"])),end="")
    elif args.camps:
        print(table(camp_table(report["camping"]["plans"])),end="")
    else:
        if args.save:
            data = json.dumps(report, allow_nan=False, sort_keys=True, indent=2).encode()
            name = "report-"+outlook.digest(data)[:16]+".json"
            save_once(ROOT/name, data)
            print("Private report",name)
        print("Autumn development station comparisons. Errors in mph.")
        print(table(r for r in station_table(report["station"]) if r["level"]=="all"),end="")
        print("Camping sensitivity only. Last issue is the separate December example.")
        print(table(camp_table(report["camping"]["plans"])),end="")


if __name__=="__main__":
    main()
