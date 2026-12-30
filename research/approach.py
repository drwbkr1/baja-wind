"""Build offline local maps and measure pin sensitivity. Never infer permission or a route."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from importlib.metadata import version
from itertools import pairwise
import json
from math import cos, floor, hypot, radians
from pathlib import Path
import sys

from atlas_map import CLASSES, encode
from outlook import atomic_write, weather_point
from road_sources import ROOT, STATES, verify, verify_header

HALF = 2000
METRES = 6371000*radians(1)
FILE = "atlas-approaches.json"
SCHEMA = "local-surfaces-v1"


def project(site, point):
    return ((point[1]-site["lon"])*METRES*cos(radians(site["lat"])), (point[0]-site["lat"])*METRES)


def unproject(site, x, y):
    return dict(lat=site["lat"]+y/METRES, lon=site["lon"]+x/(METRES*cos(radians(site["lat"]))))


def nearest(line):
    """Continuous segment projection before clipping, simplification or rounding."""
    best = None
    for i, ((x, y), (u, v)) in enumerate(pairwise(line)):
        dx, dy = u-x, v-y
        denom = dx*dx+dy*dy
        if not denom:
            continue
        t = max(0., min(1., -(dx*x+dy*y)/denom))
        a, b = x+t*dx, y+t*dy
        candidate = (hypot(a, b), i, a, b)
        if best is None or candidate < best:
            best = candidate
    return best


def classify(tags):
    from road_study import direction
    if tags.get("natural") == "coastline":
        return False, "shore"
    kind = tags.get("highway")
    region = kind in CLASSES and tags.get("area") != "yes" and tags.get("access") not in ("no", "private")
    if direction(tags) is None:
        return region, None
    if kind == "motorway" or kind.endswith("_link"):
        return region, "through"
    if kind == "track":
        return region, "track"
    return region, "main" if kind in CLASSES else "local"


def label(tags):
    # Show only broad road names or numbers. Never use individual address tags.
    value = tags.get("ref") or tags.get("name", "")
    return value if len(value) <= 52 and value.isprintable() else ""


def surface(tags, kind):
    from road_study import PAVED
    if kind in ("track", "shore"):
        return kind
    value = tags.get("surface")
    if value in PAVED:
        return "paved"
    if value in ("unpaved", "gravel", "fine_gravel", "compacted", "ground", "dirt", "earth", "pebblestone"):
        return "unpaved"
    return "unknown"


def pixels(points):
    """Integer metres east and south, relative to the private pin."""
    line = []
    for x, y in points:
        p = [round(x), round(-y)]
        if not line or line[-1] != p:
            line.append(p)
    return line


def water_faces(coast, box):
    """OSM land lies to the left. Keep full precision until display."""
    import shapely as sh
    if not coast:
        return []
    edges = set(e for line in coast for e in pairwise(line.coords))
    if any((v, u) in edges for u, v in edges):
        return []
    mesh = sh.union_all([box.boundary, *coast])
    faces, cuts, tails, errors = sh.polygonize_full(sh.get_parts(mesh))
    if any(not geom.is_empty for geom in (cuts, tails, errors)):
        return []
    wet = []
    for poly in sh.get_parts(faces):
        sides = set()
        for ring in [poly.exterior, *poly.interiors]:
            inside_right = (not ring.is_ccw) if ring == poly.exterior else ring.is_ccw
            for a, b in pairwise(ring.coords):
                if (a, b) in edges:
                    sides.add(inside_right)
                if (b, a) in edges:
                    sides.add(not inside_right)
        if len(sides) != 1:
            return []
        if True in sides:
            wet.append(poly)
    return wet


def water_polygons(coast, box):
    """Suppress fill on broken or conflicting shores."""
    wet = []
    for poly in water_faces(coast, box):
        for ring in [poly.exterior, *poly.interiors]:
            pts = pixels(ring.coords)
            if len(pts) >= 4:
                wet.append(pts)
    return wet


def tiles(folder, code, sites):
    import osmium
    import shapely as sh
    path, receipt = verify(folder, code)
    verify_header(path, receipt)
    box = sh.box(-HALF, -HALF, HALF, HALF)
    cells = defaultdict(set)
    for k, s in sites.items():
        i, j = floor(s["lat"]*10), floor(s["lon"]*10)
        for x in range(i-1, i+2):
            for y in range(j-1, j+2):
                cells[x, y].add(k)
    lines = {k: [] for k in sites}
    coast = defaultdict(list)
    matches = {k: {} for k in sites}
    counts = Counter()
    objects = osmium.FileProcessor(str(path)).with_locations().with_filter(
        osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.KeyFilter("highway", "natural"))
    for way in objects:
        if "highway" not in way.tags and way.tags.get("natural") != "coastline":
            continue
        tags = dict(way.tags)
        overview, kind = classify(tags)
        if not overview and not kind:
            continue
        if not all(p.location.valid() for p in way.nodes):
            counts["incomplete"] += 1
            continue
        points = [(p.lat, p.lon) for p in way.nodes]
        if len(points) < 2:
            continue
        lat, lon = zip(*points)
        south, north, west, east = min(lat), max(lat), min(lon), max(lon)
        # Include long segments crossing the window with both nodes outside.
        nearby = set()
        for i in range(floor(south*10), floor(north*10)+1):
            for j in range(floor(west*10), floor(east*10)+1):
                nearby.update(cells.get((i, j), ()))
        for k in sorted(nearby):
            s = sites[k]
            if not (south-.02 <= s["lat"] <= north+.02 and west-.025 <= s["lon"] <= east+.025):
                continue
            raw = [project(s, p) for p in points]
            hit = nearest(raw)
            if hit is None:
                continue
            dist, idx, x, y = hit
            if dist <= 1000:
                key = (dist, way.id, idx, x, y)
                for group, flag in (("overview", overview), ("road", kind in ("main", "local")),
                                    ("track", kind == "track")):
                    if flag and (group not in matches[k] or key < matches[k][group]):
                        matches[k][group] = key
            if kind is None or dist > HALF*2**.5:
                continue
            for part in sh.get_parts(sh.LineString(raw).intersection(box)):
                if part.geom_type != "LineString":
                    continue
                if kind == "shore":
                    coast[k].append(part)
                coords = pixels(part.simplify(1.5).coords)
                if len(coords) >= 2:
                    lines[k].append([surface(tags, kind), label(tags) if kind in ("through", "main", "local") else "", coords])
    results = {}
    for k, s in sites.items():
        wet = water_polygons(coast[k], box)
        if coast[k] and not wet:
            counts["outline_only"] += 1
        results[k] = dict(lines=lines[k], water=wet)
        match = matches[k].get("road")
        if match is not None:
            matches[k]["changed"] = weather_point(s) != weather_point(unproject(s, *match[-2:]))
    return receipt, results, matches, dict(counts)


def identity(rows):
    return sha256(encode({s["id"]: [s["state"], s["lat"], s["lon"]] for s in rows})).hexdigest()


def build(folder, rows):
    layer = dict(schema=SCHEMA, roster=identity(rows), maps={}, sources={}, dates={})
    fields = ("id", "state", "lat", "lon", "kind", "review", "precision", "shore", "fee_status", "forecast_point")
    report = dict(matches={}, audits={}, receipts={}, sites=[{k: s[k] for k in fields} for s in rows],
                  packages={k: version(k) for k in ("shapely", "osmium")},
                  code={n: sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                        for n in ("approach.py", "atlas_map.py", "road_study.py", "outlook.py")})
    for code in STATES:
        sites = {s["id"]: s for s in rows if s["state"] == code}
        receipt, maps, matches, audit = tiles(folder, code, sites)
        layer["sources"][code] = receipt["sha256"]
        layer["dates"][code] = receipt["replication_utc"][:10]
        layer["maps"].update(maps)
        report["receipts"][code] = receipt
        report["matches"].update(matches)
        report["audits"][code] = audit
    report["layer"] = sha256(encode(layer)).hexdigest()
    return layer, report


def checked(data, rows, roads):
    if (data["schema"] != SCHEMA or data["roster"] != identity(rows)
            or data["dates"] != roads["dates"] or data["sources"] != roads["sources"]
            or set(data["sources"]) != set(STATES) or set(data["maps"]) != {s["id"] for s in rows}):
        raise ValueError("Local maps differ from roads or roster")

    def valid(coords):
        return (isinstance(coords, list) and len(coords) >= 2 and
                all(type(x) is int and type(y) is int and max(abs(x), abs(y)) <= HALF for x, y in coords))

    for tile in data["maps"].values():
        if set(tile) != {"lines", "water"} or not all(isinstance(v, list) for v in tile.values()):
            raise ValueError("Wrong local map structure")
        for kind, name, points in tile["lines"]:
            if (kind not in ("paved", "unpaved", "unknown", "track", "shore") or not valid(points)
                    or not isinstance(name, str) or len(name) > 52 or name and not name.isprintable()):
                raise ValueError("Invalid road or shoreline")
        if not all(valid(c) and len(c) >= 4 and c[0] == c[-1] for c in tile["water"]):
            raise ValueError("Invalid water area")
    return data["maps"]


def attach(layers, folder, rows):
    f = folder/FILE
    if "roads" not in layers or not f.exists():
        return
    try:
        record = json.loads(f.read_bytes())
        if sha256(encode(record["data"])).hexdigest() != record["sha256"]:
            raise ValueError("Changed local maps")
        layers["approaches"] = checked(record["data"], rows, layers["roads"])
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError):
        print("Skipping incompatible local maps", file=sys.stderr)


def main():
    from atlas_map import read_layers
    from sites import read_sites
    from stability import save
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    atlas = ROOT.parent/"sites"
    rows = read_sites(atlas/"campsites.csv")
    layer, report = build(args.source, rows)
    checked(layer, rows, read_layers(atlas)["roads"])
    out = ROOT.parent/"experiments"/"approaches-v1"
    out.mkdir(parents=True, exist_ok=True)
    print("Private geometry checks", save(out, report).name)
    raw = encode(dict(data=layer, sha256=report["layer"]))
    atomic_write(atlas/FILE, raw)
    print(len(rows), "local maps", len(raw), "bytes", report["audits"])


if __name__ == "__main__":
    main()
