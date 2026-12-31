"""Offline replay of first-day setup and one-way road tests for listed camps."""
import argparse
from datetime import timedelta
import json
import subprocess

from atlas_map import encode
from collect import require
import crossing_layer as road
from evaluate import distance
from outlook import digest
from paired_errors import table
from repeat_study import HERE, days, offset, stamp
from stability import save
import stay

DESIGN = "e121a0a4fa78e81b9bde501c5123443bcac1862d8bd52a5d6f35d99edc95af84"
FROZEN = "80fdcdd694e91bc2411bac7d02e89f8bd63a7b2cee7b98932f71955281c3c0b9"
ROOT = stay.sites.DATA/"experiments"/"outing-road-v1"
GROUPS = ("both", "broad_only", "neither", "incomplete")
TIMING = ("none", "gone_noon", "gone_15", "gone_17", "still_17")


def hours(here, there):
    """Brute force every setup, independent of the app's last-slot calculation."""
    require(len(here)==len(there)==5, "Need five dates")
    base = sum(len(d[2]) for d in here)
    net = [sum(hour>=start or i>0 for i,d in enumerate(there) for hour in d[2])-base
           for start in range(9,18)]
    return net,max((h for h,n in enumerate(net,9) if n>0),default=None)


def category(last):
    if last is None:
        return "none"
    require(type(last) is int and 9<=last<=17, "Invalid setup")
    return "gone_noon" if last<12 else "gone_15" if last<15 else "gone_17" if last<17 else "still_17"


def classify(metres):
    require(len(metres)==2, "Expected two surface tests")
    rounded = sum(100000<m<101000 for m in metres if not isinstance(m,str))
    if any(isinstance(m,str) or m<1000 for m in metres):
        return "incomplete",rounded
    broad,limited = (m//1000 for m in metres)
    require(broad<=limited, "Restricting surfaces shortened the test")
    return ("both" if limited<=100 else "broad_only" if broad<=100 else "neither"),rounded


def prepare(source,manifest):
    sites = source["sites"]
    pool = {s["id"]:s for s in sites if road.eligible(s)}
    require(len(pool)==32, "Changed eligibility")
    layers,raw = {},{}
    for other,name,file in [(False,"crossings",road.FILE),(True,"otherRoads",road.OTHER_FILE)]:
        path = stay.sites.ROOT/file
        data = road.read(path,sites,other=other)
        manifest[file] = digest(path.read_bytes())
        layers[name] = road.display_links(data)
        raw.update(data["links"])
    pairs = [(a,b) for a,s in pool.items() for b,t in pool.items() if a!=b and
             distance(road.point(s),road.point(t))<=100]
    rows = []
    for i,run in enumerate(source["runs"]):
        if not run:
            continue
        dates = {(stamp(run["fetched"])-offset(s)).date()+timedelta(days=1) for s in pool.values()}
        require(len(dates)==1, "Different first dates")
        first = dates.pop()
        scores = {k:days(run,s,first) for k,s in pool.items()}
        require(all(scores.values()), "Incomplete five-day period")
        for a,b in pairs:
            same = stay.point(run,a)==stay.point(run,b)
            diff,last = (None,None) if same else hours(scores[a],scores[b])
            values = raw[a+"|"+b]
            whole = [v if isinstance(v,str) else int(v/1000) for v in values]
            rows.append(dict(i=i,a=a,b=b,road=whole,diff=diff,last=last,metres=values))
    app = json.loads(subprocess.check_output(["node",str(HERE/"outing_road.js")],
                                             input=encode(dict(source,layers=layers)),timeout=90))
    # Row order can differ. Match the direction and issue before comparing outputs.
    key = lambda r:(r["i"],r["a"],r["b"])
    fields = ("i","a","b","road","diff","last")
    require(sorted(app,key=key)==sorted(({k:r[k] for k in fields} for r in rows),key=key),
            "Atlas differs on pair, road test, gain or last setup")
    return rows


def totals(rows):
    out = []
    used = [r for r in rows if r["diff"] is not None]
    for radius,index in ((1,0),(3,2)):
        choices = [(r,*classify(r["metres"][index:index+2])) for r in used]
        for group in ("all",*GROUPS):
            current = [(r,n) for r,k,n in choices if group=="all" or k==group]
            timing = [category(r["last"]) for r,_ in current]
            expiring = [r for r,_ in current if r["last"] is not None and r["last"]<17]
            out.append(dict(radius=radius,group=group,comparisons=len(current),
                            pairs=len({(r["a"],r["b"]) for r,_ in current}),
                            **{k:timing.count(k) for k in TIMING},
                            expiring_pairs=len({(r["a"],r["b"]) for r in expiring}),
                            expiring_issues=len({r["i"] for r in expiring}),
                            rounded_tests=sum(n for _,n in current)))
    return out


def run():
    require(digest((HERE/"outing_road_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Design changed")
    source,manifest = stay.inputs()
    rows = prepare(source,manifest)
    require(digest(encode(rows))==FROZEN, "Changed road or setup comparisons")
    runs = source["runs"]
    overview = dict(scheduled=len(runs),missing=runs.count(None),ordered=len(rows),
                    shared=sum(r["diff"] is None for r in rows),incomplete_dates=0)
    files = {p:digest((HERE/p).read_bytes()) for p in
             ("outing_road.py","outing_road.js","stay.py","repeat_study.py","crossing_layer.py","wind.js","planner.js")}
    return dict(design=DESIGN,files=files,manifest=manifest,rows=rows,totals=totals(rows),
                receipts=[r and (r["init"],r["fetched"]) for r in runs],overview=overview)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify",action="store_true")
    p.add_argument("--save",action="store_true",help="Write an immutable private replay")
    args = p.parse_args()
    record = run()
    print(record["overview"])
    data = table(record["totals"])
    if args.verify:
        require((HERE/"summary"/"outing_road.csv").read_text(encoding="utf8")==data,"Changed counts")
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,record)
    print(data,end="")
