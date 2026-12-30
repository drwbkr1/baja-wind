"""Offline comparison of two shoreline maps. All point data stay private."""
from hashlib import sha256
import json
from math import cos, radians
import sys

import approach
from atlas_map import encode
from collect import require
from outlook import atomic_write
import road_sources
import upwind_layer as wind

VERSION = "shore-pair-v1"
ROOT = wind.ROOT.parent/VERSION
FILE = "atlas-shore-pair.json"
SOURCES = {"BC":"791b084d43073b6755956b8ca4e2ab21602d9387f16229d2e4a1f3b6222371e8",
           "BCS":"f4d9ee63cea88895415df5d352e8d43ff5f51dfbe938aab248ba2cede40bff30"}


def segments(folder):
    """Index the exact directed segments from both states once."""
    import shapely as sh
    from shore_check import coastline
    pairs,receipts = set(),{}
    for state,digest in SOURCES.items():
        path,rec = road_sources.verify(folder,state)
        require(rec["sha256"]==digest and rec["credit"]==road_sources.CREDIT and
                rec["license"]==road_sources.LICENSE,"Changed local shoreline source")
        receipts[state] = rec
        pairs.update((a[::-1],b[::-1]) for a,b in coastline(path,rec))
    require(pairs,"Missing coastline")
    return sh.STRtree(sh.linestrings(sorted(pairs))),receipts


def extent(point,km):
    import shapely as sh
    y,x = point
    dy = km*1000/approach.METRES
    dx = dy/cos(radians(y))
    return sh.box(x-dx,y-dy,x+dx,y+dy)


def local_land(tree,point,km):
    """Classify faces within a margin around all rays. No line means no side evidence."""
    import shapely as sh
    require(km>=12,"No margin for 10 km samples")
    # For distant inland points only, expand until the first shoreline.
    # Never skip an ambiguous window to get a different classification.
    for size in (km,2*km,4*km,72+1.5*km):
        box = extent(point,size)
        ids = tree.query(box,predicate="intersects")
        if not len(ids):
            continue
        lines = sh.get_parts(sh.intersection(tree.geometries.take(ids),box))
        edges = [line for line in lines if line.geom_type=="LineString" and line.length]
        coast = sh.multilinestrings(edges) if edges else None
        if coast is None or not sh.is_simple(coast):
            return None
        wet = approach.water_faces(list(sh.get_parts(sh.line_merge(coast,directed=True))),box)
        if not wet:
            return None
        land = box.difference(sh.union_all(wet))
        if not sh.is_valid(land) or land.is_empty:
            return None
        sh.prepare(land)
        return land
    return None


def local_profile(tree,point,km=12):
    from shore_check import screen
    land = local_land(tree,point,km)
    if land is None:
        return None
    p = wind.profile(land,point)
    # Compare side independently against the nearest oriented segment.
    ids = tree.query(extent(point,2.1))
    lines = [[(y,x) for x,y in tree.geometries[i].coords] for i in ids]
    flag,distance = screen(*point,lines)
    if flag in ("water","land"):
        require(p["land"]==(flag=="land"),"Local shoreline orientation disagrees")
    return dict(**p,review=flag,distance=distance)


def outline(boundary,point):
    """GSHHG in the same metre coordinates as the local roads. Round for display only."""
    import shapely as sh
    site = dict(lat=point[0],lon=point[1])
    lines = []
    for line in sh.get_parts(boundary.intersection(extent(point,2))):
        if line.geom_type=="LineString":
            pts = approach.pixels(approach.project(site,(y,x)) for x,y in line.coords)
            if len(pts)>=2:
                lines.append(pts)
    return lines


def compile_layer(global_layer,land,tree,km=12):
    profiles,entries = {},{}
    coastline = land.boundary
    for k,pair in wind.validate(global_layer).items():
        pin,cell = (tuple(pair[t]["point"]) for t in ("pin","cell"))
        for point in (pin,cell):
            if point not in profiles:
                profiles[point] = local_profile(tree,point,km)
        p,c = profiles[pin],profiles[cell]
        if p:
            counts = lambda profile:[sum(map(int,ray)) for ray in profile["rays"]]
            entries[k] = dict(pin=list(pin),cell=list(cell),globalLand=pair["pin"]["land"],localLand=p["land"],
                              near=p["review"]=="near",lines=outline(coastline,pin),pinCounts=counts(p),
                              cellCounts=counts(c) if c else None,profile=sha256(encode(pair)).hexdigest())
    layer = dict(version=VERSION,globalSource=wind.source.COAST_SHA,sources=SOURCES,sites=entries)
    return layer,profiles


def validate(layer):
    require(layer["version"]==VERSION and layer["globalSource"]==wind.source.COAST_SHA and
            layer["sources"]==SOURCES,"Check shoreline sources")
    for e in layer["sites"].values():
        for name in ("pin","cell"):
            y,x = e[name]
            require(type(y) in (int,float) and type(x) in (int,float) and 22<y<34 and -119<x<-108,
                    "Invalid position")
            values = e[name+"Counts"]
            if name=="cell" and values is None:
                continue
            require(isinstance(values,list) and len(values)==16 and
                    all(type(n) is int and 0<=n<=120 for n in values),"Invalid sample counts")
        require(all(type(e[k]) is bool for k in ("globalLand","localLand","near")),"Invalid side")
        require(isinstance(e["lines"],list) and all(isinstance(line,list) and len(line)>=2 and
                all(type(x) is int and type(y) is int and max(abs(x),abs(y))<=2000 for x,y in line)
                for line in e["lines"]),"Invalid comparison outline")
        require(isinstance(e["profile"],str) and len(e["profile"])==64,"Missing point binding")
    return layer["sites"]


def attach(layers,folder,rows):
    path = folder/FILE
    if not path.exists():
        return
    try:
        record = json.loads(path.read_bytes())
        require(record["sha256"]==sha256(encode(record["data"])).hexdigest(),"Changed shoreline comparison")
        entries = validate(record["data"])
        local,weather = {},{}
        for s in rows:
            k = s["id"]
            e = entries.get(k)
            if not e or tuple(e["pin"])!=wind.position(s):
                continue
            tile = layers.get("approaches",{}).get(k)
            if tile and tile["water"] and layers["roads"]["sources"]==SOURCES and e["lines"]:
                local[k] = {f:e[f] for f in ("pin","globalLand","localLand","near","lines")}
            pair = layers.get("upwind",{}).get(k)
            if pair and e["cellCounts"] and e["profile"]==sha256(encode(pair)).hexdigest():
                weather[k] = {f:e[f] for f in ("localLand","near","pinCounts","cellCounts")}
        if local:
            layers["shorePair"] = local
        if weather:
            layers["upwindPair"] = weather
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError,OverflowError):
        print("Skipping inconsistent optional shoreline comparison",file=sys.stderr)


def build(folder):
    import sites
    from stability import save
    rows = sites.read_sites(sites.ROOT/"campsites.csv")
    forecast = sites.outlook(sites.ROOT,rows,False)
    global_record = json.loads((sites.ROOT/wind.FILE).read_bytes())
    land,receipt = wind.coastline()
    current = wind.compile_layer(rows,forecast,land)
    require(global_record["data"]==current and global_record["sha256"]==sha256(encode(current)).hexdigest(),
            "Rebuild upwind layer before comparing")
    tree,sources = segments(folder)
    layer,profiles = compile_layer(current,land,tree)
    entries = validate(layer)
    require(entries,"No paired shoreline data")
    record = dict(data=layer,sha256=sha256(encode(layer)).hexdigest(),shore=receipt,local=sources)
    ROOT.mkdir(parents=True,exist_ok=True)
    path = save(ROOT,record)
    atomic_write(sites.ROOT/FILE,encode(record))
    print("Private shoreline comparison",path.name,len(entries),"pins",
          sum(p is not None for p in profiles.values()),"of",len(profiles),"points")


if __name__=="__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    build(parser.parse_args().snapshot)
