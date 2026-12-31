"""Compare shoreline samples at camps sharing a forecast. Offline, one fixed issue."""
import argparse
from datetime import datetime
from hashlib import sha256
from itertools import combinations
import json
from math import floor
from pathlib import Path
import subprocess

from atlas_map import encode
from collect import require
from outlook import cached_issue
from paired_errors import table
import shore_pair
import sites
from stability import save
import upwind_layer

HERE = Path(__file__).resolve().parent
ROOT = sites.ROOT.parent/"experiments"/"peer-v1"
PLAN = "13df5c3b9aca0abd957bb44beae2e94d3295799ed907ca779f73ea49373618c6"
INPUTS = "e3d886962f689edf6f78eb4c3aa64b65c392778d3b4cf26f7b957606e5f1b9a7"
ISSUE = datetime(2026,12,31)


def contrast(a,b,n):
    """Use integer counts at the inclusive three-quarter and one-quarter limits."""
    require(all(type(x) is int and 0<=x<=n for x in (a,b)), "Invalid water counts")
    return 1 if 4*a>=3*n and 4*b<=n else -1 if 4*b>=3*n and 4*a<=n else 0


def sector_row(rays,counts,direction):
    i = floor(direction/22.5+0.5)%16
    def sample(steps):
        return contrast(*(sum(map(int,r[i][:steps])) for r in rays),3*steps)
    global_side = sample(40)
    local_side = contrast(*(c[i] for c in counts),120)
    return dict(sector=i,first=sample(4),five=sample(20),global_side=global_side,local_side=local_side,
                both=global_side if global_side==local_side else 0,split=global_side!=local_side)


def interpolated(lead):
    return lead>90 and lead%(3 if lead<=144 else 6)!=0


def summary(group,cases):
    rows = [r for seq in cases for r in seq if r.get("sector") is not None]
    def present(key):
        return sum(bool(r[key]) for r in rows)
    def sides(seq):
        return {r["both"] for r in seq if r.get("both")}
    return dict(group=group,pairs=len(cases),total=sum(map(len,cases)),used=len(rows),
                first=present("first"),five=present("five"),ten=present("global_side"),
                osm=present("local_side"),both=present("both"),disagree=present("split"),
                neither=len(rows)-present("both")-present("split"),
                first_and_both=sum(bool(r["first"] and r["both"]) for r in rows),
                pairs_both=sum(bool(sides(seq)) for seq in cases),
                reversed_pairs=sum(len(sides(seq))>1 for seq in cases))


def evaluate(a,b,forecast,layers):
    keys = [a["id"],b["id"]]
    x,y = [forecast["data"][k] for k in keys]
    # Fixed first five winter dates, local midnight through the end of Jan 5.
    def start(s):
        return 24+{"BC":8,"BCS":7}[s["state"]]
    begin = start(a)
    same = begin==start(b) and all(x[field][begin:begin+120]==y[field][begin:begin+120]
                                   for field in ("speed","gust","direction"))
    result = dict(keys=keys,exact=same,area=sum(s["precision"]=="area" for s in (a,b)))
    if not same:
        return result
    sides = [layers["upwind"][k]["pin"] for k in keys]
    other = [layers["upwindPair"][k] for k in keys]
    rays = [s["rays"] for s in sides]
    counts = [s["pinCounts"] for s in other]
    sectors = [sector_row(rays,counts,i*22.5) for i in range(16)]
    hours = []
    for d in range(5):
        for h in range(9,17):
            lead = begin+24*d+h
            speed,angle = x["speed"][lead],x["direction"][lead]
            row = dict(lead=lead,between=interpolated(lead))
            if speed and speed>0 and angle is not None and 0<=angle<=360:
                row.update(sector_row(rays,counts,angle))
            hours.append(row)
    result.update(land=all(s["land"] for s in sides) and all(s["localLand"] for s in other),
                  hours=hours,sectors=sectors)
    return result


def verify_app(roster,forecast,layers,pairs,eligible):
    payload = dict(roster=roster,forecast=forecast,layers=layers)
    app = json.loads(subprocess.check_output(["node",str(HERE/"check_peers.js"),"--compare"],input=encode(payload)))
    require([s["id"] for s in app]==[s["id"] for s in eligible],"Eligible roster changed")
    for s in app:
        linked = {}
        for pair in pairs:
            if not pair["exact"] or s["id"] not in pair["keys"]:
                continue
            r = summary("pair",[pair["hours"]])
            peer, = set(pair["keys"])-{s["id"]}
            between = sum(h["between"] for h in pair["hours"] if "sector" in h)
            linked[peer] = (dict(total=r["total"],used=r["used"],first=r["first"],both=r["both"],
                                 disagree=r["disagree"],between=between) if pair["land"] and r["used"] else None)
        require(linked=={e["id"]:e["water"] for e in s["peers"]},"Atlas peer results differ")
    return app


def run():
    require(sha256((HERE/"peer_design.md").read_text(encoding="utf8").encode()).hexdigest()==PLAN,
            "Changed analysis plan")
    roster = sites.read_sites(sites.ROOT/"campsites.csv")
    forecast = cached_issue(sites.ROOT,roster,ISSUE)
    require(forecast and forecast["hours"]==216 and not forecast["failed"],"Missing full December 31 issue")
    layers = {}
    upwind_layer.attach(layers,sites.ROOT,roster,forecast)
    shore_pair.attach(layers,sites.ROOT,roster)
    profiles,local = layers.get("upwind",{}),layers.get("upwindPair",{})
    keys = {s["id"] for s in roster}
    require(keys==set(profiles)==set(local)==set(forecast["data"]),"Missing or mismatched profiles")
    require(sha256(encode([forecast,roster,profiles,local])).hexdigest()==INPUTS,"Changed study inputs")
    eligible = [s for s in roster if s["kind"] in ("campground","dispersed") and s["review"]=="check_local"]
    def cell(s):
        point = forecast["data"][s["id"]]
        return point["lat"],point["lon"]
    pairs = [evaluate(a,b,forecast,layers) for a,b in combinations(eligible,2) if cell(a)==cell(b)]
    app = verify_app(roster,forecast,layers,pairs,eligible)
    exact = [p for p in pairs if p["exact"]]
    hours = [p["hours"] for p in exact]
    views = [summary("daytime",hours)]
    for mode,flag in [("model_step",False),("between",True)]:
        views.append(summary(mode,[[h for h in seq if h["between"]==flag] for seq in hours]))
    views.append(summary("sectors",[p["sectors"] for p in exact]))
    n = len(eligible)
    coverage = dict(camps=n,points=len(set(map(cell,eligible))),possible=n*(n-1)//2,
                    shared=len(pairs),identical=len(exact),land_pairs=sum(p["land"] for p in exact),
                    area_pairs=sum(p["area"]>0 for p in exact),area_endpoints=sum(p["area"] for p in exact),
                    skipped_origins=sum(bool(s["skipped"]) for s in app),
                    watches=sum(s["kind"]=="watch" for s in app),
                    watch_with_peer=sum(s["kind"]=="watch" and bool(s["skipped"]) for s in app))
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in
             ["peer.py","check_peers.js","planner.js","wind.js","shore_pair.py","upwind_layer.py"]}
    return dict(plan=PLAN,inputs=INPUTS,files=files,init=forecast["init"],fetched=forecast["fetched"],
                pairs=pairs,app=app,coverage=coverage,views=views)


def artifacts(report):
    return {"peer_water.csv":table(report["views"]),"peer_camps.csv":table([report["coverage"]])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true",help="Preserve a private record")
    parser.add_argument("--verify",action="store_true",help="Compare the two public tables")
    args = parser.parse_args()
    result = run()
    for name,data in artifacts(result).items():
        if args.verify:
            require(data==(HERE/"summary"/name).read_text(encoding="utf8"),"Changed table "+name)
        print(data,end="")
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,result)


if __name__=="__main__":
    main()
