"""How often does charging for both approaches change the map comparison?"""
import argparse
from collections import Counter,defaultdict
import json
from math import ceil, isfinite
import subprocess

import drive_maps
import road_gaps_layer as layer
from road_gaps_layer import encode, roads
import road_notes
import sites
import wind_distance as wind
from wind_distance import HERE, digest, require, save, table

ROOT = sites.DATA/"experiments"/"road-gaps-v1"
DESIGN = "19fca911c51b045ec13461529448d9b82116d4f69b93a86abc9b807b456ec8ed"
PRIOR = "0d5d379267f2a35fa6e96f14374dbe08fe909cb702191fddb36edf6daf3161a8"
CHECKS = "a28ac9e453fd4b8dee086025d142fe253bf99017d8eba67880e10797d35eb474"
NOTES = "81ebac9a1c39dd897d1c1223423328fca3108ff5ac022ea3e9d8c5752157950a"
TABLES = ("trips","tests")
STATES = ("endpoint","disconnected","unmeasured","over","rounded","gap","within")
EXAMPLES = ("forecast",*wind.SHIFTS)


def state(road,total,cap):
    require(type(cap) is int and 1<=cap<=1700,"Expected a qualifying limit")
    if isinstance(road,str):
        require(road in STATES[:2] and total==road,"Unmatched scenario")
        return road
    require(all(type(v) in (float,int) and isfinite(v) and v>=0 for v in (road,total))
            and total>=road-layer.rn.EPS,"Invalid lengths")
    if road<1000:
        return "unmeasured"
    if road>1000*cap:
        return "rounded" if road<1000*(cap+1) else "over"
    return "gap" if total>1000*cap else "within"


def verdict(states):
    require(len(states)==4 and set(states)<=set(STATES),"Incomplete tests")
    if set(states)&set(STATES[:3]):
        return "missing"
    n = states.count("within")
    return "over" if not n else "within" if n==4 else "mixed"


def changes(states,stage):
    """A larger circle can turn a measured excess into a fit. Exclude absent links."""
    fits = {"within"} if stage=="adjusted" else {"within","gap"}
    return any(states[i] in STATES[3:] and states[i] not in fits and states[i+2] in fits
               for i in (0,1))


def windows(r):
    km = ceil(r["km"])+25
    profiles = r["profiles"]
    keep = wind.classify(profiles["forecast"],km,12)=="pass_road"
    return {k:dict(km=p["cap"],shorter=keep and wind.classify(p,km,12)=="shorter")
            for k,p in profiles.items() if wind.direct(p)=="pass_direct"}


def counts(rows):
    """Cases, directed pairs and initializations for overlapping sets."""
    trips,tests = [],[]
    for group,keys in (("shorter",wind.SHIFTS),("opening",EXAMPLES)):
        for key in keys:
            sample = [r for r in rows if r["example"]==key and (group=="opening" or r["shorter"])]
            def summary(label,subset):
                trips.append(dict(sample=group,example=key,category=label,cases=len(subset),
                                  routes=len({r["pair"] for r in subset}),issues=len({r["index"] for r in subset})))
            summary("all",sample)
            for result in ("over","within","mixed","missing"):
                summary(result,[r for r in sample if r["result"]==result])
            for field in ("area","report"):
                summary(field,[r for r in sample if r[field]])
                summary(field+"_within",[r for r in sample if r[field] and r["result"]=="within"])
            for k in ("gap","rounded"):
                summary(k,[r for r in sample if k in r["states"]])
            for stage in ("roads","adjusted"):
                summary("wider_fit_"+stage,[r for r in sample if changes(r["states"],stage)])
            groups = defaultdict(list)
            for row in sample:
                groups[row["pair"]].append(row)
            for field in ("km","result"):
                summary("varying_"+field,[r for part in groups.values() if len({p[field] for p in part})>1
                                         for r in part])
            for i,(radius,mode) in enumerate(roads.SCENARIOS):
                numbers = Counter(r["states"][i] for r in sample)
                tests.append(dict(sample=group,example=key,radius=radius,mode=mode,cases=len(sample),
                                  **{k:numbers[k] for k in STATES}))
    return trips,tests


def inputs():
    old = wind.sw.original(wind.ROOT,PRIOR)
    current = wind.run()
    for k in ("files","design","moves","checks","direct","detours","archive","prior"):
        require(old[k]==current[k],"Changed original calls or receipts")
    source,files = wind.atlas.inputs()
    require(files==old["files"],"Different weather files")
    roster = source["sites"]
    folder = sites.ROOT
    require(digest((folder/roads.FILE).read_bytes()+(folder/roads.OTHER_FILE).read_bytes())==drive_maps.MAPS,
            "Road files changed")
    data,refs = layer.read(folder,roster)
    checks = wind.sw.original(ROOT.parent/"road-gaps-layer-v1",CHECKS)
    require(checks["data"]==data,"Different pin distances")
    layer.agreement(data["links"],checks["reverse"],refs)
    notes = (folder/road_notes.FILE).read_bytes()
    require(digest(notes)==NOTES,"Road notes changed")
    reports = road_notes.checked(json.loads(notes),roster)
    layers = {}
    roads.attach(layers,folder,roster)
    layer.attach(layers,folder,roster)
    require(len(layers["roadGaps"])==len(refs)==368,"Unexpected coverage")
    return source,old["moves"],layers,reports,refs,data["links"]


def run():
    require(digest((HERE/"road_gaps_design.md").read_text(encoding="utf8").encode())==DESIGN,"Design changed")
    source,moves,layers,reports,refs,links = inputs()
    pool = {s["id"]:s for s in source["sites"]}
    jobs,rows = [],[]
    excluded = Counter()
    for m in moves:
        case = {k:m[k] for k in ("origin","target","scope","wait","dates","index")}
        jobs.append(dict(**case,windows=windows(m)))
        for key,p in m["profiles"].items():
            if wind.direct(p)=="no_entry":
                excluded[key]+=1
    require(not excluded,"Separate any new direct passes without a whole entry before comparing")
    payload = encode(dict(**source,layers=layers,moves=jobs))
    replay = json.loads(subprocess.check_output(["node","road_gaps.js"],cwd=HERE,input=payload,timeout=120))
    for m,output in zip(jobs,replay,strict=True):
        pair = m["origin"]+"|"+m["target"]
        area = any(pool[m[k]]["precision"]=="area" for k in ("origin","target"))
        require(set(output)==set(m["windows"]),"Unexpected trip selection")
        for key,decision in m["windows"].items():
            states = [state(a,b,decision["km"]) for a,b in zip(refs[pair],links[pair],strict=True)]
            result = verdict(states)
            km = [x if isinstance(x,str) else 0 if x<1000 else ceil(y/1000)
                  for x,y in zip(refs[pair],links[pair],strict=True)]
            require(output[key]==dict(states=states,result=result,km=km),"Map display disagrees with raw metres")
            rows.append(dict(example=key,pair=pair,index=m["index"],scope=m["scope"],wait=m["wait"],
                             area=area,report=pair in reports,states=states,result=result,**decision))
    trips,tests = counts(rows)
    focus = [r for r in rows if r["example"]=="split" and r["shorter"]]
    require(len(focus)==9 and len({r["pair"] for r in focus})==4,"Changed primary sample")
    files = ("road_gaps.py","road_gaps.js","road_gaps_layer.py","road_notes.py","rnc_network.py",
             "rnc_verify.py","crossing_layer.py","surface_layer.py","sites.py","planner-ui.js")
    code = {**current_code(),**{k:wind.sw.lh.sha(HERE/k) for k in files}}
    return dict(design=DESIGN,prior=PRIOR,measurements=CHECKS,reports=NOTES,code=code,rows=rows,
                trips=trips,tests=tests,excluded=dict(excluded))


def current_code():
    return {k:wind.sw.lh.sha(HERE/k) for k in ("wind_distance.py","wind_distance.js","planner.js","wind.js")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("road_gaps_"+k+".csv"):table(report[k]) for k in TABLES}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
    for k in TABLES:
        print(table([r for r in report[k] if (r["sample"],r["example"]) in
                     (("shorter","split"),("opening","forecast"))]),end="")


if __name__=="__main__":
    main()
