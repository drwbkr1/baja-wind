"""Arrival and total gains for the original leading destination. Local forecast replay."""
import argparse
import csv
from datetime import timedelta
import json
import subprocess

import stay_time as prior
from stay_time import HERE, LENGTHS, SUMMARY, archive, cards, digest, require, table

DESIGN = "91d40f3b151aec06c8250ff0f66d7d84558bd5d719528764f9eaee3d76b7956e"
OUTPUT = SUMMARY/"travel_day.csv"
HOURS = range(9,18)


def trial(home,away,hour):
    require(len(home)==len(away) and len(home) in LENGTHS and hour in HOURS,"Invalid setup")
    # From each evening, find the last date that still ties or trails staying.
    changes = []
    for i,(a,b) in enumerate(zip(home,away,strict=True)):
        changes.append(sum(i>0 or h>=hour for h in b[2])-len(a[2]))
    running = [sum(changes[:i]) for i in range(1,len(changes)+1)]
    last = max((i for i,v in enumerate(running,1) if v<=0),default=0)
    return [changes[0],running[-1],0 if last==len(running) else last+1]


def summarize(rows):
    out = []
    for days in LENGTHS:
        for first in (0,1):
            group = [r for r in rows if r["days"]==days and (not first or r["first"])]
            require(len(group)==(384 if first else 640),"Incomplete searches")
            for kind in ("stay","move"):
                selected = [r for r in group if r["kind"]==kind]
                for i,hour in enumerate(HOURS):
                    vals = [r["trials"][i] for r in selected]
                    ahead = [z for z in vals if z[1]>0]
                    loss = [r for r in selected if r["trials"][i][0]<0<r["trials"][i][1]]
                    enough = [z for z in vals if z[1]>=days]
                    leaders = [r["trials"][i][2] for r in loss]
                    require(all(2<=d<=days for d in leaders),"Bad lead date")
                    out.append(dict(days=days,first=first,kind=kind,setup=hour,comparisons=len(vals),
                                    positive=len(ahead),behind=len(loss),tied=sum(v[0]==0 for v in ahead),
                                    enough=len(enough),behind_enough=sum(v[0]<0 for v in enough),
                                    lead_day_two=leaders.count(2),lead_last=leaders.count(days),
                                    dates=len({r["start"] for r in loss}),
                                    routes=len({(r["origin"],r["target"]) for r in loss}),
                                    cells=len({r["cells"] for r in loss})))
    return out


def run():
    require(digest((HERE/"travel_day_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed design")
    earlier = prior.prepare()
    prior.original(earlier)
    source,_ = archive.inputs()
    output = subprocess.check_output(["node","check_travel_day.js","--replay"],cwd=HERE,
                                     input=json.dumps(source).encode(),timeout=150)
    actual = json.loads(output)
    plans = {(r["index"],r["origin"],r["days"]):r for r in actual}
    require(len(plans)==len(actual)==len(earlier)==3840,"Repeated or missing trials")
    sites = {s["id"]:s for s in source["sites"]}
    scores = {}
    rows = []
    for r in earlier:
        i,origin,n = r["index"],r["origin"],r["days"]
        p = plans.pop((i,origin,n))
        dates = [r["start"]+timedelta(days=j) for j in range(n)]
        labels = [f"{cards.MONTH[d.month-1]} {d.day}, {d.year}" for d in dates]
        require(p["kind"]==r["kind"] and labels==p["dates"],"Forecast or decision changed")
        if r["kind"]=="watch":
            require(p["target"] is None and "trials" not in p,"Unexpected destination")
            rows.append(dict(**p,start=r["start"],first=r["first"]))
            continue
        lead = r["ranked"][0]
        require(p["target"]==lead["target"],"Different destination")
        def period(k):
            if (i,k) not in scores:
                run = source["runs"][i]
                start = (archive.stamp(run["fetched"])-archive.offset(sites[k])).date()+timedelta(days=1)
                require(start==dates[0],"Different clock")
                scores[i,k] = cards.scores(run,sites[k],[start+timedelta(days=d) for d in range(7)])
            return scores[i,k][:n]
        a,b = period(origin),period(lead["target"])
        trials = [trial(a,b,h) for h in HOURS]
        require(trials==p["trials"] and [t[1] for t in trials]==lead["gains"],"Hours or lead changed")
        rows.append(dict(**p,start=r["start"],first=r["first"],cells=lead["cells"]))
    require(not plans,"Unmatched search")
    results = summarize(rows)
    with (SUMMARY/"stay_time.csv").open(encoding="utf8",newline="") as f:
        for old in csv.DictReader(f):
            for kind in ("move","stay"):
                x, = [r for r in results if r["kind"]==kind and
                      all(r[k]==int(old[k]) for k in ("days","first","setup"))]
                require(x["comparisons"]==int(old[kind]),"Earlier counts changed")
                if kind=="stay":
                    require(all(x[k]==int(old[k]) for k in ("positive","enough")),"Earlier hours changed")
    return results


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    results = run()
    if args.verify or args.save and OUTPUT.exists():
        require(OUTPUT.read_text(encoding="utf8")==table(results),"Travel day changed")
    elif args.save:
        with OUTPUT.open("x",encoding="utf8",newline="") as f:
            f.write(table(results))
    print(table([r for r in results if r["days"]==5 and r["setup"] in (9,12,15,17)]),end="")
