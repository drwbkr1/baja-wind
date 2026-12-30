"""How much additional driving would erase a beach wind pick? Offline private replay."""
import argparse
from collections import Counter
import json
from math import ceil, floor, isfinite
import subprocess

import atlas_map
from collect import require
import detour_layer
from evaluate import distance
import gulf_study as gulf
from offer_study import compare, scores
from outlook import digest
from paired_errors import table
import rnc_network as rn
import rnc_source as source
import rnc_study
import road_study
from stability import save

HERE = gulf.HERE
DESIGN = "88adf5dddf165dafb2b021d37b727816f6381d93edc36c055aed70565eba74dc"
DETOURS = "5a4e756c66a71102a1d5eef5e3ae013e4e63f5daeba2b5ab26274d62c997f857"
EXTRA = (0,5,10,25)


def osm_links(roster):
    def read(name,expected):
        raw = (gulf.REVIEW/"sites"/("atlas-"+name+".json")).read_bytes()
        record = json.loads(raw)
        require(digest(raw)==expected and digest(atlas_map.encode(record["data"]))==record["sha256"],
                "Changed road screen")
        return record["data"]
    return detour_layer.validate(read("detours",DETOURS),road_study.panel(roster),
                                 atlas_map.checked(read("roads",rnc_study.ROADS),"roads"))


def sample():
    require(digest((HERE/"road_margin_design.md").read_text(encoding="utf8").encode())==DESIGN,"Design changed")
    data = gulf.inputs()
    counts,rows = gulf.replay(data)
    require(counts==(HERE/"summary"/"gulf.csv").read_text(encoding="utf8"),"Different beach replay")
    roster = data["after"]["sites"]
    links = osm_links(roster)
    starts = {s["id"] for s in data["before"]["sites"] if gulf.gulf(s) and gulf.beach.eligible(s)}
    pins = {s["id"]:(s["lat"],s["lon"]) for s in roster if gulf.gulf(s) and gulf.beach.eligible(s)}
    daily = {s["id"]:scores(s,data["after"]["run"]) for s in roster if s["id"] in pins}
    cases = []
    for r in rows:
        a = r["origin"]
        if a not in starts or r["expanded"]["kind"]!="move":
            continue
        b = r["expanded"]["target"]
        km = distance(pins[a],pins[b])
        start,end,direction = r["start"],r["end"],r["direction"]
        shift = pins[b][0]-pins[a][0]
        back = direction=="north" and shift<-.1 or direction=="south" and shift>.1
        result = compare(daily[a][start-1:end],daily[b][start-1:end],km,backtrack=back)
        minimum = max(1,floor(km+.5))
        # Find the boundary by scanning whole kilometres, independently of the planner formula.
        limit = next(k for k in range(minimum,2001) if result["gain"]<15+.05*k+5*back)-1
        require(result["wind"] and limit>=minimum,"Unexpected drive")
        cases.append(dict(origin=a,destination=b,start=start,end=end,direction=direction,
                          added=r["corrected"]["kind"]=="stay",limit=limit,minimum=minimum,
                          osm=links[a+"|"+b][1],noon=result["noon"],afternoon=result["afternoon"]))
    pairs = {(c["origin"],c["destination"]) for c in cases}
    require(len(starts)==4 and len(pairs)==6 and Counter(c["direction"] for c in cases)==
            {"either":21,"north":17,"south":20},"Changed trip set")
    return cases,pairs,pins,data["after"]


def lengths(case,records):
    """A missing road result stays missing. Retain its reason in the grouped counts."""
    minimum = case["minimum"]
    yield ("direct","","entry"),minimum
    yield ("osm","","floor"),"missing" if case["osm"] is None else max(minimum,case["osm"])
    for mode in rn.MODES:
        for radius in rn.RADII:
            r = records[case["origin"],case["destination"],radius,mode]
            state,m = r["state"],r["metres"]
            if state=="found":
                require(type(m) in (float,int) and isfinite(m) and m>=0,"Invalid length")
            else:
                require(state in ("endpoint","disconnected") and m is None,"Invalid gap")
            for name,rounding in (("ceil",ceil),("floor",floor)):
                value = state if m is None else max(minimum,rounding(m/1000))
                yield (mode,radius,name),value


def count(rows):
    pairs = {(c["origin"],c["destination"]) for c,x in rows}
    gaps = Counter(x for c,x in rows if isinstance(x,str))
    finite = [(c,c["limit"]-x) for c,x in rows if type(x) is int]
    require(set(gaps)<={"endpoint","disconnected","missing"} and
            len(finite)+sum(gaps.values())==len(rows),"Unclassified result")
    out = dict(calls=len(rows),drives=len(pairs),endpoint=gaps["endpoint"],
               disconnected=gaps["disconnected"],missing=gaps["missing"],
               over=sum(m<0 for c,m in finite),at_limit=sum(m==0 for c,m in finite))
    for km in EXTRA:
        ok = [(c,m) for c,m in finite if m>=km]
        out["within_"+str(km)] = len(ok)
        for key in ("noon","afternoon"):
            out[key+"_"+str(km)] = sum(c[key] for c,m in ok)
        if km:
            # A drive may pass for another set of dates. Count it once if any window flips.
            out["lost_drives_"+str(km)] = len({(c["origin"],c["destination"])
                                               for c,m in finite if 0<=m<km})
    return out


def summarize(cases,records):
    index = {(r["start"],r["end"],r["radius"],r["mode"]):r for r in records}
    require(len(index)==len(records),"Duplicate road scenario")
    groups = {}
    for c in cases:
        c["lengths"] = []
        for spec,km in lengths(c,index):
            groups.setdefault(spec,[]).append((c,km))
            if type(km) is int and km not in c["lengths"]:
                c["lengths"].append(km)
    for (network,radius,rounding),rows in groups.items():
        for direction in gulf.DIRECTIONS:
            selected = [(c,x) for c,x in rows if c["direction"]==direction]
            for sample,group in (("first_five",[(c,x) for c,x in selected if (c["start"],c["end"])==(1,5)]),
                                 ("all_windows",selected),("added",[(c,x) for c,x in selected if c["added"]])):
                yield dict(network=network,radius=radius,rounding=rounding,direction=direction,
                           sample=sample,**count(group))


def run(validate):
    cases,pairs,pins,after = sample()
    with source.connect(source.prepare()) as conn:
        graph = rn.build(conn,pins)
        roads = rn.measure(graph,pairs)
        del graph
        if validate:
            import rnc_verify
            rnc_verify.check(conn,pins,pairs,roads)
    rows = list(summarize(cases,roads))
    replay = subprocess.run(["node","road_margin.js"],cwd=HERE,check=True,timeout=120,stdout=subprocess.PIPE,
                            input=json.dumps(dict(**after,cases=cases,extra=EXTRA)).encode())
    trials = int(replay.stdout)
    require(trials>=len(cases)*4,"Missing road trials")
    return table(rows),dict(design=DESIGN,roster=gulf.NEW,detours=DETOURS,source=source.ZIP_SHA,
                            package=source.GPKG_SHA,credit=source.CREDIT,road=roads,cases=cases,trials=trials)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate",action="store_true")
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text,report = run(args.validate)
    if args.verify:
        require((HERE/"summary"/"road_margin.csv").read_text(encoding="utf8")==text,"Changed counts")
    if args.save:
        folder = gulf.sites.DATA/"experiments"/"margin-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private evidence",save(folder,report).name,report["trials"],"trials")
    print(text,end="")
