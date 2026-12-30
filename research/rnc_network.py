"""Offline RNC distance sensitivity. No navigation, driving times or route output."""
from collections import Counter, defaultdict
from heapq import heappop, heappush, heapify
from math import inf, isfinite
import struct

from collect import require
from evaluate import distance

# 1.25 km is a post-hoc check of an endpoint just outside the 1 km screen.
RADII = (1,1.25,3)
MODES = ("motor","local","paved")
BOX = (-119,-112,27,34)
OUT = {"Privada","Andador","Peatonal","Vereda","Rampa de frenado"}
ROAD = {"Camino","Carretera"}
# The geographic 2D little-endian LineString encoding of this specific GeoPackage.
HEADER = struct.Struct("<4si4dBII")
POINT = struct.Struct("<dd")
EPS = 1e-5  # metres


def geometry(blob):
    magic,srid,x0,x1,y0,y1,order,kind,n = HEADER.unpack_from(blob)
    require((magic,srid,order,kind)==(b"GP\x00\x03",6365,1,2) and
            n>=2 and len(blob)==HEADER.size+n*POINT.size, "Unexpected geometry header")
    require(-121<x0<=x1<-85 and 13<y0<=y1<36,"Unexpected envelope")
    points = [(lat,lon) for lon,lat in POINT.iter_unpack(memoryview(blob)[HEADER.size:])]
    require(all(x0-1e-8<=lon<=x1+1e-8 and y0-1e-8<=lat<=y1+1e-8 for lat,lon in points),
            "Geometry outside envelope")
    return points,(x0,x1,y0,y1)


def enabled(kind,pavement,status,condition,owner,traffic):
    if (status!="Habilitado" or condition!="En operación" or kind in OUT or
            owner=="Particular" or traffic not in ("Un sentido","Dos sentidos")):
        return None
    restricted = kind in ROAD and pavement!="Con pavimento"
    return traffic=="Dos sentidos",restricted


def link_parts(fid,first,last,metres,points,breaks):
    """Keep junction IDs, adding unique interior nodes only for possible endpoints."""
    cuts = sorted({0,len(points)-1,*breaks})
    if len(cuts)==2:
        return [(first,last,metres)]
    lengths = [0.]
    for a,b in zip(points,points[1:]):
        lengths.append(lengths[-1]+distance(a,b))
    require(lengths[-1]>0,"Zero length line")
    nodes = [first]+[-((fid<<32)+k) for k in cuts[1:-1]]+[last]
    return [(nodes[j],nodes[j+1],metres*(lengths[b]-lengths[a])/lengths[-1])
            for j,(a,b) in enumerate(zip(cuts,cuts[1:]))]


def allowed(local,mode,start,end):
    return local is None or mode=="motor" or (mode=="local" and (start in local or end in local))


class Network:
    def __init__(self,pins):
        self.pins = pins
        self.graph = defaultdict(list)
        self.near = {(key,r):defaultdict(set) for key in pins for r in RADII}
        self.audit = Counter()
        self.junctions = {}
        self.max_gap = 0.

    def add(self,fid,first,last,metres,points,box,both,restricted):
        require(all(type(k) is int and k>0 for k in (fid,first,last)) and
                isfinite(metres) and metres>0,"Invalid road record")
        for node,point in ((first,points[0]),(last,points[-1])):
            prev = self.junctions.setdefault(node,point)
            if prev!=point:
                self.max_gap = max(self.max_gap,1000*distance(prev,point))
        x0,x1,y0,y1 = box
        # At these latitudes 0.2 degrees exceeds 15 km in both directions.
        nearby = []
        local = set()
        for k,p in self.pins.items():
            lat,lon = p
            if not (y0-.2<=lat<=y1+.2 and x0-.2<=lon<=x1+.2):
                continue
            if restricted and all(distance(q,p)<=15 for q in points):
                local.add(k)
            if y0-.04<=lat<=y1+.04 and x0-.04<=lon<=x1+.04:
                for i,q in enumerate(points):
                    km = distance(q,p)
                    if km<=max(RADII):
                        nearby.append((k,i,km))
        access = frozenset(local) if restricted else None
        for k,i,km in nearby:
            node = first if not i else last if i==len(points)-1 else -((fid<<32)+i)
            for r in RADII:
                if km<=r:
                    self.near[k,r][node].add(access)
        self.add_links(link_parts(fid,first,last,metres,points,(i for _,i,_ in nearby)),both,access)
        self.audit["motor"]+=1
        self.audit["surface_limited"]+=int(restricted)
        self.audit["one_way"]+=int(not both)

    def add_links(self,parts,both,access):
        for a,b,cost in parts:
            self.graph[a].append((b,cost,access))
            if both:
                self.graph[b].append((a,cost,access))

    def solve(self,start,end,radius,mode):
        require(mode in MODES and radius in RADII, "Unknown road scenario")
        def nodes(key):
            return {k for k,opts in self.near[key,radius].items()
                    if any(allowed(opt,mode,start,end) for opt in opts)}
        source,target = nodes(start),nodes(end)
        if not source or not target:
            return "endpoint",None
        costs = dict.fromkeys(source,0.)
        queue = [(0.,k) for k in source]
        heapify(queue)
        while queue:
            length,a = heappop(queue)
            if costs[a]!=length:
                continue
            if a in target:
                return "found",length
            for b,m,local in self.graph.get(a,()):
                if allowed(local,mode,start,end) and length+m<costs.get(b,inf):
                    costs[b] = length+m
                    heappush(queue,(length+m,b))
        return "disconnected",None


QUERY = """
SELECT v.fid, v.UNION_INI, v.UNION_FIN, v.LONGITUD, v.geom,
       v.TIPO_VIAL, v.COND_PAV, v.ESTATUS, v.CONDICION, v.ADMINISTRA, v.CIRCULA
FROM rtree_red_vial_geom r JOIN red_vial v ON r.id=v.fid
WHERE r.maxx>=? AND r.minx<=? AND r.maxy>=? AND r.miny<=?
"""


def build(conn,pins,area=BOX):
    network = Network(pins)
    for fid,a,b,m,blob,*attrs in conn.execute(QUERY,area):
        network.audit["box"]+=1
        use = enabled(*attrs)
        if use is None:
            continue
        points,box = geometry(blob)
        network.add(fid,a,b,m,points,box,*use)
    require(network.audit["motor"]>0 and network.max_gap<=2,"Check road junction alignment")
    return network


def measure(network,pairs):
    records = []
    for start,end in sorted(pairs):
        checks = {}
        for radius in RADII:
            for i,mode in enumerate(MODES):
                state,m = network.solve(start,end,radius,mode)
                if i and m is not None:
                    require(checks[radius,MODES[i-1]]<=m+EPS,"Restriction shortened trip")
                if radius!=RADII[0]:
                    previous = checks[RADII[RADII.index(radius)-1],mode]
                    require(previous==inf or (m is not None and m<=previous+EPS),
                            "Flexible endpoints lost a connection")
                checks[radius,mode] = inf if m is None else m
                records.append(dict(start=start,end=end,radius=radius,mode=mode,state=state,metres=m))
    return records
