"""Build optional, local display layers. No routes, campsite inputs or network requests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from outlook import atomic_write

ROOT = Path(__file__).resolve().parents[1] / "data"
SCALE = 10000
CLASSES = {"motorway": 0, "trunk": 0, "primary": 1, "secondary": 2, "tertiary": 3}


def simplify(line, tolerance=3):
    """Reduce intermediate bends within tolerance (units of 0.0001°). Preserve way endpoints."""
    if len(line) < 3:
        return line
    keep = {0, len(line)-1}
    stack = [(0, len(line)-1)]
    while stack:
        first, last = stack.pop()
        x, y = line[first]
        dx, dy = line[last][0]-x, line[last][1]-y
        length = dx*dx+dy*dy
        maximum, split = tolerance*tolerance, None
        for i in range(first+1, last):
            u, v = line[i][0]-x, line[i][1]-y
            t = max(0, min(1, (u*dx+v*dy)/length)) if length else 0
            error = (u-t*dx)**2+(v-t*dy)**2
            if error > maximum:
                maximum, split = error, i
        if split is not None:
            keep.add(split)
            stack.extend(((first, split), (split, last)))
    return [line[i] for i in sorted(keep)]


def quantize(xy):
    return [round(a*SCALE) for a in xy]


def transport(folder):
    import osmium
    import road_sources
    layers = [[] for _ in range(4)]
    used, towns, dates, hashes = set(), {}, {}, {}
    for code in road_sources.STATES:
        path, receipt = road_sources.verify(folder, code)
        road_sources.verify_header(path, receipt)
        dates[code] = receipt["replication_utc"][:10]
        hashes[code] = receipt["sha256"]
        objects = osmium.FileProcessor(str(path)).with_locations().with_filter(
            osmium.filter.KeyFilter("highway", "place"))
        for obj in objects:
            if obj.is_node() and obj.tags.get("place") in ("city", "town") and obj.tags.get("name"):
                towns[obj.id] = [*quantize((obj.lon, obj.lat)), obj.tags["name"], obj.tags["place"]]
            if not obj.is_way() or obj.id in used:
                continue
            level = CLASSES.get(obj.tags.get("highway"))
            if level is None or obj.tags.get("area") == "yes" or obj.tags.get("access") in ("no", "private"):
                continue
            if len(obj.nodes) < 2 or not all(n.location.valid() for n in obj.nodes):
                continue
            line = simplify([quantize((n.lon, n.lat)) for n in obj.nodes])
            if len(set(map(tuple, line))) < 2:
                continue
            layers[level].append(line)
            used.add(obj.id)
    return dict(lines=layers, towns=list(towns.values()), dates=dates, sources=hashes,
                credit=road_sources.CREDIT)


def shore(folder):
    import exposure_sources as source
    import io
    import shapefile
    import shapely
    from shapely.geometry import shape
    from zipfile import ZipFile
    path = folder/source.COAST.split("/")[-1]
    info = source.verify(path, source.COAST, "shore")
    if info["sha256"] != source.COAST_SHA:
        raise ValueError("Unexpected shore file")
    # Pad the study extent for landscape screens. Keep the analysis mask independent.
    stem = "GSHHS_shp/f/GSHHS_f_L1"
    bounds = (-131, 15, -95, 42)
    with ZipFile(path) as archive:
        shp = io.BytesIO(archive.read(stem+".shp"))
        shx = io.BytesIO(archive.read(stem+".shx"))
    with shapefile.Reader(shp=shp, shx=shx) as reader:
        pieces = [shapely.clip_by_rect(shape(item.__geo_interface__), *bounds)
                  for item in reader.iterShapes(bbox=bounds)]
    land = shapely.union_all(pieces)
    if not shapely.is_valid(land):
        raise ValueError("Invalid land geometry")
    land = shapely.simplify(land, .00045, preserve_topology=True)
    rings = []
    for poly in shapely.get_parts(land):
        if poly.geom_type == "Polygon" and poly.area > 1e-6:
            rings.append([quantize(p) for p in poly.exterior.coords])
    return dict(rings=rings, source=source.COAST_SHA, credit=source.SOURCES["shore"])


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def checked(data, layer):
    west, south, east, north = (-131, 15, -95, 42) if layer == "shore" else (-121, 21, -106, 35)

    def line_ok(points):
        return len(points) >= 2 and all(type(x) is int and type(y) is int and west*SCALE <= x <= east*SCALE
                                        and south*SCALE <= y <= north*SCALE for x, y in points)
    if layer == "shore":
        if not data["rings"] or not all(line_ok(p) and len(p) >= 4 and p[0] == p[-1] for p in data["rings"]):
            raise ValueError("Incomplete coastline")
    elif layer == "roads":
        if (len(data["lines"]) != 4 or not all(group and all(map(line_ok, group)) for group in data["lines"])
                or not all(line_ok([(x, y)]*2) and isinstance(name, str) and kind in ("city", "town")
                           for x, y, name, kind in data["towns"]) or not isinstance(data["dates"], dict)
                or set(data["dates"]) != {"BC", "BCS"}):
            raise ValueError("Incomplete road lines")
    elif layer in ("resupply", "diving"):
        from places import validate
        validate(data, layer)
    else:
        raise ValueError("Unknown atlas layer")
    return data


def read_layers(folder):
    result = {}
    for key in ("roads", "shore", "resupply", "diving"):
        path = folder/("atlas-"+key+".json")
        if not path.exists():
            continue
        try:
            file = json.loads(path.read_bytes())
            data = file["data"]
            if file["sha256"] != sha256(encode(data)).hexdigest():
                raise ValueError("Changed map layer")
            result[key] = checked(data, key)
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            print("Skipping invalid optional atlas layer:", key, file=sys.stderr)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layer", choices=("roads", "shore"))
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    result = checked((transport if args.layer == "roads" else shore)(args.source), args.layer)
    content = encode(dict(data=result, sha256=sha256(encode(result)).hexdigest()))
    atomic_write(ROOT/"sites"/("atlas-"+args.layer+".json"), content)
    print(args.layer, len(content), "bytes", len(result.get("rings", [])), "polygons",
          [len(group) for group in result.get("lines", [])], "road counts")
