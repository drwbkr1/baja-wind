"""Offline national road comparisons, split by coast pairing. No routing output."""
from hashlib import sha256
import json
from math import floor, isfinite
import sys

from atlas_map import encode
from collect import require
from evaluate import distance
from outlook import atomic_write
import rnc_network as rn
import rnc_source as source

FILE = "atlas-crossings.json"
VERSION = "rnc-crossing-v1"
OTHER_FILE = "atlas-other-roads.json"
OTHER_VERSION = "rnc-other-v1"
BOX = (-119,-109,22,33.8)
# Within each endpoint radius, motor graph first, then limited rural surfaces.
SCENARIOS = ((1,"motor"),(1,"local"),(3,"motor"),(3,"local"))


def eligible(s):
    return s["review"]=="check_local" and s["kind"] in ("campground","dispersed")


def fingerprint(rows):
    pins = {s["id"]:[s["state"],s["coast"],s["lat"],s["lon"]] for s in rows if eligible(s)}
    return sha256(encode(pins)).hexdigest()


def point(s):
    return s["lat"],s["lon"]


def pairs(rows, *, other=False):
    pool = [s for s in rows if eligible(s)]
    return {(a["id"],b["id"]):km for a in pool for b in pool
            if a["id"]!=b["id"] and ({a["coast"],b["coast"]}=={"Gulf","Pacific"})!=other and
            (km:=distance(point(a),point(b)))<=300}


def validate(layer,rows, *, other=False):
    require(layer["version"]==(OTHER_VERSION if other else VERSION) and layer["source"]==source.GPKG_SHA and
            layer["credit"]==source.CREDIT and layer["roster"]==fingerprint(rows),
            "Recheck national road or roster snapshot")
    selected = pairs(rows,other=other)
    links = layer["links"]
    require(isinstance(links,dict) and set(links)=={a+"|"+b for a,b in selected},
            "Incomplete crossing list")
    for (a,b),km in selected.items():
        values = links[a+"|"+b]
        require(isinstance(values,list) and len(values)==4,"Expected four map scenarios")
        for (radius,_),m in zip(SCENARIOS,values,strict=True):
            require(m in ("endpoint","disconnected") or (type(m) in (float,int) and isfinite(m)
                    and max(0,km-2*radius-1)*970<=m<=3000000),"Invalid map measurement")
        for i,j in ((0,1),(2,3),(2,0),(3,1)):
            # A tighter constraint cannot shorten a valid link or recover a missing one.
            wide,narrow = values[i],values[j]
            if not isinstance(narrow,str):
                require(not isinstance(wide,str) and wide<=narrow+rn.EPS,"Inconsistent distances")
            if wide=="endpoint":
                require(narrow=="endpoint","Inconsistent endpoint coverage")
    return links


def compile_layer(rows,conn, *, other=False):
    selected = pairs(rows,other=other)
    ids = {k for pair in selected for k in pair}
    pins = {s["id"]:point(s) for s in rows if s["id"] in ids}
    graph = rn.build(conn,pins,BOX)
    print("National road graph",dict(graph.audit),"maximum junction gap in m",round(graph.max_gap,4),flush=True)
    links = {}
    for a,b in sorted(selected):
        values = []
        for radius,mode in SCENARIOS:
            state,m = graph.solve(a,b,radius,mode)
            values.append(m if state=="found" else state)
        links[a+"|"+b] = values
        if len(links)%25==0:
            print("Measured",len(links),"of",len(selected),"directed pairs",flush=True)
    layer = dict(version=OTHER_VERSION if other else VERSION,source=source.GPKG_SHA,credit=source.CREDIT,
                 roster=fingerprint(rows),links=links)
    validate(layer,rows,other=other)
    return layer


def read(path,rows, *, other=False):
    info = json.loads(path.read_bytes())
    data = info["data"]
    require(sha256(encode(data)).hexdigest()==info["sha256"],"Changed crossing file")
    validate(data,rows,other=other)
    return data


def display_links(data):
    return {k:[v if isinstance(v,str) else floor(v/1000) for v in values]
            for k,values in data["links"].items()}


def attach(layers,folder,rows):
    for filename,key,other in ((FILE,"crossings",False),(OTHER_FILE,"otherRoads",True)):
        path = folder/filename
        if not path.exists():
            continue
        try:
            data = read(path,rows,other=other)
            layers[key] = display_links(data)
        except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,RecursionError,OverflowError):
            print("Skipping inconsistent optional national road layer",filename,file=sys.stderr)


def verify(rows,layer, *, other=False):
    """Read the source independently with a wider extent and traverse reversed arcs."""
    import rnc_verify
    links = validate(layer,rows,other=other)
    ids = {k for pair in pairs(rows,other=other) for k in pair}
    pins = {s["id"]:point(s) for s in rows if s["id"] in ids}
    with source.connect(source.prepare()) as conn:
        graph,ends = rnc_verify.reverse(conn,pins,(-120,-108.85,21.8,34),compact=True)
    total = 0
    for key,values in sorted(links.items()):
        a,b = key.split("|")
        for (radius,mode),expected in zip(SCENARIOS,values,strict=True):
            row = dict(start=a,end=b,radius=radius,mode=mode)
            state,m = rnc_verify.backward(graph,ends,row)
            require(state==expected if m is None else
                    not isinstance(expected,str) and abs(m-expected)<.001,
                    "Check extent, direction and geometry")
            total += 1
        if total%100==0:
            print(total,"independent checks passed",flush=True)
    print(total,"road scenarios reproduced including missing distances")


def build(*, other=False):
    import sites
    from stability import save
    evidence = sites.DATA/"experiments"/("reach-v1" if other else "crossing-v1")
    rows = sites.read_sites(sites.ROOT/"campsites.csv")
    with source.connect(source.prepare()) as conn:
        layer = compile_layer(rows,conn,other=other)
    evidence.mkdir(parents=True,exist_ok=True)
    record = dict(data=layer,sha256=sha256(encode(layer)).hexdigest())
    path = save(evidence,record)
    if other:
        verify(rows,layer,other=True)
    read(path,sites.read_sites(sites.ROOT/"campsites.csv"),other=other)
    atomic_write(sites.ROOT/(OTHER_FILE if other else FILE),encode(record))
    print("Private measurement record",path.name,"pairs",len(layer["links"]))


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--other",action="store_true",help="All remaining ordered pairs, including inland")
    args = parser.parse_args()
    if args.verify:
        import sites
        rows = sites.read_sites(sites.ROOT/"campsites.csv")
        path = sites.ROOT/(OTHER_FILE if args.other else FILE)
        verify(rows,read(path,rows,other=args.other),other=args.other)
    else:
        build(other=args.other)
