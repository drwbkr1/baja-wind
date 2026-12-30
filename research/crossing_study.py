"""Do cross-peninsula wind picks survive a change in road assumptions? Offline only."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from functools import lru_cache
import json
from math import ceil, floor
import subprocess

from beach_change import eligible
from collect import require
import crossing_layer as layer
from evaluate import distance
from offer_study import compare
from outlook import digest
from paired_errors import table
import repeat_study as replay
from road_margin import osm_links
import sites
from stability import save

PLAN = "54147bbcc9aadd84dda622e89040b2a0bea79f0af53c214008d839c023bb56ad"
MAP = "749ff2836f01664312cfa25fe42291f3cbe457c74f967edb01eb54a49cd43764"
ARCHIVE = sites.DATA/"experiments"/"crossing-v1"/"replay-588101941e4f4778a159.json"
RADII = (100,200,300)
HERE = replay.HERE


def classify(motor,limited,limit):
    if isinstance(motor,str):
        return "missing"
    if motor>limit:
        return "over"
    if isinstance(limited,str):
        return "partial"
    return "surface" if limited>limit else "within"


def measure(values,limit,rounding=floor):
    km = [x if isinstance(x,str) else rounding(x/1000) for x in values]
    return dict(limit=limit,values=km,primary=classify(*km[:2],limit),wider=classify(*km[2:],limit))


def check(rows,inputs,links,detours):
    """Recompute candidate eligibility, local dates, ranking and distance boundary in Python."""
    pool = {s["id"]:s for s in inputs["sites"] if eligible(s)}
    free = {k for k,s in pool.items() if s["fee_status"] in {"free_verified","free_reported"}}
    runs = inputs["runs"]
    expected = {(i,a,r) for i,f in enumerate(runs) if f for a in pool for r in RADII}
    require(len(pool)==32 and len(expected)==1536,"Different search roster or issues")
    def point(i,k):
        g = runs[i]["data"][k]
        return g["lat"],g["lon"]

    @lru_cache(maxsize=None)
    def daily(i,k,date):
        return replay.days(runs[i],pool[k],date)

    for row in rows:
        i,a,radius = row["index"],row["origin"],row["radius"]
        require((i,a,radius) in expected,"Unexpected search")
        expected.remove((i,a,radius))
        first = (replay.stamp(runs[i]["fetched"])-replay.offset(pool[a])).date()+timedelta(days=1)
        require([datetime.strptime(x,"%b %d, %Y").date() for x in row["dates"]]==
                [first+timedelta(days=j) for j in range(5)],
                "Unexpected travel dates")
        choices = {}
        for b in free:
            km = distance(layer.point(pool[a]),layer.point(pool[b]))
            if km<=radius and point(i,a)!=point(i,b) and daily(i,b,first):
                choices[b] = compare(daily(i,a,first),daily(i,b,first),km)
        require(row["choices"]==len(choices),"Unexpected candidates")
        best = min(choices,key=lambda k:(not choices[k]["wind"],-choices[k]["rank"],choices[k]["km"],k),
                   default=None)
        move = best and choices[best]["wind"]
        kind = "move" if move else "stay" if best else "watch"
        require((row["kind"],row["target"])==(kind,best if move else a),"Different wind pick")
        across = move and {pool[a]["coast"],pool[best]["coast"]}=={"Pacific","Gulf"}
        require(("test" in row)==bool(across),"Missing or extra map check")
        if not across:
            continue
        key = a+"|"+best
        gain = choices[best]["gain"]
        limit = next(n for n in range(2001) if gain<15+n*.05)-1
        require(row["test"]==measure(links[key],limit),"Different cutoff or surface test")
        row["up"] = measure(links[key],limit,ceil)
        generous,strict = detours.get(key,(None,None))
        caution = (None if generous is None else "over" if generous>limit else
                   "crossing" if strict is None else "split" if strict>limit else None)
        require(row["osm"]==caution,"Unexpected shortcut caution")
    require(not expected,"Missing search")


def summary(rows):
    for radius in RADII:
        searches = [r for r in rows if r["radius"]==radius]
        moves = [r for r in searches if r["kind"]=="move"]
        cases = [r for r in moves if "test" in r]
        def pairs(subset):
            return len({(r["origin"],r["target"]) for r in subset})
        for i,field in enumerate(("primary","wider")):
            counts = Counter(r["test"][field] for r in cases)
            adverse = [r for r in cases if r["test"][field] in ("surface","over")]
            yield dict(radius_km=radius,endpoint_km=(1,3)[i],starts=len(searches),moves=len(moves),
                       crossings=len(cases),drives=pairs(cases),issues=len({r["index"] for r in cases}),
                       within=counts["within"],surface=counts["surface"],over=counts["over"],
                       partial=counts["partial"],missing=counts["missing"],
                       endpoint=sum(r["test"]["values"][2*i]=="endpoint" for r in cases),
                       disconnected=sum(r["test"]["values"][2*i]=="disconnected" for r in cases),
                       limited_endpoint=sum(r["test"]["values"][2*i+1]=="endpoint" for r in cases),
                       limited_disconnected=sum(r["test"]["values"][2*i+1]=="disconnected" for r in cases),
                       surface_drives=pairs(r for r in cases if r["test"][field]=="surface"),
                       over_drives=pairs(r for r in cases if r["test"][field]=="over"),
                       osm_caution=sum(bool(r["osm"]) for r in cases),
                       adverse_without_osm_caution=sum(not r["osm"] for r in adverse),
                       radius_changes=sum(r["test"]["primary"]!=r["test"]["wider"] for r in cases),
                       ceiling_changes=sum(r["test"][field]!=r["up"][field] for r in cases))


def run(verify_roads=False):
    require(digest((HERE/"crossing_design.md").read_text(encoding="utf8").encode())==PLAN,"Changed design")
    source,manifest = replay.inputs()
    path = ARCHIVE if ARCHIVE.exists() else sites.ROOT/layer.FILE
    require(digest(layer.encode(json.loads(path.read_bytes())))==MAP,"Changed map measurements")
    roster = source["sites"]
    measurements = layer.read(path,roster)
    detours = osm_links(roster)
    if verify_roads:
        layer.verify(roster,measurements)
    inputs = dict(**source,links=layer.display_links(measurements),detours=detours)
    output = subprocess.run(["node","crossing_study.js"],cwd=HERE,check=True,timeout=180,
                            stdout=subprocess.PIPE,input=json.dumps(inputs).encode())
    rows = json.loads(output.stdout)
    check(rows,source,measurements["links"],detours)
    return table(list(summary(rows))),dict(plan=PLAN,original=manifest,map=MAP,credit=measurements["credit"],
                                           rows=rows,trials=sum(r.get("trials",0) for r in rows))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--verify-roads",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    text,record = run(args.verify_roads)
    if args.verify:
        require((HERE/"summary"/"crossing.csv").read_text(encoding="utf8")==text,"Changed counts")
    if args.save:
        folder = sites.DATA/"experiments"/"crossing-v1"
        folder.mkdir(parents=True,exist_ok=True)
        print("Private evidence",save(folder,record).name,record["trials"],"distance trials")
    print(text,end="")
