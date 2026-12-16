"""Same issue and stay length, different dates. Private replay and public aggregates."""
import argparse
import csv
from datetime import datetime, timedelta
import json
from math import floor
from pathlib import Path
import subprocess

from collect import require
import drive_study
from evaluate import distance
from lead_study import days_at_point
from outlook import digest
import stability
from warning_study import table

HERE = Path(__file__).resolve().parent
DESIGN = "77a3a5b2ab64df52d04aedd851df3c764102266b80a400c724f3bf0aa92280eb"
REPORT = HERE/"summary"/"window_starts.csv"
WEEKDAYS = ("mon","tue","wed","thu")
GROUPS = ("neither","early_only","later_only","same","different")


def decision(origin, sites, cells, values):
    """Rebuild the threshold tests and the winner from raw hourly scores."""
    def km(k):
        return distance(*[(sites[i]["lat"],sites[i]["lon"]) for i in (origin,k)])
    def average(k,i):
        return sum(row[i] for row in values[k])/3
    def comfortable(k):
        return sum(len(row[2]) for row in values[k])
    choices = [k for k,s in sites.items() if s["fee_status"] in ("free_verified","free_reported")
               and cells[k]!=cells[origin] and km(k)<=100]
    passed = []
    for k in choices:
        delta = [b[0]-a[0] for a,b in zip(values[origin],values[k],strict=True)]
        if (average(origin,0)<80 and average(k,0)>=60 and
                average(k,0)-average(origin,0)>=15+km(k)/20 and
                average(k,1)-average(origin,1)>=10 and comfortable(k)-comfortable(origin)>=3 and
                sum(x>=10 for x in delta)>=2 and min(delta)>=-10):
            passed.append(k)
    passed.sort(key=lambda k:(-floor(average(k,0)-km(k)/20+.5),km(k),k))
    return dict(kind="move" if passed else "stay" if choices else "watch",
                target=passed[0] if passed else origin,qualified=passed)


def category(a,b):
    if a["kind"]!="move":
        return "later_only" if b["kind"]=="move" else "neither"
    if b["kind"]!="move":
        return "early_only"
    return "same" if a["target"]==b["target"] else "different"


def audit(rows,data):
    roster = {s["id"]:s for s in data["sites"]}
    by_key = {(r["init"],r["origin"]):r for r in rows}
    require(len(by_key)==len(rows)==736,"Missing or duplicate openings")
    for week in data["weeks"]:
        monday = datetime.fromisoformat(week[0]["init"])
        require(monday.weekday()==0 and monday.hour==0,"Wrong issue")
        for i,day in enumerate(WEEKDAYS):
            run = week[2*i]
            date = monday+timedelta(days=i)
            require(datetime.fromisoformat(run["init"])==date,"Wrong opening day")
            dates = [date.date()+timedelta(days=j) for j in range(1,6)]
            cells = {k:(g["lat"],g["lon"]) for k,g in run["data"].items()}
            samples = {k:days_at_point(run,s,dates) for k,s in roster.items()}
            for key,start in (("early",0),("later",2)):
                subset = {k:s[start:start+3] for k,s in samples.items()}
                for k in roster:
                    row = by_key[run["init"],k]
                    choice = decision(k,roster,cells,subset)
                    labels = [datetime.strptime(d,"%b %d, %Y").date() for d in row[key]["dates"]]
                    require(row[key]==dict(choice,dates=row[key]["dates"]) and labels==dates[start:start+3],
                            "Planner differs from raw dates, scores or ranking")
                    row.update(week=monday.date().isoformat(),weekday=day)
    require(all("week" in r for r in rows),"Unexpected opening")
    with (REPORT.parent/"map_shortcuts.csv").open(encoding="utf8") as stream:
        prior = [a for a in csv.DictReader(stream) if a["days"]=="3"]
    require(len(prior)==16,"Missing original rows")
    for a in prior:
        group = [r["early"] for r in rows if r["week"]==a["week_utc"]
                 and (r["weekday"]=="mon")==(a["starts"]=="mon")]
        require(len(group)==int(a["origins"]) and sum(r["kind"]=="move" for r in group)==int(a["move"])
                and sum(len(r["qualified"]) for r in group)==int(a["choices"]),"Original counts changed")


def summarize(rows):
    report = []
    for week in ["all",*sorted({r["week"] for r in rows})]:
        for weekday in (*WEEKDAYS,"all"):
            group = [r for r in rows if (week=="all" or r["week"]==week)
                     and (weekday=="all" or r["weekday"]==weekday)]
            counts = dict.fromkeys(GROUPS,0)
            affected = []
            for r in group:
                label = category(r["early"],r["later"])
                counts[label] += 1
                if label not in ("same","neither"):
                    affected.append(r)
            stays = sum(r["early"]["kind"]==r["later"]["kind"]=="stay" for r in group)
            watches = sum(r["early"]["kind"]==r["later"]["kind"]=="watch" for r in group)
            require(stays+watches==counts["neither"],"Alternative availability changed")
            report.append(dict(week=week,opening=weekday,starts=len(group),**counts,both_stay=stays,
                               both_watch=watches,changed=len(affected),
                               origins=len({r["origin"] for r in affected}),
                               weeks=len({r["week"] for r in affected})))
    return report


def run():
    require(digest((HERE/"window_design.md").read_text(encoding="utf8").encode())==DESIGN,"Design changed")
    manifest,data = drive_study.inputs()
    manifest["window_design"] = DESIGN
    manifest["window_code"] = {name:digest((HERE/name).read_bytes()) for name in (
        "window_study.js","window_study.py","lead_study.py","warning_study.py","evaluate.py",
        "stability.py","stability.js","planner.js","wind.js")}
    call = subprocess.run(["node",str(HERE/"window_study.js")],input=json.dumps(data,allow_nan=False).encode(),
                          check=True,stdout=subprocess.PIPE,timeout=120)
    result = json.loads(call.stdout)
    audit(result["rows"],data)
    return dict(**result,manifest=manifest,counts=summarize(result["rows"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--save",action="store_true")
    action.add_argument("--verify",action="store_true")
    action.add_argument("--csv",action="store_true")
    args = parser.parse_args()
    report = run()
    if args.save:
        folder = drive_study.OUTPUT.parent/"window-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private report",stability.save(folder,report).name)
    if args.verify:
        require(REPORT.read_text(encoding="utf8")==table(report["counts"]),"Changed opening counts")
    print(table([r for r in report["counts"] if args.csv or r["week"]=="all"]),end="")


if __name__=="__main__":
    main()
