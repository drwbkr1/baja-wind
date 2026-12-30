"""When does a fixed drive earn more forecast comfortable hours? No downloads."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import subprocess

from collect import require
import drive_study
from outlook import digest
import stability
from warning_study import score, table

HERE = Path(__file__).resolve().parent
REPORT = HERE/"summary"/"hour_lead.csv"
DESIGN = "ba53e6f042a47201c6ab5651b4039233b04ddde4161c92d29e126d6169df41d3"
SETUPS = (9,12,15,17)


def days_at_point(run, site, dates):
    """Independent calendar and raw wind check for this Oct–Nov 2026 sample only."""
    grid = run["data"][site["id"]]
    init = datetime.fromisoformat(run["init"])
    require(site["state"] in ("BC","BCS") and init.year==2026 and init.month in (10,11),
            "Outside replay calendar")
    # The repeated 1 AM on Nov 1 in BC contributes two non-daytime hours.
    change = datetime(2026,11,1,9,tzinfo=timezone.utc)
    samples = {date:[] for date in dates}
    for h in range(216):
        utc = init+timedelta(hours=h)
        local = utc-timedelta(hours=8 if site["state"]=="BC" and utc>=change else 7)
        if local.date() in samples:
            samples[local.date()].append((local.hour,score(grid,h)))

    result = []
    for date,hours in samples.items():
        repeated = date.isoformat()=="2026-11-01" and site["state"]=="BC"
        require([h for h,_ in hours]==[0]+[1]*int(repeated)+list(range(1,24)), "Incomplete date")
        day = [(h,v) for h,v in hours if 9<=h<17]
        daytime = sum(v for _,v in day)/8
        other = sum(v for h,v in hours if not 9<=h<17)/(len(hours)-8)
        result.append((daytime,0.75*daytime+0.25*other,[h for h,v in day if v>=80]))
    return result


def check(pair, hour, km, reference, dates):
    """Recompute cumulative totals, the last reset and all move tests from raw values."""
    here,away = pair
    n = len(dates)
    balance, stay, move = [], 0, 0
    require(len(reference["rows"])==n, "Wrong window")
    for i,r in enumerate(reference["rows"]):
        stay += len(here[i][2])
        move += sum(i>0 or h>=hour for h in away[i][2])
        require(r==dict(date=dates[i],stay=stay,low=move,high=move), "Wrong running totals")
        balance.append(move-stay)
    day = 1+max((i for i,value in enumerate(balance) if value<=0),default=-1)
    lead = dates[day] if day<n else None
    require(reference["lateLead"]==reference["earlyLead"]==lead and
            reference["stay"]==stay and reference["low"]==reference["high"]==move, "Lead changed")
    changes = [b[0]-a[0] for a,b in zip(here,away)]
    return (sum(a[0] for a in here)/n<80 and sum(b[0] for b in away)/n>=60
            and sum(changes)/n>=15+km/20 and sum(b[1]-a[1] for a,b in zip(here,away))/n>=10
            and sum(v>=10 for v in changes)>n/2 and min(changes)>=-10 and balance[-1]>=n)


def audit(rows, data, inspect_stretches=None):
    roster = {s["id"]:s for s in data["sites"]}
    issues = {}
    for week in data["weeks"]:
        for i in (0,2,4,6):
            instant = datetime.fromisoformat(week[i]["init"])
            require(instant.hour==0 and instant.weekday()==i//2 and
                    datetime.fromisoformat(week[i+1]["init"])==instant+timedelta(hours=12), "Date mismatch")
            issues[int(instant.timestamp()*1000)] = week[i:i+2]
    expected = {(t,k,d) for t in issues for k in roster for d in (3,5)}
    require(len(expected)==1472,"Missing inputs")
    for r in rows:
        key = r["init"],r["origin"],r["days"]
        require(key in expected,"Missing or repeated opening")
        expected.remove(key)
        start = datetime.fromtimestamp(r["init"]/1000,timezone.utc).date()
        r["week"] = (start-timedelta(days=start.weekday())).isoformat()
        if r["kind"]!="move":
            require(r["kind"] in ("stay","watch") and "tests" not in r,"Unexpected comparison")
            continue
        dates = [start+timedelta(days=i) for i in range(1,r["days"]+1)]
        require([datetime.strptime(d,"%b %d, %Y").date() for d in r["dates"]]==dates, "Plan dates")
        runs = issues[r["init"]]
        sites = [roster[k] for k in (r["origin"],r["target"])]
        require(r["cells"][0]!=r["cells"][1] and 0<r["km"]<=100,"Ineligible destination")
        for run in runs:
            for site,cell in zip(sites,r["cells"]):
                grid = run["data"][site["id"]]
                require(list(map(float,cell.split(",")))==[grid["lat"],grid["lon"]],"Changed forecast cell")
        first,second = [[days_at_point(run,s,dates) for s in sites] for run in runs]
        require([(t["hour"],t["km"]) for t in r["tests"]]==
                [(h,k) for h in SETUPS for k in (None,math.ceil(r["km"])+50)], "Wrong scenarios")
        for trial in r["tests"]:
            km = trial["km"] or r["km"]
            ok = check(first,trial["hour"],km,trial["first"],r["dates"])
            require(ok==trial["pass"]==("update" in trial),"Incorrect travel test")
            if inspect_stretches:
                inspect_stretches(first,trial["hour"],trial["opening"],r["dates"])
            if ok:
                u = trial["update"]
                require(isinstance(u["review"],bool) and
                        check(second,trial["hour"],km,u["second"],r["dates"])==u["pass"],"Incorrect next test")
                if inspect_stretches:
                    inspect_stretches(second,trial["hour"],u["following"],r["dates"])
    require(not expected,"Lost opening")
    with (REPORT.parent/"map_shortcuts.csv").open(encoding="utf8") as f:
        for unit in csv.DictReader(f):
            group = [r for r in rows if r["week"]==unit["week_utc"] and r["days"]==int(unit["days"])
                     and (datetime.fromtimestamp(r["init"]/1000,timezone.utc).weekday()==0)==(unit["starts"]=="mon")]
            require(len(group)==int(unit["origins"]) and sum(r["kind"]=="move" for r in group)==int(unit["move"]),
                    "Original proposal count changed")


def summarize(rows):
    report = []
    for days in (5,3):
        sample = [r for r in rows if r["days"]==days]
        for week in ["all"]+sorted({r["week"] for r in sample}):
            group = [r for r in sample if week=="all" or r["week"]==week]
            for hour in SETUPS:
                for extra in (False,True):
                    tests = [(r,t) for r in group for t in r.get("tests",[]) if
                             t["hour"]==hour and bool(t["km"])==extra]
                    passed = [(r,t) for r,t in tests if t["pass"]]
                    count = dict(days=days,week=week,setup=hour,road="plus50" if extra else "direct",
                                 openings=len(group),proposed=len(tests),passed=len(passed),
                                 pairs=len({(r["origin"],r["target"]) for r,_ in passed}),
                                 cell_pairs=len({tuple(r["cells"]) for r,_ in passed}))
                    count.update(dict.fromkeys(("day_one","day_two","day_three","day_four","day_five",
                                                "last_day","lost_first_lead","review","no_net_gain",
                                                "repeat","repeat_review","earlier","same","later"),0))
                    for r,t in passed:
                        first = t["first"]
                        day = r["dates"].index(first["earlyLead"])
                        count[("day_one","day_two","day_three","day_four","day_five")[day]] += 1
                        count["last_day"] += day==days-1
                        start = first["rows"][0]
                        count["lost_first_lead"] += start["low"]>start["stay"] and day>0
                        update = t["update"]
                        revised = update["second"]["earlyLead"]
                        count["review"] += update["review"]
                        count["no_net_gain"] += revised is None
                        if update["pass"]:
                            count["repeat"] += 1
                            count["repeat_review"] += update["review"]
                            new_day = r["dates"].index(revised)
                            count["earlier" if new_day<day else "same" if new_day==day else "later"] += 1
                    report.append(count)
    return report


def run(inspect_stretches=None):
    require(digest((HERE/"lead_design.md").read_text(encoding="utf8").encode())==DESIGN, "Changed design")
    manifest,data = drive_study.inputs()
    manifest["lead_design"] = DESIGN
    manifest["lead_code"] = {name:digest((HERE/name).read_bytes()) for name in
                            ("lead_study.py","lead_study.js","warning_study.py","stability.js","planner.js","wind.js")}
    result = subprocess.run(["node",str(HERE/"lead_study.js")],check=True,stdout=subprocess.PIPE,
                            input=json.dumps(data,allow_nan=False).encode(),timeout=120)
    report = json.loads(result.stdout)
    audit(report["rows"],data,inspect_stretches)
    return dict(**report,manifest=manifest,counts=summarize(report["rows"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--verify",action="store_true")
    action.add_argument("--save",action="store_true")
    action.add_argument("--csv",action="store_true")
    args = parser.parse_args()
    report = run()
    if args.save:
        folder = drive_study.OUTPUT.parent/"lead-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private report",stability.save(folder,report).name)
    if args.verify:
        require(REPORT.read_text(encoding="utf8")==table(report["counts"]),"Published counts changed")
    print(table([r for r in report["counts"] if args.csv or r["week"]=="all"]),end="")


if __name__=="__main__":
    main()
