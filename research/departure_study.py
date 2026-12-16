"""Check later starts against departure-day forecasts. No network or user decisions."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess

from collect import require
from evaluate import distance
from lead_study import days_at_point
from outlook import digest
import stability
import warning_study as warn
import window_study

HERE = Path(__file__).resolve().parent
REPORT = HERE/"summary"/"departure_hours.csv"
DESIGN = "2a31720471d2d161670a6a0880979ad74124a17625617df536718e2873d8a9d4"
DAYS = ("mon","tue","wed")
SETUP = (12,15,17)
CHANGE = datetime(2026,11,1,9,tzinfo=timezone.utc)


def local(t,site):
    require(site["state"] in ("BC","BCS") and t.year==2026 and 10<=t.month<=12,"Unexpected calendar")
    return t-timedelta(hours=8 if site["state"]=="BC" and t>=CHANGE else 7)


def first_warning(runs,pair,dates):
    """Rescan each visit from the original hourly winds and planned locations."""
    base = datetime.fromisoformat(runs[0]["init"])
    here,away = pair
    for i,run in enumerate(runs[1:],1):
        last = None
        for n,date in enumerate(dates):
            site = here if n<2 else away
            k = site["id"]
            daytime = []
            for lead in range(12*i+10,216):
                t = local(base+timedelta(hours=lead),site)
                if t.date()!=date or n==2 and t.hour<9 or n==4 and t.hour>=17:
                    continue
                old = warn.score(runs[0]["data"][k],lead)
                new = warn.score(run["data"][k],lead-12*i)
                if warn.drop(old,new,"consecutive"):
                    if last==(k,lead-1):
                        return i,k,"consecutive",date
                    last = k,lead
                if 9<=t.hour<17:
                    daytime.append((old,new))
            if len(daytime)>=3 and warn.drop(*(sum(col)/len(daytime) for col in zip(*daytime)),"daytime"):
                return i,k,"daytime",date
    return None


def full_check(pair,run,dates,hour):
    """The last pre-departure issue still supports complete dates."""
    here,away = [days_at_point(run,s,dates) for s in pair]
    km = distance(*[(s["lat"],s["lon"]) for s in pair])
    change = [b[0]-a[0] for a,b in zip(here,away,strict=True)]
    if (sum(a[0] for a in here)/3>=80 or sum(b[0] for b in away)/3<60 or
            sum(change)/3<15+km/20 or sum(b[1]-a[1] for a,b in zip(here,away))/3<10 or
            sum(d>=10 for d in change)<2 or min(change)<-10):
        return "short"
    def gain(by):
        return (sum(h>=by for h in away[0][2])+sum(len(s[2]) for s in away[1:])
                -sum(len(s[2]) for s in here))
    return "short" if gain(hour or 9)<3 else "conditional" if gain(hour or 17)<3 else "enough"


def count_hours(site,run,dates,now):
    """Individually select every full local slot at or after the check."""
    start = datetime.fromisoformat(run["init"])
    good = []
    expected = []
    for lead in range(216):
        t = start+timedelta(hours=lead)
        stamp = local(t,site)
        if t>=now and stamp.date() in dates and 9<=stamp.hour<17:
            expected.append((stamp.date(),stamp.hour))
            if warn.score(run["data"][site["id"]],lead)>=80:
                good.append((stamp.date(),stamp.hour))
    first = local(now,site).hour+1  # All checks are on the half hour.
    require(expected==[(d,h) for d in dates for h in range(first if d==dates[0] else 9,17)],
            "Remaining calendar incomplete")
    return first,{h:sum(d!=dates[0] or slot>=h for d,slot in good) for h in range(first,18)}


def audit_drive(row,runs,pair):
    start = datetime.fromisoformat(runs[0]["init"])
    require(all(datetime.fromisoformat(r["init"])==start+timedelta(hours=12*i)
                for i,r in enumerate(runs)) and len(runs)==7,"Issue schedule")
    dates = [start.date()+timedelta(days=n) for n in range(1,6)]
    require([datetime.strptime(d,"%b %d, %Y").date() for d in row["dates"]]==dates,"Wrong planned stay")
    alarm = first_warning(runs,pair,dates)
    a = row["alarm"]
    observed = (a["i"],a["site"],a["type"],datetime.strptime(a["date"],"%b %d, %Y").date()) if a else None
    require(observed==alarm,"Wrong warning or site")
    dates = dates[2:]
    before = row["before"]
    require(before["review"]==bool(alarm and alarm[0]<=5)
            and before["outcome"]==full_check(pair,runs[5],dates,None),"Wrong prior check")
    if not before["review"]:
        require(before["noon"]==full_check(pair,runs[5],dates,12),"Noon full check")
    now = start+timedelta(days=3,hours=17,minutes=30)
    totals = {}
    for key,run in (("original",runs[0]),("current",runs[6])):
        (h,home),(d,dest) = [count_hours(s,run,dates,now) for s in pair]
        require([h,d]==row["first"] and row[key]==dict(stay=home[h],low=dest[17],high=dest[d]),
                "Wrong remaining hours")
        totals[key] = dest
    if alarm:
        require("setups" not in row,"Warning must take precedence")
    else:
        require(row["setups"]==[dict(hour=h,saved=totals["original"][h],latest=total)
                                for h,total in totals["current"].items()],"Setup comparison mismatch")


def audit(rows,data):
    # Match every start and destination against the separately audited ranking.
    prior = {(r["init"],r["origin"]):r["later"] for r in window_study.run()["rows"] if r["weekday"] in DAYS}
    indexed = {(r["init"],r["origin"]):r for r in rows}
    require(len(indexed)==len(rows)==len(prior)==552,"Missing or duplicate openings")
    roster = {s["id"]:s for s in data["sites"]}
    for week in data["weeks"]:
        for i,day in enumerate(DAYS):
            runs = week[2*i:2*i+7]
            init = runs[0]["init"]
            stamp = round(datetime.fromisoformat(init).timestamp()*1000)
            for k in roster:
                row = indexed[stamp,k]
                old = prior[init,k]
                require((row["kind"],row["target"])==(old["kind"],old["target"]),"Changed decision")
                row.update(week=week[0]["init"][:10],opening=day)
                if row["kind"]=="move":
                    audit_drive(row,runs,[roster[k],roster[row["target"]]])
    with window_study.REPORT.open(encoding="utf8") as f:
        for old in csv.DictReader(f):
            if old["opening"] not in DAYS or old["week"]=="all":
                continue
            group = [r for r in rows if r["week"]==old["week"] and r["opening"]==old["opening"]]
            moves = sum(int(old[f]) for f in ("later_only","same","different"))
            require(len(group)==23 and sum(r["kind"]=="move" for r in group)==moves,"Publication mismatch")


def summary(group):
    moves = [r for r in group if r["kind"]=="move"]
    clear = [r for r in moves if not r["alarm"]]
    count = dict(starts=len(group),stay=sum(r["kind"]=="stay" for r in group),
                 watch=sum(r["kind"]=="watch" for r in group),moves=len(moves),
                 pairs=len({(r["origin"],r["target"]) for r in moves}),weeks=len({r["week"] for r in moves}),
                 home_review=sum(r["alarm"]["site"]==r["origin"] for r in moves if r["alarm"]),
                 away_review=sum(r["alarm"]["site"]==r["target"] for r in moves if r["alarm"]),
                 checked=len(clear))
    count.update(dict.fromkeys(("prior_full","prior_conditional","prior_short","prior_noon",
                                "saved_noon","noon","lost_update","gained_update",
                                "lost_at_15","kept_at_15","lost_at_17","kept_at_17","prior_and_noon",
                                "prior_only","noon_only","neither"),0))
    for r in clear:
        require(not r["before"]["review"],"Lost warning")
        times = {s["hour"]:s for s in r["setups"]}
        saved = times[12]["saved"]-r["original"]["stay"]>=3
        noon,mid,late = [times[h]["latest"]-r["current"]["stay"]>=3 for h in SETUP]
        require(noon>=mid>=late,"Later setup cannot increase the hours gain")
        prior = r["before"]["noon"]=="enough"
        category = {"enough":"prior_full","conditional":"prior_conditional","short":"prior_short"}
        count[category[r["before"]["outcome"]]] += 1
        count["prior_noon"] += prior
        count["saved_noon"] += saved
        count["noon"] += noon
        count["lost_update"] += saved and not noon
        count["gained_update"] += not saved and noon
        count["lost_at_15"] += noon and not mid
        count["kept_at_15"] += mid
        count["lost_at_17"] += noon and not late
        count["kept_at_17"] += late
        count["prior_and_noon" if prior and noon else "prior_only" if prior else "noon_only" if noon else "neither"] += 1
    return count


def run():
    require(digest((HERE/"departure_design.md").read_text(encoding="utf8").encode())==DESIGN,"Design changed")
    manifest,data,_ = warn.inputs()
    manifest.update(extra=warn.load_extra(data),design=DESIGN)
    manifest["departure_code"] = {k:digest((HERE/k).read_bytes()) for k in (
        "departure_study.py","departure_study.js","window_study.py","window_study.js","warning_study.py",
        "lead_study.py","evaluate.py","stability.py","stability.js","planner.js","wind.js")}
    call = subprocess.run(["node",str(HERE/"departure_study.js")],input=json.dumps(data,allow_nan=False).encode(),
                          check=True,stdout=subprocess.PIPE,timeout=120)
    result = json.loads(call.stdout)
    rows = result["rows"]
    audit(rows,data)
    counts = [dict(week=w,opening=d,**summary([r for r in rows if (w=="all" or r["week"]==w)
                                               and (d=="all" or r["opening"]==d)]))
              for w in ["all",*sorted({r["week"] for r in rows})] for d in (*DAYS,"all")]
    return dict(**result,manifest=manifest,counts=counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--save",action="store_true")
    action.add_argument("--verify",action="store_true")
    action.add_argument("--csv",action="store_true")
    args = parser.parse_args()
    report = run()
    if args.save:
        folder = warn.ROOT.parent/"departure-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private report",stability.save(folder,report).name)
    if args.verify:
        require(REPORT.read_text(encoding="utf8")==warn.table(report["counts"]),"Departure results changed")
    print(warn.table([r for r in report["counts"] if args.csv or r["week"]=="all"]),end="")


if __name__=="__main__":
    main()
