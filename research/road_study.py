"""Test private camp-to-road coverage. No network, directions, or driving times."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from heapq import heappop, heappush
from importlib.metadata import version
import json
from math import floor, inf
from pathlib import Path

from evaluate import distance
from road_sources import ROOT, STATES, verify
from sites import read_sites

PRIMARY = {"motorway", "trunk", "primary", "secondary", "tertiary"}
ROADS = PRIMARY | {k+"_link" for k in PRIMARY} | {
    "unclassified", "residential", "living_street", "service", "track"}
PAVED = {"asphalt", "paved", "concrete", "concrete:plates", "concrete:lanes", "paving_stones"}
ACCESS = {"access","vehicle","motor_vehicle","motorcar"}
LIMIT = 100  # km direct
SNAP = 1  # km, a search limit only


def restricted(tags):
    for key,value in tags.items():
        stem = key.split(":")[0]
        if stem in ACCESS and (":" in key or value not in ("yes","permissive","designated")):
            return True
        if stem in ("maxwidth","maxheight","maxweight","maxlength","maxaxleload","opening_hours"):
            return True
    return (tags.get("barrier") not in (None,"no","cattle_grid","toll_booth")
            or tags.get("ford") not in (None,"no") or tags.get("highway")=="ford"
            or tags.get("4wd_only") not in (None,"no")
            or tags.get("impassable")=="yes"
            or tags.get("smoothness") in ("very_bad","horrible","very_horrible","impassable")
            or tags.get("surface") in ("mud","sand","deep_sand"))


def ford_only(tags):
    stripped = {k:v for k,v in tags.items() if k!="ford" and (k,v)!=("highway","ford")}
    return restricted(tags) and not restricted(stripped)


def direction(tags):
    """1 along way, -1 against, 0 both, None for an excluded road."""
    kind = tags.get("highway")
    if kind not in ROADS or restricted(tags) or tags.get("area")=="yes":
        return None
    if kind=="service" and tags.get("service") not in (None,"alley"):
        return None
    if any(k.startswith("oneway:") and k.split(":")[1] in ACCESS|{"conditional"} for k in tags):
        return None
    implied = kind in ("motorway","motorway_link") or tags.get("junction")=="roundabout"
    return {"yes":1, "1":1, "true":1, "-1":-1, "no":0, "0":0, "false":0}.get(
        tags.get("oneway","yes" if implied else "no"))


def bucket(point):
    return tuple(floor(x*50) for x in point)


class Network:
    def __init__(self):
        self.xy = {}
        self.edges = defaultdict(list)
        self.ways = {}
        self.blocked = set()
        self.water = set()
        self.via = set()
        self.closed_ways = set()
        self.candidates = defaultdict(list)
        self.audit = Counter()

    def add(self, key, tags, nodes):
        direct = direction(tags)
        if direct is None:
            self.audit["excluded_ways"] += 1
            return
        kind = tags["highway"]
        self.ways[key] = (kind, tags.get("surface"), tags.get("toll")=="yes")
        for (a,x),(b,y) in zip(nodes,nodes[1:]):
            if a==b:
                continue
            km = distance(x,y)
            self.xy[a],self.xy[b] = x,y
            if direct>=0:
                self.edges[a].append((b,km,key))
            if direct<=0:
                self.edges[b].append((a,km,key))
            self.audit["segments"] += 1

    def index(self):
        # No snapping to motorways, ramps, restricted nodes or closed ways.
        self.candidates.clear()
        for a,edges in self.edges.items():
            if a in self.blocked:
                continue
            types = {self.ways[w][0] for b,_,w in edges
                     if w not in self.closed_ways and b not in self.blocked}
            types = {k for k in types if k!="motorway" and not k.endswith("_link")}
            if types:
                self.candidates[bucket(self.xy[a])].append((a,types=={"track"}))

    def nearest(self, point, tracks):
        # At Baja latitudes one 0.02-degree bin is wider than the 1 km search limit.
        i,j = bucket(point)
        choices = ((distance(point,self.xy[a]),a) for x in range(i-1,i+2) for y in range(j-1,j+2)
                   for a,only_track in self.candidates.get((x,y),()) if tracks or not only_track)
        km,node = min(choices,default=(inf,None))
        return (km,node) if km<=SNAP else (None,None)

    def paths(self, start, targets, tracks, *, diagnostic=False):
        """Shortest mapped lengths for one origin. Preserve directed edges."""
        blocked = self.blocked if not diagnostic else (self.blocked-self.water)|self.via
        remain = set(targets)
        queue = [(0.,start)]
        cost = {start:0.}
        prev = {}
        while queue and remain:
            d,a = heappop(queue)
            if d!=cost[a] or a in blocked:
                continue
            if a in remain:
                remain.remove(a)
                # No paths, distances or turn details from the diagnostic pass.
                yield a,None if diagnostic else self.describe(prev,start,a,d)
            for b,km,w in self.edges.get(a,()):
                if (b in blocked or w in self.closed_ways
                        or (not tracks and self.ways[w][0]=="track")):
                    continue
                alt = d+km
                if alt < cost.get(b,inf):
                    cost[b] = alt
                    if not diagnostic:
                        prev[b] = (a,km,w)
                    heappush(queue,(alt,b))

    def describe(self, prev, start, end, total):
        lengths = dict(track=0.,surface_unlisted=0.,other_surface=0.,paved=0.,toll=0.)
        ids = []
        while end!=start:
            end,km,w = prev[end]
            kind,surface,toll = self.ways[w]
            if kind=="track":
                lengths["track"] += km
            if toll:
                lengths["toll"] += km
            lengths["surface_unlisted" if not surface else "paved" if surface in PAVED else "other_surface"] += km
            if not ids or ids[-1]!=w:
                ids.append(w)
        return dict(network_km=total,km_by_tag=lengths,way_ids=list(reversed(ids)))


def load(path, receipt):
    import osmium
    with osmium.io.Reader(str(path)) as source:
        header = source.header()
        if (header.get("osmosis_replication_timestamp")!=receipt["replication_utc"]
                or header.get("osmosis_replication_sequence_number")!=str(receipt["sequence"])):
            raise ValueError("PBF state differs from receipt")
    network = Network()
    keys = ("highway","barrier","ford","type","maxwidth","maxheight","maxweight","maxlength",
            "maxaxleload","opening_hours","4wd_only","impassable",*sorted(ACCESS))
    objects = osmium.FileProcessor(str(path)).with_locations().with_filter(osmium.filter.KeyFilter(*keys))
    for obj in objects:
        if obj.is_node():
            tags = dict(obj.tags)
            if restricted(tags):
                network.blocked.add(obj.id)
                if ford_only(tags):
                    network.water.add(obj.id)
        elif obj.is_way() and "highway" in obj.tags:
            if any(not n.location.valid() for n in obj.nodes):
                network.audit["incomplete_ways"] += 1
                continue
            nodes = [(n.ref,(n.lat,n.lon)) for n in obj.nodes]
            network.add(obj.id,dict(obj.tags),nodes)
        elif obj.is_relation() and obj.tags.get("type","").startswith("restriction"):
            # Without a turn-aware router exclude the whole via node or way.
            network.audit["turn_relations"] += 1
            for m in obj.members:
                if m.role=="via":
                    (network.via if m.type=="n" else network.closed_ways).add(m.ref)
    if not network.xy or not network.ways:
        raise ValueError("Empty mapped network")
    network.blocked.update(network.via)
    network.index()
    network.audit.update(nodes=len(network.xy),ways=len(network.ways),
                         ford_only_nodes=len(network.water-network.via))
    return network


def panel(rows):
    return {s["id"]:s for s in rows if s["kind"] in ("campground","dispersed")
            and s["review"]=="check_local"}


def point(s):
    return s["lat"],s["lon"]


def comparisons(camps):
    return [dict(origin=a,destination=b,direct_km=d,
                 area=camps[a]["precision"]=="area" or camps[b]["precision"]=="area",
                 cross_region=camps[a]["coast"]!=camps[b]["coast"])
            for a in sorted(camps) for b in sorted(camps)
            if a!=b and (d:=distance(point(camps[a]),point(camps[b])))<=LIMIT]


def examine(network, code, camps, pairs, tracks):
    profile = "include_tracks" if tracks else "roads"
    snaps = {k:network.nearest(point(s),tracks) for k,s in camps.items() if s["state"]==code}
    for a,(gap,start) in snaps.items():
        reachable = []
        for row in pairs:
            if row["origin"]!=a:
                continue
            b = row["destination"]
            if b not in snaps:
                row[profile] = dict(status="different_extract")
                continue
            end_gap,end = snaps[b]
            out = row[profile] = dict(origin_gap_km=gap,destination_gap_km=end_gap,
                                      start_node=start,end_node=end,status="unconnected")
            if start is None or end is None:
                out["status"] = "unmatched_pin"
            elif start==end:
                out["status"] = "same_node"
            else:
                reachable.append(out)
        if reachable:
            paths = dict(network.paths(start,[out["end_node"] for out in reachable],tracks))
            for out in reachable:
                if out["end_node"] in paths:
                    out.update(paths[out["end_node"]],status="mapped")
            # Change one assumption only. Never use these connections to give advice.
            missing = [out for out in reachable if out["status"]=="unconnected"]
            if missing:
                extra = dict(network.paths(start,[out["end_node"] for out in missing],tracks,diagnostic=True))
                for out in missing:
                    out["ford_sensitive"] = out["end_node"] in extra
    return sum(node is not None for _,node in snaps.values())


def summarize(pairs):
    totals = {}
    for profile in ("roads","include_tracks"):
        records = [r[profile] for r in pairs]
        mapped = [r for r in pairs if r[profile]["status"]=="mapped"]
        totals[profile] = dict(status=dict(Counter(a["status"] for a in records)),
            ford_sensitive=sum(bool(a.get("ford_sensitive")) for a in records),
            distinct_connected_pairs=len({tuple(sorted((r["origin"],r["destination"]))) for r in mapped}),
            mapped_cross_region=sum(r["cross_region"] for r in mapped),
            both_gaps_under_250m=sum(max(r[profile]["origin_gap_km"],r[profile]["destination_gap_km"])<=.25
                                     for r in mapped),
            mapped_with_area_pin=sum(r["area"] for r in mapped),
            mapped_with_unknown_surface=sum(r[profile]["km_by_tag"]["surface_unlisted"]>0 for r in mapped))
        for r in pairs:
            a = r[profile]
            if a["status"]=="mapped":
                if (a["network_km"]+a["origin_gap_km"]+a["destination_gap_km"]+1e-6 < r["direct_km"]
                        or abs(sum(a["km_by_tag"][k] for k in ("surface_unlisted","paved","other_surface"))
                               -a["network_km"])>1e-6):
                    raise ValueError("Inconsistent road lengths")
    return totals


def run(folder, roster):
    camps = panel(read_sites(roster))
    pairs = comparisons(camps)
    states = {}
    for code in STATES:
        path,receipt = verify(folder,code)
        net = load(path,receipt)
        matched = [examine(net,code,camps,pairs,t) for t in (False,True)]
        states[code] = dict(source=receipt,audit=net.audit,road_pins=matched[0],with_track_pins=matched[1])
        print(code,dict(net.audit),"Matched without and with tracks",*matched,flush=True)
        del net
    return dict(study="road-coverage-v1",utc=datetime.now(timezone.utc).isoformat(),
                states=states,osm_version=version("osmium"),sites=len(camps),pairs=pairs,
                roster_sha256=sha256(roster.read_bytes()).hexdigest(),
                code_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),summary=summarize(pairs))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path,help="Private folder from road_sources.py")
    args = parser.parse_args()
    report = args.snapshot/"road-study-v1.json"
    if report.exists():
        parser.error("A report exists. Keep it and use a separate copy of the input files for a replay.")
    result = run(args.snapshot,ROOT.parent/"sites"/"campsites.csv")
    print(result["sites"],"camps",len(result["pairs"]),"directed comparisons",result["summary"])
    with report.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2)
