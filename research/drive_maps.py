"""Two successive forecasts, one fixed destination and two national road tests."""
import argparse
from collections import Counter
import json
import subprocess

import agreement_study as agreement
from atlas_map import encode
from collect import require
import crossing_layer as roads
from outlook import digest
from paired_errors import table
import repeat_study as repeat
from repeat_study import HERE, sites
from stability import save


DESIGN = "aa418adfe832bd0fba66812ec14f7f8a8e0b9151ed020d6ed5e9707defb628de"
MAPS = "72f9cf951aa4abc8a2b1326a1db418221a1ff47ee771e30f3f097df9f35dd8f2"
GROUPS = ("incomplete", "over", "edge", "surface", "below")
SUMMARY = HERE/"summary"/"drive_maps.csv"


def classify(metres, limit, current):
    """Use raw measurements independently of the atlas's integer comparison."""
    require(len(metres)==2, "Expected two distances")
    for m in metres:
        require(m in ("endpoint","disconnected") or type(m) in (int,float) and 0<=m<=3000000,
                "Invalid distance")
    complete = all(type(m) in (int,float) and m>=1000 for m in metres)
    broad,limited = metres
    if complete:
        require(broad<=limited+.001, "Narrower road set shortened the trip")
    if limit is None:
        return "incomplete",False,False
    require(type(limit) is int and type(current) is int and 1<=limit<=current, "Inconsistent limits")
    if not complete:
        return "incomplete",False,False
    start,stop = 1000*limit,1000*(limit+1)
    # Distances at start or just above it share a label in the map.
    if broad>=stop:
        kind = "over"
    elif any(start<=m<stop for m in metres):
        kind = "edge"
    elif limited>=stop:
        kind = "surface"
    else:
        kind = "below"
    return kind,stop<=limited<1000*(current+1),any(start<m<stop for m in metres)


def compare(row, raw, app):
    keys = ("index","origin","target","scope","wait")
    decision = {k:row[k] for k in keys}
    joint = row["joint"]
    shared = joint["shared"]
    late, = (t for t in row["trials"] if t["hour"]==15 and t["km"] is None)
    require(all(app[k]==v for k,v in decision.items()) and app["shared"]==shared and
            app["afternoon"]==late["both"], "Changed selection or afternoon pass")
    decision.update(agreed=shared is not None,afternoon=late["both"],dates=row["dates"])
    if not shared:
        require(app["road"] is None, "Road agreement without a wind agreement")
        return decision
    limit = shared["km"]
    test = app["road"]
    require((test is None)==(limit is None), "Missing joint comparison")
    if test:
        require(test["limit"]==limit, "Different road limit")
    decision.update(shared=shared,current=joint["current"]["km"],metres=raw)
    for pos,key in [(0,"primary"),(2,"wider")]:
        lengths = raw[pos:pos+2]
        kind,earlier,rounded = classify(lengths,limit,decision["current"])
        if test:
            broad,limited = [m if isinstance(m,str) else int(m/1000) for m in lengths]
            require(test[key]==dict(kind=kind,broad=broad,limited=limited,earlierOnly=earlier),
                    "Road classification differs from measurements")
        decision[key] = dict(kind=kind,earlier=earlier,rounded=rounded)
    return decision


def summarize(rows):
    for scope in ("free","beach_all"):
        for wait in (False,True):
            def count(radius, category, subset):
                return dict(scope=scope,first_day=1+int(wait),radius=radius,category=category,
                            cases=len(subset),drives=len({(r["origin"],r["target"]) for r in subset}),
                            issues=len({r["index"] for r in subset}))
            selected = [r for r in rows if r["scope"]==scope and r["wait"]==wait]
            agreed = [r for r in selected if r["agreed"]]
            yield count("all","moves",selected)
            yield count("all","agreed",agreed)
            yield count("all","changed",[r for r in agreed if r["primary"]["kind"]!=r["wider"]["kind"]])
            for radius,key in [(1,"primary"),(3,"wider")]:
                kinds = Counter(r[key]["kind"] for r in agreed)
                require(not set(kinds)-set(GROUPS), "Unknown road result")
                for kind in GROUPS:
                    yield count(radius,kind,[r for r in agreed if r[key]["kind"]==kind])
                yield count(radius,"earlier_only",[r for r in agreed if r[key]["earlier"]])
                yield count(radius,"rounded_excess",[r for r in agreed if r[key]["rounded"]])
                yield count(radius,"below_at_15",[r for r in agreed if r[key]["kind"]=="below" and r["afternoon"]])


def run():
    require(digest((HERE/"drive_maps_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Design changed")
    previous,record = agreement.run()
    require(previous==(HERE/"summary"/"agreement.csv").read_text(encoding="utf8"), "Agreement changed")
    source,manifest = repeat.inputs()
    require(manifest==record["files"], "Changed receipts")
    layers,raw,files = {},{},[]
    for name,key,other in [(roads.FILE,"crossings",False),(roads.OTHER_FILE,"otherRoads",True)]:
        path = sites.ROOT/name
        data = roads.read(path,source["sites"],other=other)
        files.append(path.read_bytes())
        require(not raw.keys() & data["links"].keys(), "Duplicate road pair")
        raw.update(data["links"])
        layers[key] = roads.display_links(data)
    require(digest(b"".join(files))==MAPS, "Changed roads")
    moves = [{k:r[k] for k in ("index","origin","target","scope","wait","dates")} for r in record["rows"]]
    app = json.loads(subprocess.check_output(["node","drive_maps.js"],cwd=HERE,
                     input=encode(dict(source,layers=layers,moves=moves)),timeout=120))
    rows = [compare(r,raw[r["origin"]+"|"+r["target"]],a)
            for r,a in zip(record["rows"],app,strict=True)]
    inputs = {name:digest((HERE/name).read_bytes()) for name in
              ("drive_maps.js","drive_maps.py","crossing_layer.py","agreement_study.py","agreement_study.js")}
    return dict(design=DESIGN,maps=MAPS,roster=record["roster"],inputs={**record["inputs"],**inputs},
                receipts=record["receipts"],manifest=manifest,rows=rows,counts=list(summarize(rows)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    text = table(report["counts"])
    if args.verify or args.save and SUMMARY.exists():
        require(text==SUMMARY.read_text(encoding="utf8"), "Unexpected counts")
    if args.save:
        if not SUMMARY.exists():
            with SUMMARY.open("x",encoding="utf8",newline="") as out:
                out.write(text)
        folder = sites.DATA/"experiments"/"drive-maps-v1"
        folder.mkdir(parents=True,exist_ok=True)
        save(folder,report)
    print(text,end="")
