"""Locate unmatched motor-road endpoints. No route or road coordinates in the output."""
import argparse
import json
from math import asin, cos, dist, hypot, inf, radians
import struct
import sys

from atlas_map import encode
from collect import require
import crossing_layer as roads
from evaluate import distance
from outlook import atomic_write, digest
import rnc_network as rn
import rnc_source as source
import rnc_verify as audit

FILE = "atlas-road-ends.json"
VERSION = "rnc-ends-v1"
BANDS = ("near","wide","outside")
R = 6371000


def band(metres):
    return "near" if metres<=1000 else "wide" if metres<=3000 else "outside"


def segment(pin,a,b):
    """Distance from a local origin to a segment in a tangent plane, metres."""
    x = R*radians(a[1]-pin[1])*cos(radians(pin[0]))
    y = R*radians(a[0]-pin[0])
    dx = R*radians(b[1]-a[1])*cos(radians(pin[0]))
    dy = R*radians(b[0]-a[0])
    length2 = dx*dx+dy*dy
    t = min(1,max(0,-(x*dx+y*dy)/length2)) if length2 else 0
    return hypot(x+t*dx,y+t*dy)


def arc(p,a,b):
    """Separate spherical calculation. Inputs are 3D unit vectors."""
    end = min(audit.metres(p,a),audit.metres(p,b))
    # A perpendicular to the great circle only counts within the shorter arc.
    u,v = dist(p,a)**2,dist(p,b)**2
    chord = dist(a,b)**2
    if not chord or v-u>=chord*(1-u/2) or u-v>=chord*(1-v/2):
        return end
    x,y,z = (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    sine = abs(x*p[0]+y*p[1]+z*p[2])/hypot(x,y,z)
    return min(end,R*asin(min(1,sine)))


def indexed(conn,pins):
    result = {}
    for k,p in pins.items():
        y,x = p
        require(-118<x<-109.1 and 22.1<y<33.6, "Recheck local envelope")
        vertex = line = inf
        # 0.04 degrees in either axis covers 3 km throughout the roster.
        for row in conn.execute(rn.QUERY,(x-.04,x+.04,y-.04,y+.04)):
            if rn.enabled(*row[5:]) is None:
                continue
            pts,_ = rn.geometry(row[4])
            vertex = min(vertex,min(1000*distance(p,q) for q in pts))
            line = min(line,min(segment(p,a,b) for a,b in zip(pts,pts[1:])))
        result[k] = vertex,line
    return result


def scanned(conn,pins):
    # Read raw envelopes instead of the spatial index. Use the reverse study's
    # SQL eligibility filter, independent WKB decode and spherical distances.
    conn.create_function("in_box",1,lambda blob:audit.in_box(blob,roads.BOX),deterministic=True)
    vec = {k:audit.vector(*p) for k,p in pins.items()}
    result = dict.fromkeys(pins,(inf,inf))
    for row in conn.execute(audit.SQL):
        geo = row[4]
        west,east,south,north = struct.unpack_from("<dddd",geo,8)
        candidates = [k for k,(y,x) in pins.items() if west-.05<=x<=east+.05 and south-.05<=y<=north+.05]
        if not candidates:
            continue
        points = [audit.vector(y,x) for x,y in struct.iter_unpack("<dd",memoryview(geo)[49:])]
        for k in candidates:
            v,l = result[k]
            p = vec[k]
            result[k] = (min(v,min(audit.metres(q,p) for q in points)),
                         min(l,min(arc(p,a,b) for a,b in zip(points,points[1:]))))
    return result


def agree(first,second):
    require(first and first.keys()==second.keys(),"Different endpoints")
    result = {}
    for k,(v,l) in first.items():
        vv,ll = second[k]
        require(band(v)==band(vv) and band(l)==band(ll),"Disputed pin radius")
        require(min(v,vv)>3000 or abs(v-vv)<.001,"Vertex distances differ")
        require(min(l,ll)>3000 or abs(l-ll)<5,"Segment distances differ")
        result[k] = dict(vertex=band(v),line=band(l))
    return result


def validate(data,rows,layers):
    require(data["version"]==VERSION and data["source"]==source.GPKG_SHA and data["credit"]==source.CREDIT
            and data["roster"]==roads.fingerprint(rows),"Changed source or roster")
    pins = data["pins"]
    require(set(pins)=={s["id"] for s in rows if roads.eligible(s)},"Incomplete pin set")
    for point in pins.values():
        require(set(point)=={"vertex","line"} and point["vertex"] in BANDS and point["line"] in BANDS and
                BANDS.index(point["line"])<=BANDS.index(point["vertex"]),"Invalid distance band")
    for name,other in (("crossings",False),("otherRoads",True)):
        expected = {a+"|"+b for a,b in roads.pairs(rows,other=other)}
        require(set(layers.get(name,{}))==expected,"Road coverage changed")
        for key in expected:
            a,b = key.split("|")
            values = layers[name][key]
            for i in (0,2):
                absent = any(BANDS.index(pins[k]["vertex"])>i//2 for k in (a,b))
                require((values[i]=="endpoint")==absent,"Road endpoint mismatch")
    return pins


def read(folder,rows,layers):
    record = json.loads((folder/FILE).read_bytes())
    require(digest(encode(record["data"]))==record["sha256"],"Changed road evidence")
    return validate(record["data"],rows,layers)


def attach(layers,folder,rows):
    if not (folder/FILE).exists():
        return
    try:
        layers["roadEnds"] = read(folder,rows,layers)
    except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError,RecursionError,OverflowError):
        print("Skipping incompatible road endpoints",file=sys.stderr)


def build(verify):
    import sites
    rows = sites.read_sites(sites.ROOT/"campsites.csv")
    pins = {s["id"]:roads.point(s) for s in rows if roads.eligible(s)}
    with source.connect(source.prepare()) as conn:
        first = indexed(conn,pins)
        print("Spatial index checked. Comparing independent road scan.",flush=True)
        ends = agree(first,scanned(conn,pins))
    data = dict(source=source.GPKG_SHA,credit=source.CREDIT,version=VERSION,
                roster=roads.fingerprint(rows),pins=ends)
    latest = sites.read_sites(sites.ROOT/"campsites.csv")
    layers = {}
    roads.attach(layers,sites.ROOT,latest)
    validate(data,latest,layers)
    path = sites.ROOT/FILE
    record = encode(dict(data=data,sha256=digest(encode(data))))
    if verify:
        require(path.read_bytes()==record,"Stored road endpoint results differ")
    elif not path.exists() or path.read_bytes()!=record:
        atomic_write(path,record)
    require(read(sites.ROOT,latest,layers)==ends,"Failed endpoint readback")
    print(len(ends),"eligible pins verified against",len(layers["crossings"])+len(layers["otherRoads"]),
          "directed road comparisons")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true",help="Recompute without replacing the private file")
    build(parser.parse_args().verify)
