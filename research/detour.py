"""Offline shortcut stress test. Never emit a path, speed or route suggestion."""
from collections import Counter, defaultdict
from hashlib import sha256
from heapq import heapify, heappop, heappush
from importlib.metadata import version
from math import floor, inf, isfinite
from pathlib import Path

from evaluate import distance
from road_sources import STATES, verify, verify_header

RADII = (1, 3)
EPS = 1e-8


class ShortcutGraph:
    """Let a hypothetical shortcut use every highway edge, even in reverse."""
    def __init__(self):
        self.edges = defaultdict(list)
        self.locations = {}
        self.bands = defaultdict(list)
        self.longest = 0
        self.audit = Counter()

    def add(self, nodes):
        for (a, x), (b, y) in zip(nodes, nodes[1:]):
            if a == b:
                continue
            length = distance(x, y)
            self.locations[a], self.locations[b] = x, y
            self.edges[a].append((b, length))
            self.edges[b].append((a, length))
            self.longest = max(length, self.longest)
            self.audit["segments"] += 1

    def index(self):
        self.bands.clear()
        for a, (lat, _) in self.locations.items():
            self.bands[floor(lat*10)].append(a)
        self.audit["nodes"] = len(self.locations)

    def endpoints(self, pin):
        # A touching segment must satisfy d(a,pin)+d(b,pin) <= length+2r.
        # Both endpoints are then free, even for a long segment or a near miss.
        ends = {r: set() for r in RADII}
        margin = (self.longest+max(RADII)+EPS)/110
        bottom, top = (floor((pin[0]+sign*margin)*10) for sign in (-1, 1))
        for band in range(bottom, top+1):
            for a in self.bands.get(band, ()):
                da = distance(self.locations[a], pin)
                if da > self.longest+max(RADII)+EPS:
                    continue
                for b, km in self.edges[a]:
                    if a >= b or da > km+max(RADII)+EPS:
                        continue
                    extra = da+distance(self.locations[b], pin)-km
                    for radius in RADII:
                        if extra <= 2*radius+EPS:
                            ends[radius].update((a, b))
        return ends

    def shortest(self, starts, targets):
        """Minimum length to any node of each target set. Unknown stays None."""
        waiting = defaultdict(set)
        result = dict.fromkeys(targets)
        for key, nodes in targets.items():
            for a in nodes:
                waiting[a].add(key)
        left = {key for key, nodes in targets.items() if nodes}
        costs = dict.fromkeys(starts, 0.)
        queue = [(0., a) for a in costs]
        heapify(queue)
        while queue and left:
            length, a = heappop(queue)
            if length != costs[a]:
                continue
            for key in waiting.get(a, ()):
                if key in left:
                    result[key] = length
                    left.remove(key)
            for b, km in self.edges[a]:
                alt = length+km
                if alt < costs.get(b, inf):
                    costs[b] = alt
                    heappush(queue, (alt, b))
        return result


def load(path, receipt):
    import osmium
    verify_header(path, receipt)
    graph = ShortcutGraph()
    ways = osmium.FileProcessor(str(path)).with_locations().with_filter(
        osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.KeyFilter("highway"))
    for way in ways:
        if not all(n.location.valid() for n in way.nodes):
            graph.audit["incomplete"] += 1
            continue
        graph.add([(n.ref, (n.lat, n.lon)) for n in way.nodes])
        graph.audit["complete"] += 1
    if not graph.edges:
        raise ValueError("Empty shortcut graph")
    graph.index()
    return graph


def pairs(graph, pins, radius=300):
    ends = {a: graph.endpoints(point) for a, point in pins.items()}
    results = []
    for a in sorted(pins):
        other = [b for b in sorted(pins) if a < b and distance(pins[a], pins[b]) <= radius]
        if not other:
            continue
        runs = [graph.shortest(ends[a][r], {b: ends[b][r] for b in other}) for r in RADII]
        for b in other:
            small, large = (run[b] for run in runs)
            if small is not None and (large is None or large > small+EPS):
                raise ValueError("Greater endpoint flexibility lost a shortcut")
            results.append([a, b, small, large])
    return results, {k: [len(v[r]) for r in RADII] for k, v in ends.items()}


def identity(sites):
    return {a: [s["state"], s["lat"], s["lon"]] for a, s in sites.items()}


def build(folder, sites):
    result = dict(pins=identity(sites), states={}, osmium=version("osmium"),
                  code={n: sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                        for n in ("detour.py", "road_sources.py", "evaluate.py")})
    for code in STATES:
        path, receipt = verify(folder, code)
        graph = load(path, receipt)
        pins = {a: (lat, lon) for a, (state, lat, lon) in result["pins"].items() if state == code}
        links, counts = pairs(graph, pins)
        result["states"][code] = dict(receipt=receipt, links=links, counts=counts, audit=graph.audit)
        del graph
    return result


def check(report, sites, sources):
    """Validate every expected pair and identity before joining to winds or UI."""
    pins = identity(sites)
    if set(report["states"]) != set(STATES) or report["pins"] != pins:
        raise ValueError("Different road endpoints")
    rows = {}
    for code, state in report["states"].items():
        if state["receipt"] != sources[code]:
            raise ValueError("Road extract changed")
        ids = sorted(k for k, row in pins.items() if row[0] == code)
        expected = {(a, b) for a in ids for b in ids if a < b and distance(pins[a][1:], pins[b][1:]) <= 300}
        if set(state["counts"]) != set(ids):
            raise ValueError("Missing highway endpoint counts")
        for small, large in state["counts"].values():
            if type(small) is not int or type(large) is not int or not 0 <= small <= large:
                raise ValueError("Invalid highway endpoints")
        for a, b, small, large in state["links"]:
            if (a, b) not in expected:
                raise ValueError("Wrong or repeated highway pair")
            expected.remove((a, b))
            for i, v in enumerate((small, large)):
                if v is not None and (type(v) not in (int, float) or not isfinite(v) or v < 0
                                      or not all(state["counts"][k][i] for k in (a, b))):
                    raise ValueError("Invalid shortcut length")
            if small is not None and (large is None or large > small+EPS):
                raise ValueError("Inconsistent shortcut lengths")
            rows[a, b] = rows[b, a] = (small, large)
        if expected:
            raise ValueError("Missing highway pair")
    return rows
