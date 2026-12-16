"""Replay the rest of a stay after the first wind warning. Historical forecasts only."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import gzip
import io
import json
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError

import collect
from collect import require
import drive_study as drive
import outlook
from outlook import digest
import sites
import stability

ROOT = stability.ROOT.parent / "warning-v1"
DESIGN = "9f4b6e7d53a1c9c0cc8dd77c647324c01a51846ec16b646ed798c72c7a108fd7"
EXTRA = "1b3be9de29b2ca58cf161a277f37d336eeb29c3389b20ea4e284699115240846"
HERE = Path(__file__).resolve().parent


def inputs():
    require(digest((HERE/"warning_design.md").read_text(encoding="utf-8").encode()) == DESIGN,
            "Review design changed")
    manifest, payload = drive.inputs()
    require(manifest["snapshot_sha256"] == "c2be2399f5206b670fddf4c398a0b62774ad502eb3e63b14dc9ad85b484d6c35",
            "Different reviewed snapshot")
    points = sorted({outlook.weather_point(s) for s in payload["sites"]})
    require(len(points) == 23 and all(s["forecast_point"] == "rounded" for s in payload["sites"]),
            "Unexpected weather point permissions")
    return manifest, payload, points


def extra(monday):
    return [monday + timedelta(hours=k*12) for k in range(8,12)]


def fetch():
    _, data, points = inputs()
    current = {s["id"]:s for s in sites.read_sites(sites.ROOT/"campsites.csv")}
    for original in data["sites"]:
        s = current.get(original["id"])
        require(s and s["forecast_point"] == "rounded" and s["review"] == "check_local"
                and outlook.weather_point(s) == outlook.weather_point(original), "Recheck request permissions")
    ROOT.mkdir(parents=True, exist_ok=True)
    for week in data["weeks"]:
        for init in extra(datetime.fromisoformat(week[0]["init"][:19])):
            target = stability.file_for(ROOT, init)
            if not target.exists():
                time.sleep(7)
                url = outlook.request_url(init, points)
                try:
                    raw = collect.fetch(url)
                    saved = dict(init=collect.stamp(init)+"Z", url=url, source=stability.SOURCE,
                                 retrieved_utc=collect.stamp(collect.now())+"Z",
                                 body=raw.decode("utf-8"), sha256=digest(raw))
                    outlook.parse_run(raw, init, points)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    code = exc.code if isinstance(exc, HTTPError) else None
                    raise SystemExit(f"{init} unavailable ({type(exc).__name__} {code or ''})") from None
                with target.open("xb") as f:
                    f.write(gzip.compress(json.dumps(saved).encode(), mtime=0))
            record, _ = stability.read(target, init, points)
            print(record["init"], record["retrieved_utc"], record["sha256"][:10], flush=True)


H = 3600000
STATUSES = ("repeats", "below", "partial", "elapsed")
TABLES = ("plans", "checks", "example", "context")


def load_extra(data):
    points = sorted({outlook.weather_point(s) for s in data["sites"]})
    manifest = []
    for week in data["weeks"]:
        for init in extra(datetime.fromisoformat(week[0]["init"][:19])):
            target = stability.file_for(ROOT, init)
            require(target.exists(), "Missing historical issue " + collect.stamp(init))
            receipt, grids = stability.read(target, init, points)
            require(all(grids[outlook.weather_point(s)][k] == week[0]["data"][s["id"]][k]
                        for s in data["sites"] for k in ("lat","lon")), "Model point changed")
            week.append(dict(init=receipt["init"], hours=outlook.HOURS,
                             data={s["id"]:grids[outlook.weather_point(s)] for s in data["sites"]}))
            manifest.append(dict(init=receipt["init"], retrieved_utc=receipt["retrieved_utc"],
                                 sha256=receipt["sha256"], archive_sha256=digest(target.read_bytes())))
    require(len({r["init"] for r in manifest}) == 32, "Unexpected weekend issue count")
    require(digest(json.dumps(manifest,sort_keys=True).encode()) == EXTRA, "Changed weekend receipts")
    return manifest


def score(grid, index):
    require(0 <= index < 216, "Forecast lead out of range")
    speed, gust = (grid[k][index]/1.609344 for k in ("speed","gust"))
    return 100-min(75, max(0,speed-5)*5)-min(25,max(0,gust-15))


def drop(before, after, kind):
    if kind == "daytime":
        return before-after >= 20 and after < 60
    return before-after >= 30 and after < 40


def independently_scan(saved, current, offset, days, update):
    """Use raw forecasts, local day boundaries and the original defaults for this sample only."""
    start, end = 24+offset, 24*days+offset+17
    eligible = range(max(start,12*update+10),end)
    pairs = {k:(score(saved,k), score(current,k-12*update)) for k in eligible}

    def window(kind, leads):
        return dict(type=kind, leads=leads,
                    before=sum(pairs[i][0] for i in leads)/len(leads),
                    after=sum(pairs[i][1] for i in leads)/len(leads))

    # Ordered by the local date the test finishes on. Pairs precede the daily test.
    results = []
    for day in range(1,days+1):
        midnight = 24*day+offset
        for i in range(midnight,midnight+24):
            if i-1 in pairs and i in pairs and all(drop(*pairs[h],"consecutive") for h in (i-1,i)):
                results.append(window("consecutive",[i-1,i]))
        daytime = [k for k in range(midnight+9,midnight+17) if k in pairs]
        if len(daytime) >= 3:
            daily = window("daytime",daytime)
            if drop(daily["before"], daily["after"], "daytime"):
                results.append(daily)
    return results, pairs


def audit(row, week, sites_by_id):
    init = datetime.fromisoformat(week[0]["init"])
    require(init.weekday()==0 and not init.hour and row["init"] == round(init.timestamp()*1000),
            "Wrong opening issue")
    target, days = row["target"], row["days"]
    state = sites_by_id[target]["state"]
    require(state in ("BC","BCS") and row["state"] == state and days in (3,5), "Unexpected target")
    # Only Tuesday to Saturday in these eight 2026 weeks. No stay crosses the Sunday change.
    offset = 8 if state == "BC" and init.date() >= datetime(2026,11,2).date() else 7
    require(row["reviewAt"] == row["init"]+(days*24+offset+17)*H, "Wrong local cutoff")
    require([datetime.strptime(s,"%b %d, %Y").date() for s in row["dates"]] ==
            [(init+timedelta(days=i)).date() for i in range(1,days+1)], "Wrong planned dates")
    saved = week[0]["data"][target]
    require(tuple(map(float,row["cell"].split(","))) == (saved["lat"],saved["lon"]), "Target point")
    require((target == row["origin"]) == (row["kind"] in ("stay","watch")), "Wrong planned camp")

    def check(result, expected):
        require(result["type"] == expected["type"] and
                result["hours"] == [row["init"]+h*H for h in expected["leads"]] and
                all(abs(result[k]-expected[k]) < 1e-9 for k in ("before","after")), "Window mismatch")

    first = None
    count = 0
    for i, run in enumerate(week[1:2*days+2],1):
        require(datetime.fromisoformat(run["init"]) == init+timedelta(hours=12*i), "Wrong sequence")
        windows, pairs = independently_scan(saved,run["data"][target],offset,days,i)
        if not first:
            if windows:
                first = windows[0]
                require(row.get("first",{}).get("i")==i, "First detection time changed")
                check(row["first"],first)
            continue
        later = row["later"][count]
        count += 1
        original = set(first["leads"])
        live = original.intersection(pairs)
        if len(live) < len(original):
            status = "partial" if live else "elapsed"
        elif first["type"] == "consecutive":
            status = "repeats" if all(drop(*pairs[h],"consecutive") for h in live) else "below"
        else:
            fresh = sum(pairs[h][1] for h in first["leads"])/len(live)
            status = "repeats" if drop(first["before"],fresh,"daytime") else "below"
        require(later["i"] == i and later["status"] == status, "First-window status changed")
        more = next((w for w in windows if set(w["leads"])-original),None)
        require(("more" in later) == bool(more), "Additional window count changed")
        if more:
            check(later["more"],more)
            require(later["overlap"] == bool(original.intersection(more["leads"])), "Overlap changed")
    require(len(week)>=2*days+2 and bool(first) == ("first" in row) and count == len(row["later"]),
            "Incomplete follow-up")


def calculate(data, lengths):
    require(len(data["weeks"])==8, "Require all weeks")
    result = subprocess.run(["node", str(HERE/"warning_study.js")], capture_output=True, check=True,
                            input=json.dumps(dict(**data, lengths=lengths), allow_nan=False).encode(), timeout=120)
    report = json.loads(result.stdout)
    weeks = {round(datetime.fromisoformat(week[0]["init"]).timestamp()*1000):week for week in data["weeks"]}
    roster = {s["id"]:s for s in data["sites"]}
    expected = {(t,k,n) for t in weeks for k in roster for n in lengths}
    for row in report["rows"]:
        key = row["init"],row["origin"],row["days"]
        require(key in expected, "Unexpected or repeated plan")
        expected.remove(key)
        audit(row,weeks[row["init"]],roster)
    require(not expected, "Some opening decisions are missing")
    return report


def summarize(rows):
    plans, checks = [], []
    for days in sorted({r["days"] for r in rows}):
        sample = [r for r in rows if r["days"]==days]
        for week in [None]+sorted({r["init"] for r in sample}):
            subset = [r for r in sample if week is None or r["init"]==week]
            date = "all" if week is None else datetime.fromtimestamp(week/1000, timezone.utc).date().isoformat()
            meta = dict(days=days, week=date)
            warned = [r for r in subset if "first" in r]
            later = [r for r in warned if r["later"]]
            counts = {}
            for label,group in (("plans",subset),("warned",warned),("later",later)):
                count_group(counts,label,group)
            counts["last"] = len(warned)-len(later)
            for label,only_next in (("next",True),("all",False)):
                visits = [(r,c) for r in later for c in (r["later"][:1] if only_next else r["later"])]
                opportunities = [(r,c) for r,c in visits if c["status"] in ("below","elapsed")]
                count_group(counts,label+"_opportunity",[r for r,c in opportunities])
                count_group(counts,label+"_additional",[r for r,c in opportunities if "more" in c])
                for status in STATUSES:
                    stage = [(r,c) for r,c in visits if c["status"]==status]
                    more = [(r,c) for r,c in stage if "more" in c]
                    overlap = sum(c["overlap"] for r,c in more)
                    checks.append(dict(**meta, followup=label, original=status, checks=len(stage),
                                       additional=len(more), overlap=overlap, disjoint=len(more)-overlap))
            plans.append(dict(**meta,**counts))
    return dict(plans=plans,checks=checks)


def count_group(counts, label, rows):
    counts[label] = len({(r["init"],r["origin"]) for r in rows})
    counts[label+"_cells"] = len({(r["init"],r["cell"]) for r in rows})


def control():
    _, pilot = stability.prepare(stability.ROOT)
    report = calculate(pilot,[3])
    totals = summarize(report["rows"])
    counts = totals["plans"][0]
    follow = [r for r in totals["checks"] if r["week"]=="all" and r["followup"]=="next"]
    with (HERE/"summary"/"alerts.csv").open(encoding="utf-8") as f:
        [old] = [r for r in csv.DictReader(f) if r["schedule"]=="10h"]
    for new,prior in (("plans","plans"),("warned","alerts"),("warned_cells","cell_weeks"),("last","last")):
        require(counts[new]==int(old[prior]), "Original 24-camp totals changed")
    for row in follow:
        key = dict(repeats="repeated", below="below_trigger").get(row["original"],row["original"])
        require(row["checks"]==int(old[key]), "Original first-window results changed")
    return counts


def illustration(rows, weeks):
    # Post hoc illustration. Use the first disjoint three-day match after a complete below-threshold check.
    candidates = [(r,c) for r in rows if r["days"]==3 for c in r["later"]
                  if c["status"]=="below" and "more" in c and not c["overlap"]]
    require(len(candidates)==1, "Recheck selection for the two-hour example")
    r, c = candidates[0]
    week = next(w for w in weeks if datetime.fromisoformat(w[0]["init"]).timestamp()*1000 == r["init"])
    result = []
    for label, window in (("first",r["first"]),("additional",c["more"])):
        leads = [(u-r["init"])//H for u in window["hours"]]
        require(window["type"]=="consecutive" and len(leads)==2 and leads[1]==leads[0]+1,
                "Expected consecutive hours")
        for phase, i in (("saved",0),("warning",r["first"]["i"]),("later",c["i"])):
            start = datetime.fromisoformat(week[0]["init"])
            offset = 8 if r["state"]=="BC" and start.month==11 else 7
            require(12*i+10 <= leads[0], "Elapsed example")
            original = [score(week[0]["data"][r["target"]], h) for h in leads]
            current = [score(week[i]["data"][r["target"]], h-12*i) for h in leads]
            qualifying = sum(drop(b,a,"consecutive") for b,a in zip(original,current,strict=True))
            result.append(dict(window=label, start_local=(leads[0]-offset)%24, phase=phase,
                               hours_after_save=12*i, mean_score=round(sum(current)/2,1),
                               qualifying_hours=qualifying))
    return result


def context(rows):
    """Post hoc context for the higher number of warnings in longer stays."""
    short = {(r["init"],r["origin"]):r for r in rows if r["days"]==3}
    long = [r for r in rows if r["days"]==5]
    results = []
    for kind in ("all","stay","watch","move"):
        group = [r for r in long if kind=="all" or r["kind"]==kind]
        count = dict.fromkeys(("same_point","warned","through_cutoff","after_cutoff","straddles",
                               "opportunity","additional","disjoint","elapsed"),0)
        for r in group:
            twin = short[r["init"],r["origin"]]
            cutoff = twin["reviewAt"]
            require(cutoff==r["reviewAt"]-48*H, "Changed local review clock")
            count["same_point"] += twin["cell"]==r["cell"]
            if "first" not in r:
                continue
            count["warned"] += 1
            hours = r["first"]["hours"]
            count["through_cutoff" if max(hours)<cutoff else
                  "after_cutoff" if min(hours)>=cutoff else "straddles"] += 1
            possible = [c for c in r["later"] if c["status"] in ("below","elapsed")]
            shown = [c for c in possible if "more" in c]
            count["opportunity"] += bool(possible)
            count["additional"] += bool(shown)
            count["disjoint"] += any(not c["overlap"] for c in shown)
            count["elapsed"] += any(c["status"]=="elapsed" for c in shown)
        results.append(dict(days=5,kind=kind,plans=len(group),**count))
    return results


def run():
    manifest, data, _ = inputs()
    manifest["extra"] = load_extra(data)
    manifest["design"] = DESIGN
    manifest["code"] = {k:digest((HERE/k).read_bytes()) for k in ("warning_study.py","warning_study.js")}
    report = calculate(data,[3,5])
    return dict(**report, manifest=manifest, control=control(), context=context(report["rows"]),
                example=illustration(report["rows"],data["weeks"]),
                **summarize(report["rows"]))


def table(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--fetch",action="store_true",help="Request only missing Friday and Saturday runs")
    action.add_argument("--csv",choices=TABLES)
    action.add_argument("--verify",action="store_true")
    action.add_argument("--save",action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fetch()
        return
    report = run()
    if args.csv:
        print(table(report[args.csv]),end="")
        return
    if args.save:
        print("Private report",stability.save(ROOT,report).name)
    if args.verify:
        for key in TABLES:
            path = HERE / "summary" / ("warning_"+key+".csv")
            require(path.read_text(encoding="utf-8")==table(report[key]), "Changed "+key)
    print(table([r for r in report["plans"] if r["week"]=="all"]),end="")


if __name__=="__main__":
    main()
