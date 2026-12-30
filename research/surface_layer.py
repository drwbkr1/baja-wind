"""Local INEGI road-surface comparisons. Distances only, no routes or online queries."""
from collections import defaultdict
from heapq import heapify, heappop, heappush
from math import inf
from hashlib import sha256
import json

from atlas_map import encode
from collect import require
import crossing_layer as layer
import rnc_network as rn
import rnc_source as source

FILE = "atlas-surfaces.json"
VERSION = "rnc-surfaces-1km-v1"
KM = 1_000_000  # millimetres
MAX = 1701*KM-1  # Daytime gain cannot exceed 100. 15 points + 0.05 per km.


class Network(rn.Network):
    def add_links(self, parts, both, access):
        # Split the length at rounded offsets so subdivisions conserve the whole link.
        total = last = 0
        for a,b,m in parts:
            total += m
            at = round(total*1000)
            mm,last = at-last,at
            weight = (mm,mm if access is not None else 0,mm if self.unknown else 0)
            self.graph[a].append((b,*weight))
            if both:
                self.graph[b].append((a,*weight))


def forward(conn, pins):
    graph = Network(pins)
    for fid,a,b,m,blob,*attrs in conn.execute(rn.QUERY,layer.BOX):
        flags = rn.enabled(*attrs)
        if flags is None:
            continue
        pavement = attrs[1]
        require(pavement in ("Sin pavimento","Con pavimento","N/A") and
                (pavement=="Sin pavimento")==flags[1], "Check national surface classifications")
        graph.unknown = pavement=="N/A"
        graph.add(fid,a,b,m,*rn.geometry(blob),*flags)
    require(graph.max_gap<=2 and graph.audit["motor"], "Check road graph alignment")
    return graph.graph,{k:set(graph.near[k,1]) for k in pins}


def backward(conn, pins):
    import rnc_verify
    graph,ends = rnc_verify.reverse(conn,pins,(-120,-108.85,21.8,34),compact=True,surfaces=True)
    return graph,{k:{v for v,m,_ in ends[k] if m<=1000} for k in pins}


def cap_for(graph, starts, goals, reverse):
    # With unpaved length first, the shortest of the least-unpaved tests is the last
    # possible improvement. With total length first, stop at the shortest instead.
    pending = {s for keys in goals.values() for s in keys}
    queue = [(0,0,x) for x in starts]
    heapify(queue)
    done,cap = set(),0
    while queue and pending:
        cost,other,x = heappop(queue)
        if x in done:
            continue
        done.add(x)
        if x in goals and pending.intersection(goals[x]):
            pending.difference_update(goals[x])
            cap = max(cap,other)
        for y,d,u,_ in graph.get(x,()):
            if y not in done:
                heappush(queue,(cost+d,other+u,y) if reverse else (cost+u,other+d,y))
    return min(cap,MAX)


def sweep(graph, starts, ends, reverse=False):
    """Keep each strict improvement, with less unknown surface breaking exact ties."""
    goals = defaultdict(list)
    for key,nodes in ends.items():
        for x in nodes:
            goals[x].append(key)
    results = {k:[] for k in ends}
    if not starts or not goals:
        return results
    cap = cap_for(graph, starts, goals, reverse)
    # Unpaved-first can otherwise cross most of the peninsula on roads with no
    # surface label. Nothing beyond the last minimum can improve either test.
    max_distance = cap_for(graph, starts, goals, False) if reverse else cap
    queue = [(0,0,0,x) for x in starts]
    heapify(queue)
    best = {}
    while queue:
        first,second,unknown,x = heappop(queue)
        if second>=best.get(x,inf):
            continue
        best[x] = second
        for k in goals.get(x,()):
            rows = results[k]
            if not rows or second<rows[-1][1]:
                rows.append((first,second,unknown))
        for y,d,u,z in graph.get(x,()):
            a,b = (first+u,second+d) if reverse else (first+d,second+u)
            if a<=cap and b<best.get(y,inf) and (not reverse or b<=max_distance):
                heappush(queue,(a,b,unknown+z,y))
    if reverse:
        for k,rows in results.items():
            results[k] = [(d,u,z) for u,d,z in reversed(rows)]
    return results


def compile_links(rows, reverse=False):
    pairs = set(layer.pairs(rows)) | set(layer.pairs(rows,other=True))
    pins = {s["id"]:layer.point(s) for s in rows if layer.eligible(s)}
    with source.connect(source.prepare()) as conn:
        graph,ends = (backward if reverse else forward)(conn,pins)
    # Integer vertex indices also make mixed junction and interior identifiers sortable.
    ids = defaultdict(lambda:len(ids))
    edges = {ids[x]:[(ids[y],d,u,z) for y,d,u,z in group] for x,group in graph.items()}
    del graph
    groups = {key:{ids[x] for x in nodes} for key,nodes in ends.items()}
    links = {}
    for i,k in enumerate(sorted(pins)):
        targets = {j:groups[j] for j in pins if ((j,k) if reverse else (k,j)) in pairs}
        paths = sweep(edges,groups[k],targets,reverse)
        for j,values in paths.items():
            key = j+"|"+k if reverse else k+"|"+j
            links[key] = values or ("endpoint" if not groups[k] or not groups[j] else "disconnected")
        if (i+1)%4==0:
            print("Checked",i+1,"of",len(pins),"origin groups" if not reverse else "destination groups",flush=True)
    return links


def baseline(folder, rows):
    a = layer.read(folder/layer.FILE, rows)
    b = layer.read(folder/layer.OTHER_FILE, rows, other=True)
    return a["links"] | b["links"]


def validate(links, refs):
    """Bind every directed trade-off to the original broad, 1 km comparison."""
    require(isinstance(links,dict) and set(links)==set(refs), "Surface pair coverage")
    for key,paths in links.items():
        expected = refs[key][0]
        if isinstance(expected,str):
            require(paths==expected,"Unexpected surface coverage")
            continue
        require(isinstance(paths,list) and paths,"Missing surface distances")
        last_d,last_u = -1,inf
        for d,u,z in paths:
            require(all(type(x) is int and 0<=x<=MAX for x in (d,u,z)) and
                    u+z<=d and d>last_d and u<last_u, "Invalid surface lengths or order")
            last_d,last_u = d,u
        # Millimetre rounding can accumulate across many links. The published
        # whole-kilometre comparison must agree exactly in every case.
        require(abs(paths[0][0]/1000-expected)<.05 and
                paths[0][0]//KM==int(expected/1000), "Shortest map test changed")


def read(folder,rows):
    record = json.loads((folder/FILE).read_bytes())
    data = record["data"]
    require(record["sha256"]==sha256(encode(data)).hexdigest() and data["version"]==VERSION and
            data["source"]==source.GPKG_SHA and data["credit"]==source.CREDIT and
            data["roster"]==layer.fingerprint(rows), "Recheck surface inputs")
    validate(data["links"],baseline(folder,rows))
    return data


def attach(layers,folder,rows):
    if not (folder/FILE).exists():
        return
    try:
        data = read(folder,rows)
        layers["surfaces"] = {k:v for k,v in data["links"].items() if isinstance(v,list)}
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,RecursionError,OverflowError):
        print("Skipping inconsistent optional road surface measurements")


def install(rows,links,reverse):
    import sites
    from outlook import atomic_write
    from stability import save
    validate(links,baseline(sites.ROOT,rows))
    require(encode(links)==encode(reverse), "Different forward and reverse surface comparisons")
    data = dict(version=VERSION,source=source.GPKG_SHA,credit=source.CREDIT,
                roster=layer.fingerprint(rows),links=links)
    record = dict(data=data,sha256=sha256(encode(data)).hexdigest())
    folder = sites.DATA/"experiments"/"surfaces-v1"
    folder.mkdir(parents=True,exist_ok=True)
    save(folder,record)
    require(layer.fingerprint(sites.read_sites(sites.ROOT/"campsites.csv"))==data["roster"],
            "Roster changed while measuring")
    atomic_write(sites.ROOT/FILE,encode(record))
    read(sites.ROOT,rows)
    print("Verified surface comparisons",len(links),"directed pairs")


if __name__=="__main__":
    import sites
    roster = sites.read_sites(sites.ROOT/"campsites.csv")
    install(roster,compile_links(roster),compile_links(roster,True))
