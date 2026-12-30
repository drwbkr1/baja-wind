"""Map distance, search radius and the relocation cutoff are different questions."""
import argparse
from datetime import datetime
import json
from math import ceil, floor
import subprocess

from collect import require
import crossing_layer as layer
import crossing_study as crossing
from evaluate import distance
from offer_study import compare
from outlook import digest
from paired_errors import table
import parking_study as parking
import repeat_study as repeat
import sites
from stability import save

HERE = repeat.HERE
PLAN = "4a9c284c260d8747d6b2fd56324a3d5fb8860af3ab1c4a33d3d9502b2acae66d"
MAP = "eb177ecfd6743226eb48bf7a93d938c67ff8de9369d63c5fd268c60743c5770e"
ARCHIVE = sites.DATA/"experiments"/"reach-v1"/"replay-738fae9e9273abc8ac17.json"


def coverage(pool, opposite, other):
    keys = {a+"|"+b for a,s in pool.items() for b,t in pool.items()
            if a!=b and distance(layer.point(s),layer.point(t))<=300}
    require(set(opposite).isdisjoint(other) and set(opposite)|set(other)==keys,
            "Overlapping or incomplete road coverage")


def maps(roster):
    results = {}
    for other,archive,filename,checksum,key in (
            (False,crossing.ARCHIVE,layer.FILE,crossing.MAP,"crossings"),
            (True,ARCHIVE,layer.OTHER_FILE,MAP,"otherRoads")):
        path = archive if archive.exists() else sites.ROOT/filename
        require(digest(layer.encode(json.loads(path.read_bytes())))==checksum, "Changed map measurements")
        results[key] = layer.read(path,roster,other=other)
    return results


def selections(record):
    for r in record["rows"]:
        if r["screen"]!="area" or r["scope"]=="free" or r["kind"]!="move":
            continue
        case = dict(index=r["index"], origin=r["origin"], scope=r["scope"], dates=r["dates"], target=r["first"])
        yield case
        if r["scope"]=="beach_all" and r["first"] in record["screens"]["area"]:
            yield dict(case,scope="backup",target=r["target"])


def category(km,limit):
    if isinstance(km,str):
        return km
    if km>100:
        return "over_both" if km>limit else "over_radius"
    return "over_cutoff" if km>limit else "within"


def verify_trials(rows,cases,source,pool,raw):
    require(len(rows)==len(cases) and sum(c["scope"]=="backup" for c in cases)==1, "Missing trials")
    for r,c in zip(rows,cases,strict=True):
        require(all(r[k]==c[k] for k in ("index","origin","target","scope")), "Changed drive")
        a,b = pool[r["origin"]],pool[r["target"]]
        key = a["id"]+"|"+b["id"]
        r["group"] = "opposite" if {a["coast"],b["coast"]}=={"Gulf","Pacific"} else "other"
        run = source["runs"][r["index"]]
        first = datetime.strptime(c["dates"][0],"%b %d, %Y").date()
        home,away = (repeat.days(run,s,first) for s in (a,b))
        direct = distance(layer.point(a),layer.point(b))
        base = compare(home,away,direct)
        require(base["wind"] and direct<=100,"Original wind choice")
        limit = next(n for n in range(2001) if base["gain"]<15+n*.05)-1
        down,up = (crossing.measure(raw[key],limit,fn)["values"] for fn in (floor,ceil))
        require((r["values"],r["limit"])==(down,limit),"Map values or cutoff")
        r["ceiling"] = up
        for value,trial in zip(down,r["trials"],strict=True):
            if isinstance(value,str):
                require(trial==value,"Missing distance treated as a trip")
                continue
            km = max(value,1,floor(direct+.5))
            result = compare(home,away,max(km,direct))
            require(trial==dict(km=km,move=result["wind"],noon=result["noon"]),"Different road trial")
    backup, = [r for r in rows if r["scope"]=="backup"]
    free, = [r for r in rows if r["scope"]=="beach" and
             (r["index"],r["origin"])==(backup["index"],backup["origin"])]
    changes = [b-a if type(a)==type(b)==int else 0 for a,b in zip(free["values"],backup["values"])]
    flip = None
    if changes[0]*changes[1]<0 and changes[0]*changes[2]>0 and changes[1]*changes[3]>0:
        flip = "shorter" if changes[1]<0 else "longer"
    require(backup["reversal"]==flip,"Problem comparing the two drives")


def counts(rows,i):
    def pairs(selected):
        return len({(r["origin"],r["target"]) for r in selected})
    def group(r,field="values"):
        return category(r[field][i],r["limit"])
    results = {k:sum(group(r)==k for r in rows)
               for k in ("within","over_radius","over_cutoff","over_both","endpoint","disconnected")}
    require(sum(results.values())==len(rows),"Outcome totals")
    outside = [r for r in rows if group(r) in ("over_radius","over_both")]
    trips = [r["trials"][i] for r in rows if isinstance(r["trials"][i],dict)]
    return dict(moves=len(rows),drives=pairs(rows),issues=len({r["index"] for r in rows}),
                **results,beyond=len(outside),beyond_drives=pairs(outside),
                road_pass=sum(t["move"] for t in trips),noon_pass=sum(t["noon"] for t in trips),
                rounding_changes=sum(group(r)!=group(r,"ceiling") for r in rows))


def summarize(rows):
    for scope in ("beach","beach_all"):
        for group in ("opposite","other"):
            selected = [r for r in rows if r["scope"]==scope and r["group"]==group]
            for i,(radius,mode) in enumerate(layer.SCENARIOS):
                yield dict(scope=scope,group=group,endpoint_km=radius,mode=mode,**counts(selected,i))


def run(surfaces=None):
    require(digest((HERE/"reach_design.md").read_text(encoding="utf8").encode())==PLAN,"Changed study plan")
    source,manifest = parking.inputs()
    baseline,record = parking.run(verify=True)
    require(baseline==(HERE/"summary/parking.csv").read_text(encoding="utf8"),"Changed parking replay")
    pool = {s["id"]:s for s in source["sites"] if layer.eligible(s)}
    data = maps(source["sites"])
    opposite,other = (data[k]["links"] for k in ("crossings","otherRoads"))
    coverage(pool,opposite,other)
    cases = list(selections(record))
    inputs = dict(sites=source["sites"],runs=source["runs"],cases=cases,
                  layers={k:layer.display_links(v) for k,v in data.items()})
    if surfaces is not None:
        inputs["layers"]["surfaces"] = surfaces
    output = subprocess.run(["node","reach_study.js"],cwd=HERE,input=json.dumps(inputs).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=120)
    rows = json.loads(output.stdout)
    verify_trials(rows,cases,source,pool,opposite|other)
    return table(list(summarize(rows))),dict(plan=PLAN,parking=parking.PLAN,manifest=manifest,roster=record["roster"],
                    maps=[crossing.MAP,MAP],credit=layer.source.CREDIT,rows=rows)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text,record = run()
    if args.verify:
        require(text==(HERE/"summary/reach.csv").read_text(encoding="utf8"),"Changed results")
    if args.save:
        folder = sites.DATA/"experiments"/"reach-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private evidence",save(folder,record).name)
    print(text,end="")
