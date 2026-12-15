"""Private retrospective experiment. Historical replies never enter the live atlas."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
import gzip
import io
from itertools import combinations
import json
from pathlib import Path
import platform
from statistics import median
import subprocess
from time import sleep
from urllib.error import HTTPError

import collect
import outlook
import sites
from evaluate import distance

ROOT = sites.DATA / "experiments" / "stability-v1"
SOURCE = "ECMWF IFS via Open-Meteo Single Runs API, CC BY 4.0"
START = datetime(2026,10,5)
WEEKS = 8
ISSUES = 8
DELAYS = [10, 8, 11]
CODE = ("stability.py", "stability.js", "planner.js", "wind.js", "sites.py",
        "outlook.py", "collect.py", "evaluate.py", "acquire.py")


def schedule():
    for w in range(WEEKS):
        monday = START + timedelta(weeks=w)
        for half in range(ISSUES):
            yield monday+timedelta(hours=12*half)


def panel(path):
    raw = path.read_bytes()
    camps = [s for s in sites.read_sites(path) if s["kind"] in ("campground","dispersed")
             and s["review"]=="check_local" and s.get("forecast_point")=="rounded"]
    points = sorted({outlook.weather_point(s) for s in camps})
    collect.require(0<len(points)<=outlook.BATCH, "Expected one batch of opted-in camping leads")
    return camps,points,outlook.digest(raw)


def freeze(folder, roster):
    camps,points,sha = panel(roster)
    if folder.exists():
        collect.require(outlook.digest((folder/"panel.csv").read_bytes())==sha,
                        "Roster changed. Use a new snapshot for a new panel.")
    else:
        folder.mkdir(parents=True)
        with (folder/"panel.csv").open("xb") as out:
            out.write(roster.read_bytes())
        with (folder/"panel.sha256").open("x", encoding="ascii") as out:
            out.write(sha)
    check_panel(folder,sha)
    return camps,points,sha


def check_panel(folder,sha):
    collect.require((folder/"panel.sha256").read_text(encoding="ascii")==sha and
                    outlook.digest((folder/"panel.csv").read_bytes())==sha,"Panel checksum mismatch")


def file_for(folder,init):
    return folder/(init.strftime("%Y%m%d_%H")+".json.gz")


def read(path,init,points):
    record = json.loads(gzip.decompress(path.read_bytes()))
    collect.require(record["init"]==collect.stamp(init)+"Z","Wrong issue")
    collect.require(record["url"]==outlook.request_url(init,points),"Unexpected query")
    collect.require(record["source"]==SOURCE,"Unexpected provider")
    when = datetime.strptime(record["retrieved_utc"],"%Y-%m-%dT%H:%M:%SZ")
    collect.require(init<=when<=collect.now() and when>=START+timedelta(weeks=WEEKS),
                    "Invalid historical receipt clock")
    raw = record["body"].encode("utf-8")
    collect.require(record["sha256"]==outlook.digest(raw),"Body digest mismatch")
    grids = dict(zip(points,outlook.parse_run(raw,init,points),strict=True))
    seen = {}
    for g in grids.values():
        cell = (g["lat"],g["lon"])
        collect.require(seen.setdefault(cell,g)==g,"Shared model point has conflicting data")
    return record,grids


def fetch(folder):
    camps,points,_ = freeze(folder,sites.ROOT/"campsites.csv")
    print(len(camps),"eligible camps.",len(points),"rounded points. Retrospective requests only.",flush=True)
    failures = 0
    for init in schedule():
        target = file_for(folder,init)
        if target.is_file():
            read(target,init,points)
            continue
        # Respect limits even with 40 locations and nine days in one request.
        sleep(7)
        url = outlook.request_url(init,points)
        try:
            raw = collect.fetch(url)
            saved = dict(init=collect.stamp(init)+"Z",url=url,source=SOURCE,
                         retrieved_utc=collect.stamp(collect.now())+"Z",
                         body=raw.decode("utf-8"),sha256=outlook.digest(raw))
            outlook.parse_run(raw,init,points)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            failures += 1
            code = exc.code if isinstance(exc,HTTPError) else None
            print(init,"unavailable",type(exc).__name__,code or "",flush=True)
            if code in (400,401,403,429) or failures>=3:
                break
            continue
        with target.open("xb") as out:
            out.write(gzip.compress(json.dumps(saved).encode(),mtime=0))
        read(target,init,points)
        print(init, saved["sha256"][:10],saved["retrieved_utc"],flush=True)
    return int(failures>0)


def prepare(folder):
    camps,points,sha = panel(folder/"panel.csv")
    check_panel(folder,sha)
    issues,complete,omitted,week = [],[],[],[]
    cells = None
    for init in schedule():
        path = file_for(folder,init)
        if not path.is_file():
            issues.append(dict(init=collect.stamp(init)+"Z",missing=True))
            week.append(None)
        else:
            receipt,grids = read(path,init,points)
            layout = {p:(g["lat"],g["lon"]) for p,g in grids.items()}
            if cells is None:
                cells = layout
            collect.require(cells==layout,"Grid assignment changed during replay")
            issues.append(dict(init=receipt["init"],retrieved_utc=receipt["retrieved_utc"],
                               sha256=receipt["sha256"],archive_sha256=outlook.digest(path.read_bytes())))
            data = {}
            for s in camps:
                point = outlook.weather_point(s)
                data[s["id"]] = dict(grids[point],km=distance((s["lat"],s["lon"]),cells[point]))
            week.append(dict(init=receipt["init"],hours=outlook.HOURS,data=data))
        if len(week)==ISSUES:
            if None in week:
                omitted.append(issues[-ISSUES]["init"])
            else:
                complete.append(week)
            week = []
    manifest = dict(source=SOURCE,panel_sha256=sha,issues=issues,omitted_weeks=omitted,
                    planned=WEEKS*len(camps),camps=len(camps),points=len(points),
                    cells=len(set(cells.values())) if cells else 0,
                    code_sha256={name:outlook.digest(Path(__file__).with_name(name).read_bytes())
                                 for name in CODE},python=platform.python_version())
    if cells:
        manifest["geometry"] = geometry(camps,cells)
    return manifest,dict(sites=camps,weeks=complete,delays=DELAYS)


def geometry(camps,cells):
    """Count unordered pairs before applying fee, direction or other planner filters."""
    pins = [(s["lat"],s["lon"]) for s in camps]
    points = [cells[outlook.weather_point(s)] for s in camps]
    offsets = [distance(pin,point) for pin,point in zip(pins,points)]
    result = dict(median_km=median(offsets),max_km=max(offsets),over_9km=sum(d>9 for d in offsets))
    for radius in (10,20,100):
        same = [points[i]==points[j] for i,j in combinations(range(len(camps)),2)
                if distance(pins[i],pins[j])<=radius]
        result[f"within_{radius}km"] = dict(pairs=len(same),shared=sum(same))
    return result


def summarize(rows):
    pairs = [r for r in rows if r["kind"]!="watch"]
    changes = [r for r in pairs if r["target"]!=r["first"]["target"]]
    moves = [r for r in pairs if r["kind"]=="move"]
    no_gain = [r for r in moves if r["checks"][0]["after"]<=r["first"]["updatedHomeHours"]]
    # Count a latched review once. Multiple origins can propose the same destination.
    reviews = [r for r in rows if r["review"]]
    counts = Counter(r["kind"] for r in rows)
    def routes(records):
        return len({(r["init"],r["homeCell"],r["cell"]) for r in records})

    summary = dict(
        plans=len(rows),stay=counts["stay"],move=counts["move"],watch=counts["watch"],
        compared=len(pairs),daytime_changes=sum(r["first"]["top"]!=r["first"]["newTop"] for r in pairs),
        daytime_cell_changes=sum(r["first"]["topCell"]!=r["first"]["newTopCell"] for r in pairs),
        fresh_changes=len(changes),fresh_cell_changes=sum(r["cell"]!=r["first"]["cell"] for r in changes),
        transitions=dict(Counter(r["kind"]+"-"+r["first"]["kind"] for r in changes)),
        changed_without_review=sum(r["checks"][0]["state"]=="held" for r in changes),
        move_cell_pairs_by_week=routes(moves),no_gain_cell_pairs_by_week=routes(no_gain),
        moves_failing_recheck=sum(bool(r["first"]["originalMoveMisses"]) for r in moves),
        moves_no_hour_gain=len(no_gain),
        moves_no_hour_gain_held=sum(r["checks"][0]["state"]=="held" for r in no_gain),
        first_reviews=sum(r["review"]["index"]==1 for r in reviews),
        first_loss_four_held=sum(r["checks"][0]["before"]-r["checks"][0]["after"]>=4
                                 and r["checks"][0]["state"]=="held" for r in rows),
        reviews=len(reviews),review_type=dict(Counter(r["review"]["type"] for r in reviews)),
        review_kind=dict(Counter(r["kind"] for r in reviews)),
        target_cell_weeks=len({(r["init"],r["cell"]) for r in rows}),
        reviewed_cell_weeks=len({(r["init"],r["cell"]) for r in reviews}))
    if rows and "morning" in rows[0]:
        daily = [r for r in rows if r["morning"]["review"]]
        both = sum(bool(r["review"]) for r in daily)
        summary.update(morning_reviews=len(daily),both_schedules=both,
                       only_twice_daily=len(reviews)-both,only_morning=len(daily)-both)
    return summary


def reviewed_panel(original,roster):
    """Restrict the comparison to the same places, pins and approved forecast points."""
    revised = {s["id"]:s for s in sites.read_sites(roster)}
    fixed = ("state","lat","lon","coast","precision","kind","shore","forecast_point")
    for s in original:
        new = revised.get(s["id"])
        collect.require(new and all(s.get(k)==new.get(k) for k in fixed),
                        "Missing original camp or changed geography, type or forecast permission")
    return [revised[s["id"]] for s in original]


def replay(folder,roster=None):
    manifest,payload = prepare(folder)
    if roster is not None:
        manifest["reviewed_sha256"] = outlook.digest(roster.read_bytes())
        payload["reviewed"] = reviewed_panel(payload["sites"],roster)
        collect.require(manifest["reviewed_sha256"]==outlook.digest(roster.read_bytes()),
                        "Reviewed roster changed during load")
    js = Path(__file__).with_suffix(".js")
    # Keep private inputs out of the command line and suppress any error containing a site or pin.
    reply = subprocess.run(["node",str(js)],input=json.dumps(payload,allow_nan=False).encode(),
                           capture_output=True,check=True,timeout=120)
    result = json.loads(reply.stdout)
    collect.require([s["delay"] for s in result["series"]]==DELAYS,"Incomplete sensitivity analysis")
    expected = {(w[0]["init"][:19],s["id"]) for w in payload["weeks"] for s in payload["sites"]}
    for series in result["series"]:
        rows = series["rows"]
        collect.require(len(rows)==len(expected) and
                        {(r["init"][:19],r["origin"]) for r in rows}==expected and
                        all(len(r["checks"])==ISSUES-1 and
                            (series["delay"]!=10 or len(r["morning"]["checks"])==ISSUES//2-1)
                            for r in rows),"Unbalanced replay")
        series["summary"] = summarize(rows)
        series["weekly"] = {w[0]["init"]:summarize([r for r in rows if r["init"][:19]==w[0]["init"][:19]])
                            for w in payload["weeks"]}
    return dict(manifest=manifest,**result)


def save(folder,report):
    raw = json.dumps(report,sort_keys=True,indent=2,allow_nan=False).encode()
    target = folder/("replay-"+outlook.digest(raw)[:20]+".json")
    if target.exists():
        collect.require(target.read_bytes()==raw,"Existing report differs")
    else:
        with target.open("xb") as out:
            out.write(raw)
    return target


def weekly_csv(report):
    primary,early,late = report["series"]
    collect.require([s["delay"] for s in report["series"]]==DELAYS and not report["manifest"]["omitted_weeks"]
                    and len(primary["weekly"])==WEEKS,"Need all weeks for the aggregate table")
    fields = ["plans","watch","stay","move","compared","daytime_changes","fresh_changes",
              "changed_without_review","moves_no_hour_gain","first_loss_four_held",
              "first_reviews","reviews","target_cell_weeks",
              "reviewed_cell_weeks","morning_reviews","both_schedules"]
    transitions = ["move-stay","stay-move","move-move"]
    output = io.StringIO()
    writer = csv.writer(output,lineterminator="\n")
    writer.writerow(["week_utc",*fields,*transitions,"reviews_8h","reviews_11h"])
    for week,summary in sorted(primary["weekly"].items()):
        writer.writerow([week[:10],*[summary[k] for k in fields],
                         *[summary["transitions"].get(k,0) for k in transitions],
                         early["weekly"][week]["reviews"],late["weekly"][week]["reviews"]])
    return output.getvalue()


def catalog_csv(report):
    """Fresh decisions and saved-plan checks use different denominators."""
    primary = report["series"][0]
    manifest = report["manifest"]
    collect.require("reviewed_sha256" in manifest and primary["delay"]==10 and
                    not manifest["omitted_weeks"] and len(primary["weekly"])==WEEKS,
                    "Need a reviewed roster and all weeks")
    output = io.StringIO()
    writer = csv.writer(output,lineterminator="\n")
    columns = ["origins","excluded_origins","moves","excluded_moves","same_move","different_move",
               "move_to_stay","move_to_watch","new_move","stay_watch_changes","access_reviews","notes_only",
               "wind_reviews","both_reviews"]
    writer.writerow(["week_utc",*columns])
    for week,summary in sorted(primary["weekly"].items()):
        counts = Counter()
        for row in primary["rows"]:
            if row["init"][:19]!=week[:19]:
                continue
            current = row["catalog"]
            old,new = row["kind"],current["kind"]
            counts["origins"] += 1
            counts["moves"] += old=="move"
            if new=="excluded":
                counts["excluded_origins"] += 1
                counts["excluded_moves"] += old=="move"
            elif old==new=="move":
                counts["same_move" if row["target"]==current["target"] else "different_move"] += 1
            elif old=="move":
                counts["move_to_"+new] += 1
            elif new=="move":
                counts["new_move"] += 1
            elif old!=new:
                counts["stay_watch_changes"] += 1
            fields = set(current["fields"])
            counts["wind_reviews"] += bool(row["review"])
            if fields:
                counts["access_reviews"] += 1
                counts["notes_only"] += fields<={"access_notes","overnight_evidence","fee_detail"}
                counts["both_reviews"] += bool(row["review"])
        collect.require(counts["origins"]==summary["plans"]==manifest["camps"] and
                        counts["moves"]==summary["move"]==sum(counts[k] for k in
                            ("excluded_moves","same_move","different_move","move_to_stay","move_to_watch")),
                        "Unbalanced catalog comparison")
        writer.writerow([week[:10],*(counts[k] for k in columns)])
    return output.getvalue()


def move_weeks(report):
    primary = report["series"][0]
    collect.require(primary["delay"]==10 and not report["manifest"]["omitted_weeks"]
                    and len(primary["weekly"])==WEEKS,"Need all weeks for the move tests")
    for week,summary in sorted(primary["weekly"].items()):
        moves = [r for r in primary["rows"] if r["init"][:19]==week[:19] and r["kind"]=="move"]
        collect.require(len(moves)==summary["move"],"Incomplete move roster")
        yield week[:10],summary["move_cell_pairs_by_week"],moves


def alerts_csv(report):
    """Recheck the first alert's exact hours at the next simulated opening."""
    primary,early,late = report["series"]
    collect.require([s["delay"] for s in report["series"]]==DELAYS and not report["manifest"]["omitted_weeks"]
                    and len(primary["weekly"])==WEEKS,"Need all weeks for alert timing")
    output = io.StringIO()
    writer = csv.writer(output,lineterminator="\n")
    outcomes = ["repeated","below_trigger","partial","elapsed","last"]
    writer.writerow(["schedule","plans","alerts","cell_weeks","min_lead_h","max_lead_h",
                     "starts_outside_daytime",*outcomes,"comparable_cell_weeks","repeated_cell_weeks"])
    for name,series in [("10h",primary),("8h",early),("11h",late),("morning",primary)]:
        rows = series["rows"]
        groups,compared,repeated = set(),set(),set()
        counts,leads = Counter(),[]
        outside = 0
        for row in rows:
            run = row["morning"] if name=="morning" else row
            alert = run["review"]
            if not alert:
                continue
            group = row["init"],row["cell"]
            groups.add(group)
            dt = datetime.fromisoformat(alert["firstHour"])-datetime.fromisoformat(alert["simulated"])
            lead = dt.total_seconds()/3600
            collect.require(lead>=0 and lead.is_integer() and 0<=alert["localHour"]<24,"Invalid alert clock")
            leads.append(int(lead))
            outside += not 9<=alert["localHour"]<17
            result = alert["followUp"]
            collect.require(result in outcomes and (result=="last")==(
                alert["index"]==len(run["checks"])),"Unexpected alert follow-up")
            counts[result] += 1
            if result in ("repeated","below_trigger"):
                compared.add(group)
                if result=="repeated":
                    repeated.add(group)
        writer.writerow([name,len(rows),len(leads),len(groups),min(leads,default=""),max(leads,default=""),
                         outside,*[counts[k] for k in outcomes],len(compared),len(repeated)])
    return output.getvalue()


def detour_csv(report):
    """Count hypothetical detours that vetoed the original trip at each distance."""
    output = io.StringIO()
    writer = csv.writer(output,lineterminator="\n")
    writer.writerow(["week_utc","moves","cell_pairs","extra_50_km_short","extra_100_km_short"])
    for date,pairs,moves in move_weeks(report):
        totals = [0,0]
        for row in moves:
            trip = row["detours"]
            for i,extra in enumerate((50,100)):
                short = trip["directCeiling"]+extra>trip["limit"]
                collect.require(trip["short"][i] is short,"Detour result differs from distance cutoff")
                totals[i] += short
        writer.writerow([date,len(moves),pairs,*totals])
    return output.getvalue()


def wind_test_csv(report):
    """Supplemental comparison of two what-ifs with the next forecast for the original route."""
    output = io.StringIO()
    writer = csv.writer(output,lineterminator="\n")
    writer.writerow(["week_utc","moves","cell_pairs","calmer_short","windier_short","both_short",
                     "either_short","arrival_only","next_short","either_and_next_short"])
    for date,pairs,moves in move_weeks(report):
        counts = Counter()
        for row in moves:
            test = row["windTest"]
            collect.require(test["mph"]==2,"Unexpected wind adjustment")
            a,b = (test[k]["result"] for k in ("calmer","windier"))
            calmer,windier = (x not in ("passes","conditional") for x in (a,b))
            later = bool(row["first"]["originalMoveMisses"])
            counts["calmer"] += calmer
            counts["windier"] += windier
            counts["both"] += calmer and windier
            counts["either"] += calmer or windier
            counts["arrival"] += not (calmer or windier) and "conditional" in (a,b)
            counts["next"] += later
            counts["overlap"] += (calmer or windier) and later
        writer.writerow([date,len(moves),pairs,
                         *[counts[k] for k in ("calmer","windier","both","either","arrival","next","overlap")]])
    return output.getvalue()


def describe(report):
    m = report["manifest"]
    print(m["camps"],"camps.",m["points"],"rounded points.",m["cells"],"model cells.")
    missing = sum(item.get("missing",False) for item in m["issues"])
    print(m["planned"],"planned scenarios.",missing,"missing issues.",len(m["omitted_weeks"]),"incomplete weeks.")
    primary = report["series"][0]["summary"]
    print("Opening decisions",primary["stay"],"stay,",primary["move"],"move,",primary["watch"],"watch.")
    print("Different camps after 12 hours in",primary["compared"],"comparable scenarios")
    print("  Highest Daytime",primary["daytime_changes"],"   Fresh planner",primary["fresh_changes"])
    print("  Of those fresh changes,",primary["changed_without_review"],"kept the original without an alert.")
    print("Early reviews over the whole plan")
    for series in report["series"]:
        s = series["summary"]
        print(f'  Both runs at +{series["delay"]}h    {s["reviews"]} of {s["plans"]}')
    if primary["plans"]:
        print(f'  Mornings at 16 UTC    {primary["morning_reviews"]} of {primary["plans"]}')
    print("Exploratory forecast changes only. No trips or measured outcomes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--fetch",action="store_true",help="Collect missing issues in the private snapshot")
    actions.add_argument("--save",action="store_true",help="Keep a private report with simulated decisions")
    actions.add_argument("--weekly",action="store_true",help="Print complete, aggregate weekly counts as CSV")
    actions.add_argument("--wind-test",action="store_true",help="Print aggregate 2 mph scenarios as CSV")
    actions.add_argument("--alerts",action="store_true",help="Print first warning timing and next-check counts")
    actions.add_argument("--detours",action="store_true",help="Print aggregate 50 and 100 km detour tests")
    actions.add_argument("--catalog",type=Path,metavar="CSV",help="Compare access and fees on the original pins")
    args = parser.parse_args()
    if args.fetch:
        return fetch(ROOT)
    if not (ROOT/"panel.csv").exists():
        parser.error("Private snapshot missing. Read research/stability.md before using --fetch.")
    report = replay(ROOT,args.catalog)
    m = report["manifest"]
    if args.catalog:
        print(catalog_csv(report),end="")
        return 0
    if args.alerts:
        print(alerts_csv(report),end="")
        return 0
    if args.weekly or args.wind_test or args.detours:
        if m["omitted_weeks"]:
            parser.error("Weekly export requires the complete snapshot.")
        export = detour_csv if args.detours else wind_test_csv if args.wind_test else weekly_csv
        print(export(report),end="")
        return 0
    describe(report)
    if args.save:
        print("Private report",save(ROOT,report).name)
    return int(bool(m["omitted_weeks"]))


if __name__=="__main__":
    raise SystemExit(main())
