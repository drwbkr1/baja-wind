"""Compile reviewed, local resupply and dive layers. Never fetch data during atlas refresh."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / "data"
SCALE = 100000


def validate(data, layer):
    """Keep normal atlas builds dependency-free. Coordinates are longitude, latitude."""
    def point(p):
        x, y = p
        return (type(x) is int and type(y) is int and -118.7*SCALE <= x <= -109.1*SCALE
                and 22.7*SCALE <= y <= 32.85*SCALE)

    def label(value):
        return isinstance(value, str) and value.isprintable() and value.strip() == value and 0 < len(value) <= 110

    if (not isinstance(data, dict) or data["scale"] != SCALE or not label(data["edition"])
            or not isinstance(data["items"], list) or not data["items"]):
        raise ValueError("Invalid place layer")
    used = set()
    for item in data["items"]:
        if not label(item["name"]) or not point(item["point"]):
            raise ValueError("Invalid place")
        if layer == "resupply":
            key = item["code"]
            if not re.fullmatch(r"0[23]\d{7}", key) or not item["polygons"]:
                raise ValueError("Missing locality")
            for poly in item["polygons"]:
                if not poly:
                    raise ValueError("Empty polygon")
                for ring in poly:
                    if (len(ring) < 4 or ring[0] != ring[-1] or not all(map(point, ring))
                            or len(set(map(tuple, ring))) < 3):
                        raise ValueError("Invalid locality ring")
        elif layer == "diving":
            if not label(item["area"]):
                raise ValueError("Missing dive area")
            key = (item["area"].casefold(), item["name"].casefold())
        else:
            raise ValueError("Unknown place layer")
        if key in used:
            raise ValueError("Duplicate place")
        used.add(key)


def quantize(p):
    return [round(a*SCALE) for a in p]


def reviewed(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def resupply(folder):
    import shapely
    from shapely.geometry import shape

    areas = {}
    for state in ("02", "03"):
        document = json.loads((folder/f"loc{state}.json").read_bytes())
        if (document["totalReg"] != len(document["features"]) or
                document["metadatos"]["Fuente_informacion_vectorial"] !=
                "INEGI. Marco Geoestadístico, diciembre de 2025"):
            raise ValueError("Check INEGI snapshot and edition")
        for feature in document["features"]:
            code = feature["properties"]["cvegeo"]
            if not code.startswith(state) or code in areas:
                raise ValueError("Unexpected INEGI locality key")
            areas[code] = feature
    entries = []
    for row in reviewed(folder/"resupply.csv"):
        code = row["cvegeo"]
        f = areas[code]
        if not row["evidence"].strip() or f["geometry"]["crs"]["properties"]["name"] != "EPSG:6365":
            raise ValueError("Missing supply evidence or unrecognized coordinates")
        geom = shape(f["geometry"])
        if geom.geom_type not in ("Polygon", "MultiPolygon") or geom.is_empty:
            raise ValueError("Expected locality polygons")
        # Simplify to about 12 m and retain separate parts and interior rings.
        geom = shapely.set_precision(shapely.simplify(shapely.make_valid(geom), .00012,
                                                     preserve_topology=True), 1/SCALE)
        parts = [p for p in shapely.get_parts(geom) if p.geom_type == "Polygon"]
        if not parts or not geom.is_valid:
            raise ValueError("Invalid simplified geometry for "+code)
        polygons = [[[quantize(xy) for xy in ring.coords] for ring in (p.exterior, *p.interiors)]
                    for p in parts]
        anchor = max(parts, key=lambda p: p.area).representative_point()
        entries.append(dict(name=row["label"] or f["properties"]["nom_loc"], code=code,
                            polygons=polygons, point=quantize(anchor.coords[0])))
    return dict(edition="INEGI · December 2025", scale=SCALE, items=entries)


def diving(folder):
    entries = []
    for row in reviewed(folder/"dive-centers.csv"):
        if not row["source"].strip():
            raise ValueError("Missing dive location source")
        entries.append(dict(name=row["name"], area=row["area"],
                            point=quantize([float(row["lon"]), float(row["lat"])])))
    return dict(edition="December 2026", scale=SCALE, items=entries)


def build(layer, source, target):
    from atlas_map import encode
    from outlook import atomic_write
    data = {"resupply": resupply, "diving": diving}[layer](source)
    validate(data, layer)
    payload = encode(dict(data=data, sha256=sha256(encode(data)).hexdigest()))
    atomic_write(target/f"atlas-{layer}.json", payload)
    print(layer, len(data["items"]), "places,", len(payload), "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layer", choices=("resupply", "diving", "both"), default="both", nargs="?")
    args = parser.parse_args()
    for name in (("resupply", "diving") if args.layer == "both" else (args.layer,)):
        build(name, ROOT/"places", ROOT/"sites")
