"""What can a saved drive still check at 8 AM? Offline December forecasts only."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from math import isclose
import subprocess

from checkins import hourly
from collect import require
from evaluate import distance
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, offset, stamp
from stability import save
import stay

PLAN = "6cf4abd3c66178ef345b9b961ad581ef715f178fa4f8e7615a1f1735f8666dcd"
ROOT = stay.ROOT.parent/"daybreak-v1"
REASONS = ("already-comfortable","destination","daytime","consistency","worse-day")
EPOCH = datetime(1970,1,1)


def hours(run,site,first):
    grid = run["data"][site["id"]]
    lead = (first+offset(site)-stamp(run["init"]))//HOUR
    require(lead>=0 and lead+120<=run["hours"], "Outside the five dates")
    return [hourly(grid["speed"][i],grid["gust"][i],5,15) for i in range(lead,lead+120)]


def warning(old,new,start):
    previous = False
    for i in range(start,113):
        severe = old[i]-new[i]>=30 and new[i]<40
        if severe and previous:
            return True
        previous = severe
    for i in range(9,120,24):
        before,after = (sum(v[i:i+8])/8 for v in (old,new))
        if before-after>=20 and after<60:
            return True
    return False


def calculate(home,away,km):
    def means(v):
        return [sum(v[h:h+8])/8 for h in range(9,120,24)]
    a,b = means(home),means(away)
    here,there = sum(a)/5,sum(b)/5
    delta = [y-x for x,y in zip(a,b,strict=True)]
    wins = sum(d>=10 for d in delta)
    gain = there-here
    failed = (here>=80,there<60,gain<15+.05*km,wins<3,min(delta)<-10)
    misses = [k for k,f in zip(REASONS,failed,strict=True) if f]
    limit = None if failed[2] else max(k for k in range(1701) if gain>=15+.05*k)
    net = sum(int(away[i]>=80 and i>=12)-int(home[i]>=80) for i in range(120) if 9<=i%24<17)
    return net,dict(here=here,there=there,gain=gain,wins=wins,needed=3,threshold=10,limit=limit,
                    requiredGain=15+.05*km,worst=min(delta),index=delta.index(min(delta)),misses=misses)


def verify(case,row,runs,pool):
    i,a,b = case["index"],case["origin"],case["choice"]["id"]
    require((row["index"],row["origin"],row["target"],row["radius"])==(i,a,b,case["radius"]),
            "Saved pair or search changed")
    pair = pool[a],pool[b]
    first = datetime.strptime(case["dates"][0],"%b %d, %Y")
    now = first+offset(pair[0])+8*HOUR
    require(now==EPOCH+timedelta(milliseconds=row["now"]) and
            all(first+offset(s)<=now<=first+offset(s)+9*HOUR for s in pair), "Wrong local opening")
    if now>=stamp(runs[-1]["init"])+18*HOUR:
        require(row["status"]=="outside", "Beyond the forecast archive")
        return
    j = max(n for n,r in enumerate(runs) if r and stamp(r["fetched"])<=now)
    require(row["update"]==j and j>=i, "Wrong available run")
    saved,latest = runs[i],runs[j]
    if now>=stamp(latest["init"])+24*HOUR or j==i:
        require(row["status"]==("expired" if now>=stamp(latest["init"])+24*HOUR else "same"),
                "Stale or repeated forecast counted")
        return
    require(all(stay.point(saved,k)==stay.point(latest,k) for k in (a,b))
            and stay.point(saved,a)!=stay.point(saved,b), "Changed or shared forecast cell")
    prior = hours(saved,pair[1],first)
    home,away = (hours(latest,s,first) for s in pair)
    if warning(prior,away,(now-first-offset(pair[1]))//HOUR):
        require(row["status"]=="warning", "Warning missed")
        return
    km = distance(*[(s["lat"],s["lon"]) for s in pair])
    net,expected = calculate(home,away,km)
    expected["worstDate"] = case["dates"][expected.pop("index")]
    require(row["status"]=="eligible" and row["original"]==case["choice"]["noon"] and row["net"]==net,
            "Hours changed")
    require(row["dayOf"]==any(stamp(latest["fetched"])>=first+offset(s) for s in pair),
            "Receipt assigned to the wrong date")
    m = row["morning"]
    require(set(m)==set(expected) and all(isclose(m[k],v,abs_tol=1e-9) if isinstance(v,float)
            else m[k]==v for k,v in expected.items()), "Daytime comparison changed")


def counts(rows):
    c = Counter()
    routes,updates,dates,windows,conflicts = set(),set(),set(),set(),set()
    for r in rows:
        c[r["status"]] += 1
        if r["status"]!="eligible":
            continue
        routes.add((r["origin"],r["target"]))
        updates.add(r["update"])
        dates.add(r["date"])
        window = r["update"],r["date"],r["points"]
        windows.add(window)
        missed = r["morning"]["misses"]
        enough = r["net"]>=5
        c["hours"] += enough
        c["daytime_pass"] += not missed
        c["both"] += enough and not missed
        c["conflict"] += enough and bool(missed)
        if enough and missed:
            conflicts.add(window)
        c["distance_only"] += missed==["daytime"]
        c["late_next"] += r["previous"]=="late"
        c["same_late_issue"] += r["previous"]=="late" and r["update"]==r["index"]+1
        for k in missed:
            c[k] += 1
    fields = "outside expired same warning eligible hours daytime_pass both conflict late_next same_late_issue distance_only"
    require(sum(c[k] for k in fields.split()[:5])==len(rows) and c["hours"]==c["both"]+c["conflict"],
            "Unbalanced results")
    return dict(moves=len(rows),routes=len(routes),updates=len(updates),dates=len(dates),
                windows=len(windows),conflict_windows=len(conflicts),
                **{k.replace("-","_"):c[k] for k in (*fields.split(),*REASONS)})


def run():
    require(digest((HERE/"daybreak_design.md").read_text(encoding="utf8").encode())==PLAN, "Changed design")
    source,manifest = stay.inputs()
    runs = source["runs"]
    cases,pool = stay.prepare(source)
    require(stay.binding(cases)==stay.FROZEN, "Original choices changed")
    choices = [c for c in cases if c["group"]=="original"]
    trips = [dict(index=c["index"],origin=c["origin"],target=c["choice"]["id"],dates=c["dates"],
                  radius=c["radius"]) for c in choices]
    p = subprocess.run(["node","check_daybreak.js","--replay"],cwd=HERE,check=True,timeout=90,
                       input=json.dumps(dict(**source,trips=trips)).encode(),stdout=subprocess.PIPE)
    rows = json.loads(p.stdout)
    for case,row in zip(choices,rows,strict=True):
        verify(case,row,runs,pool)
        row.update(date=case["dates"][0],previous=stay.follow(case,runs,pool)["status"])
        if row["status"]=="eligible":
            row["points"] = tuple((pool[k]["state"],stay.point(runs[row["update"]],k))
                                  for k in (row["origin"],row["target"]))
    summary = []
    for radius in stay.RADII:
        group = [r for r in rows if r["radius"]==radius]
        for receipt,subset in (("all",group),("travel_date",[r for r in group if r.get("dayOf") is True]),
                              ("earlier",[r for r in group if r.get("dayOf") is False])):
            summary.append(dict(radius=radius,receipt=receipt,**counts(subset)))
    files = ("daybreak.py","stay.py","check_stay.js","check_daybreak.js","planner.js","wind.js",
             "repeat_study.py","offer_study.py","checkins.py","outlook.py","evaluate.py")
    return dict(plan=PLAN,choices=stay.FROZEN,forecast=stay.MANIFEST,files=manifest,cases=rows,summary=summary,
                sources={k:digest((HERE/k).read_bytes()) for k in files})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    result = table(report["summary"])
    path = HERE/"summary/daybreak.csv"
    if args.verify or (args.save and path.exists()):
        require(path.read_text(encoding="utf8")==result,"Morning counts changed")
    elif args.save:
        with path.open("x",encoding="utf8",newline="") as stream:
            stream.write(result)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        print("Local record",save(ROOT,report).name)
    print(result,end="")
