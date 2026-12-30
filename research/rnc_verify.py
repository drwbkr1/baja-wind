"""Second implementation for the national road replay, run only with --validate."""
from collections import defaultdict
from heapq import heappop, heappush
from math import asin, cos, dist, hypot, radians, sin
import struct

from collect import require
import rnc_network as rn

# Use a tighter box and read envelopes directly, without relying on the R-tree.
INNER = (-117.7,-113,28.5,33)
SQL = """
SELECT fid,UNION_INI,UNION_FIN,LONGITUD,geom,CIRCULA,
       CASE WHEN TIPO_VIAL IN ('Carretera','Camino') AND
                 COALESCE(COND_PAV,'')!='Con pavimento' THEN 1 ELSE 0 END, COND_PAV
FROM red_vial
WHERE CIRCULA IN ('Un sentido','Dos sentidos') AND ESTATUS='Habilitado'
  AND CONDICION='En operación' AND COALESCE(ADMINISTRA,'')!='Particular'
  AND TIPO_VIAL NOT IN ('Peatonal','Privada','Vereda','Rampa de frenado','Andador')
  AND in_box(substr(geom,9,32))
"""


def in_box(blob,area=INNER):
    x0,x1,y0,y1 = struct.unpack("<dddd",blob)
    return int(x1>=area[0] and x0<=area[1] and y1>=area[2] and y0<=area[3])


def vector(lat,lon):
    t,f = radians(lat),radians(lon)
    return (cos(t)*cos(f),cos(t)*sin(f),sin(t))


def metres(a,b):
    return 12742000*asin(dist(a,b)*.5)


def reverse(conn,pins,area=INNER,*,compact=False,surfaces=False):
    """Reverse each arc. Optionally collapse whole links outside endpoint neighborhoods."""
    conn.create_function("in_box",1,lambda blob:in_box(blob,area),deterministic=True)
    coords = {k:vector(*p) for k,p in pins.items()}
    graph = defaultdict(list)
    ends = defaultdict(list)
    num = vertex = 0
    written = measured = 0.
    for fid,a,b,m,geo,traffic,unpaved,pavement in conn.execute(SQL):
        points = [vector(y,x) for x,y in struct.iter_unpack("<dd",memoryview(geo)[49:])]
        n = len(points)
        lengths = [metres(p,q) for p,q in zip(points,points[1:])]
        length = sum(lengths)
        require(length>0 and m>0,"No line length")
        written+=m
        measured+=length
        candidates = coords
        if compact:
            # A quarter degree covers the 15 km surface exception throughout Baja.
            west,east,south,north = struct.unpack_from("<dddd",geo,8)
            candidates = {k:coords[k] for k,(y,x) in pins.items()
                          if west-.25<=x<=east+.25 and south-.25<=y<=north+.25}
        distances = {k:[metres(p,q) for p in points] for k,q in candidates.items()}
        if compact and not any(min(ds)<=3000 for ds in distances.values()):
            n,lengths = 2,[length]
        nodes = [a]+[(fid,i) for i in range(1,n-1)]+[b]
        local = frozenset(k for k,ds in distances.items() if max(ds)<=15000) if unpaved else None
        for key,ds in distances.items():
            for idx,d in enumerate(ds):
                if d<=3000:
                    ends[key].append((nodes[idx],d,local))
        walked = previous = 0
        for j,km in enumerate(lengths):
            u,v = nodes[j:j+2]
            w = m*km/length
            if surfaces:
                # A second geometry reader, summing from the opposite end of a trip.
                walked += km
                at = round(1000*m*walked/length)
                mm,previous = at-previous,at
                weight = (mm,mm if unpaved else 0,mm if pavement=="N/A" else 0)
                graph[v].append((u,*weight))
                if traffic=="Dos sentidos":
                    graph[u].append((v,*weight))
                continue
            graph[v].append((u,w,local))
            if traffic=="Dos sentidos":
                graph[u].append((v,w,local))
        num+=1
        vertex+=len(points)
    require(written and .985<measured/written<1.015,"Check source length units")
    print("Reverse check",num,"links,",vertex,"vertices, spherical/source length",round(measured/written,7))
    return graph,ends


def backward(graph,ends,record):
    start,end = record["start"],record["end"]
    mode = record["mode"]
    def keep(local):
        if local is None or mode=="motor":
            return True
        return mode=="local" and not local.isdisjoint((start,end))
    def terminals(k):
        return {a for a,d,local in ends[k] if d<=record["radius"]*1000 and keep(local)}
    initial,targets = terminals(end),terminals(start)
    if not initial or not targets:
        return "endpoint",None
    # Finalize once. A numeric counter breaks ties between integer and tuple keys.
    queue = []
    done = set()
    serial = 0
    for v in initial:
        serial+=1
        heappush(queue,(0.,serial,v))
    while queue:
        cost,_,v = heappop(queue)
        if v in done:
            continue
        if v in targets:
            return "found",cost
        done.add(v)
        for other,weight,permission in graph.get(v,()):
            if other not in done and keep(permission):
                serial+=1
                heappush(queue,(cost+weight,serial,other))
    return "disconnected",None


def segment_gap(points,pin):
    # Diagnostic only. Project small offsets to a local plane at the pin.
    y,x = pin
    xy = [(6371*radians(lon-x)*cos(radians(y)),6371*radians(lat-y)) for lat,lon in points]
    best = float("inf")
    for (a,b),(c,d) in zip(xy,xy[1:]):
        u,v = c-a,d-b
        t = min(1,max(0,-(a*u+b*v)/(u*u+v*v))) if u or v else 0
        best = min(best,hypot(a+t*u,b+t*v))
    return best


def check(conn,pins,pairs,rows):
    require(conn.execute("PRAGMA quick_check").fetchall()==[("ok",)],"GeoPackage failed checks")
    require(conn.execute("SELECT count(*) FROM red_vial").fetchone()==
            conn.execute("SELECT count(*) FROM rtree_red_vial_geom").fetchone(),"Road index incomplete")
    require(len(rows)==len(rn.MODES)*len(rn.RADII)*len(pairs),"Missing cases")
    # Distinguish vertex sampling from a missing approach line.
    gaps = []
    for pin in pins.values():
        y,x = pin
        bbox = (x-.1,x+.1,y-.1,y+.1)
        gaps.append(min((segment_gap(rn.geometry(data[4])[0],pin)
                         for data in conn.execute(rn.QUERY,bbox) if rn.enabled(*data[5:])),
                        default=float("inf")))
    print("Endpoints over 1 km from the nearest retained line",sum(g>1 for g in gaps),
          "over 1.25 km",sum(g>1.25 for g in gaps))
    graph,ends = reverse(conn,pins)
    for row in rows:
        state,m = backward(graph,ends,row)
        require(state==row["state"] and (m is None or abs(m-row["metres"])<.001),
                "Inspect extent, direction or length mismatch")
    print("Reproduced",len(rows),"road checks in reverse within one millimetre")
