"""Private, optional checks for the distance omitted between each pin and the road."""
from collections import defaultdict
from heapq import heapify, heappop, heappush
from itertools import count
import json
from math import inf, isfinite

from atlas_map import encode
from collect import require
import crossing_layer as roads
from evaluate import distance
from outlook import atomic_write, digest
import rnc_network as rn
import rnc_source as source
from surface_layer import baseline

FILE = "atlas-road-gaps.json"
VERSION = "rnc-road-gaps-v1"
RADII = (1,3)


class Network(rn.Network):
    """Keep the offset of each eligible vertex, including distinct incident roads."""
    def __init__(self,pins):
        super().__init__(pins)
        self.ends = defaultdict(list)

    def add(self,fid,first,last,metres,points,box,both,restricted):
        super().add(fid,first,last,metres,points,box,both,restricted)
        west,east,south,north = box
        candidates = []
        local = set()
        for key,(lat,lon) in self.pins.items():
            if not (south-.2<=lat<=north+.2 and west-.2<=lon<=east+.2):
                continue
            if restricted and all(distance(p,(lat,lon))<=15 for p in points):
                local.add(key)
            if south-.04<=lat<=north+.04 and west-.04<=lon<=east+.04:
                candidates.append(key)
        access = frozenset(local) if restricted else None
        for key in candidates:
            for i,p in enumerate(points):
                m = distance(p,self.pins[key])*1000
                if m<=3000:
                    node = first if not i else last if i==len(points)-1 else -((fid<<32)+i)
                    self.ends[key].append((node,m,access))


def forward(conn,pins):
    graph = Network(pins)
    for fid,a,b,m,blob,*attrs in conn.execute(rn.QUERY,roads.BOX):
        flags = rn.enabled(*attrs)
        if flags is not None:
            graph.add(fid,a,b,m,*rn.geometry(blob),*flags)
    require(graph.max_gap<=2 and graph.audit["motor"]>0,"Bad road graph")
    for key in pins:
        for radius in RADII:
            found = defaultdict(set)
            for node,m,access in graph.ends[key]:
                if m<=1000*radius:
                    found[node].add(access)
            require(found==graph.near[key,radius],"Endpoint mismatch")
    return graph.graph,graph.ends


def terminal(ends,key,radius,mode,a,b):
    result = {}
    for node,m,rule in ends[key]:
        if m<=1000*radius and rn.allowed(rule,mode,a,b):
            result[node] = min(result.get(node,inf),m)
    return result


def shortest(graph,starts,goals,a,b,mode):
    """Multi-source Dijkstra with nonzero start and finish costs."""
    if not starts or not goals:
        return "endpoint"
    order = count()
    cost = dict(starts)
    queue = [(v,next(order),u) for u,v in starts.items()]
    heapify(queue)
    best = inf
    while queue:
        m,_,u = heappop(queue)
        if m>=best:
            break
        if m!=cost[u]:
            continue
        if u in goals:
            best = min(best,m+goals[u])
        for v,d,rule in graph.get(u,()):
            new = m+d
            if new<best and new<cost.get(v,inf) and rn.allowed(rule,mode,a,b):
                cost[v] = new
                heappush(queue,(new,next(order),v))
    return best if best<inf else "disconnected"


def reverse_search(graph,ends,a,b,radius,mode):
    """Use the opposite arcs, starting at the destination and settling a virtual finish."""
    def points(k):
        return [(v,m) for v,m,rule in ends[k] if m<=radius*1000 and
                (mode=="motor" or rule is None or not rule.isdisjoint((a,b)))]
    initial,final = points(b),points(a)
    if not initial or not final:
        return "endpoint"
    out = defaultdict(list)
    for v,m in final:
        out[v].append(m)
    order = count()
    queue = [(m,next(order),v) for v,m in initial]
    heapify(queue)
    done = set()
    while queue:
        m,_,v = heappop(queue)
        if v is None:
            return m
        if v in done:
            continue
        done.add(v)
        for d in out.get(v,()):
            heappush(queue,(m+d,next(order),None))
        for u,d,rule in graph.get(v,()):
            if u not in done and (mode=="motor" or rule is None or not rule.isdisjoint((a,b))):
                heappush(queue,(m+d,next(order),u))
    return "disconnected"


def measure(path,rows,refs,reverse):
    import rnc_verify
    pins = {s["id"]:roads.point(s) for s in rows if roads.eligible(s)}
    with source.connect(path) as conn:
        if reverse:
            graph,ends = rnc_verify.reverse(conn,pins,(-120,-108.85,21.8,34),compact=True)
        else:
            graph,ends = forward(conn,pins)
    print("Reverse" if reverse else "Forward",len(graph),"road vertices with outgoing edges",flush=True)
    links = {}
    for i,key in enumerate(sorted(refs),1):
        a,b = key.split("|")
        values = []
        for radius,mode in roads.SCENARIOS:
            if reverse:
                m = reverse_search(graph,ends,a,b,radius,mode)
            else:
                start,goal = [terminal(ends,k,radius,mode,a,b) for k in (a,b)]
                m = shortest(graph,start,goal,a,b,mode)
            values.append(m)
        links[key] = values
        if i%50==0:
            print(i,"of",len(refs),"directed pairs",flush=True)
    validate(links,refs)
    return links


def validate(links,refs):
    require(isinstance(links,dict) and set(links)==set(refs),"Road pair mismatch")
    for key,values in links.items():
        require(isinstance(values,list) and len(values)==4,"Unexpected road scenarios")
        for (radius,_),raw,m in zip(roads.SCENARIOS,refs[key],values,strict=True):
            if isinstance(raw,str):
                require(raw==m,"Different connection status")
            else:
                require(type(m) in (float,int) and isfinite(m) and m>=0 and
                        raw-rn.EPS<=m<=raw+2000*radius+rn.EPS,"Impossible approach distance")
        for i,j in ((0,1),(2,3),(2,0),(3,1)):
            if not isinstance(values[j],str):
                require(not isinstance(values[i],str) and values[i]<=values[j]+rn.EPS,
                        "Restriction shortened the drive")


def agreement(first,second,refs):
    for result in (first,second):
        validate(result,refs)
    for k,row in first.items():
        for x,y in zip(row,second[k],strict=True):
            if not isinstance(x,str):
                require(abs(x-y)<.001 and (x<=1000*int(x/1000))==(y<=1000*int(y/1000))
                        and int(x/1000)==int(y/1000),"Opposite searches disagree")


def read(folder,rows):
    record = json.loads((folder/FILE).read_bytes())
    data = record["data"]
    refs = baseline(folder,rows)
    require(record["sha256"]==digest(encode(data)) and data["source"]==source.GPKG_SHA and
            data["version"]==VERSION and data["credit"]==source.CREDIT and
            data["roster"]==roads.fingerprint(rows) and data["baseline"]==digest(encode(refs)),
            "Stale approach comparison")
    validate(data["links"],refs)
    return data,refs


def display(links,refs):
    # Round upward to metres to preserve comparison with every whole-km cutoff.
    from math import ceil
    return {k:[None if isinstance(x,str) else [ceil(x),ceil(y)] for x,y in zip(refs[k],v,strict=True)]
            for k,v in links.items()}


def attach(layers,folder,rows):
    if not (folder/FILE).exists():
        return
    try:
        data,refs = read(folder,rows)
        layers["roadGaps"] = display(data["links"],refs)
    except (OSError,ValueError,KeyError,TypeError,OverflowError,AttributeError,IndexError,RecursionError):
        print("Skipping inconsistent optional road approach comparison")


def build():
    import sites
    from stability import save
    rows = sites.read_sites(sites.ROOT/"campsites.csv")
    refs = baseline(sites.ROOT,rows)
    path = source.prepare()
    results = []
    for reverse in (False,True):
        results.append(measure(path,rows,refs,reverse))
    agreement(*results,refs)
    data = dict(version=VERSION,source=source.GPKG_SHA,credit=source.CREDIT,
                roster=roads.fingerprint(rows),baseline=digest(encode(refs)),links=results[0])
    folder = sites.DATA/"experiments"/"road-gaps-layer-v1"
    folder.mkdir(parents=True,exist_ok=True)
    save(folder,dict(data=data,reverse=results[1]))
    latest = sites.read_sites(sites.ROOT/"campsites.csv")
    require(roads.fingerprint(latest)==data["roster"] and refs==baseline(sites.ROOT,latest),
            "Road inputs changed")
    atomic_write(sites.ROOT/FILE,encode(dict(data=data,sha256=digest(encode(data)))))
    read(sites.ROOT,latest)
    print(len(refs)*4,"national road comparisons verified")


if __name__=="__main__":
    build()
