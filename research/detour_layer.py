"""Optional offline road cautions. Only the builder needs the private graph sources."""
import argparse
from hashlib import sha256
import json
from math import floor
from pathlib import Path
import sys

from atlas_map import encode
import detour
from evaluate import distance
from outlook import atomic_write
from road_sources import ROOT, STATES, verify

FILE = "atlas-detours.json"
VERSION = "shortcut-screen-v1"


def fingerprint(sites):
    return sha256(encode(detour.identity(sites))).hexdigest()


def keys(sites):
    points = detour.identity(sites)
    return {(a, b) for a, x in points.items() for b, y in points.items()
            if a != b and x[0] == y[0] and distance(x[1:], y[1:]) <= 300}


def screen(network, pins, pairs):
    """Original directed screen. No tracks, no ford sensitivity, no gap filling."""
    snaps = {a: network.nearest(pin, False)[1] for a, pin in pins.items()}
    result = {}
    for a, start in snaps.items():
        if start is None:
            continue
        targets = {b: snaps[b] for origin, b in pairs if origin == a and snaps[b] not in (start, None)}
        lengths = {n: r["network_km"] for n, r in network.paths(start, targets.values(), False)}
        for b, end in targets.items():
            if end in lengths:
                result[a, b] = lengths[end]
    return result


def pack(sites, reports, shortcuts, screened):
    links = {}
    if shortcuts.keys() != keys(sites) or not screened.keys() <= shortcuts.keys():
        raise ValueError("Detour pair mismatch")
    for pair, (small, large) in shortcuts.items():
        strict = screened.get(pair)
        if strict is not None and (small is None or small > strict+detour.EPS):
            raise ValueError("Shortcut graph lost a screened connection")
        links["|".join(pair)] = [None if value is None else floor(value) for value in (large, strict)]
    return dict(version=VERSION, roster=fingerprint(sites), links=links,
                sources={k: v["sha256"] for k, v in reports.items()},
                dates={k: v["replication_utc"][:10] for k, v in reports.items()})


def validate(layer, sites, roads):
    if (layer["version"] != VERSION or layer["roster"] != fingerprint(sites)
            or layer["sources"] != roads["sources"] or layer["dates"] != roads["dates"]
            or set(layer["sources"]) != set(STATES)
            or any(not isinstance(s, str) or len(s) != 64 for s in layer["sources"].values())):
        raise ValueError("Road or camp snapshot mismatch")
    links = layer["links"]
    expected = keys(sites)
    if not isinstance(links, dict) or set(links) != {"|".join(pair) for pair in expected}:
        raise ValueError("Missing or extra detour comparisons")
    for a, b in expected:
        pair = links[a+"|"+b]
        if (not isinstance(pair, list) or len(pair) != 2
                or any(x is not None and (type(x) is not int or x < 0) for x in pair)):
            raise ValueError("Invalid detour values")
        large, strict = pair
        if large != links[b+"|"+a][0] or strict is not None and (large is None or large > strict):
            raise ValueError("Invalid detour relationship")
    return links


def attach(layers, folder, rows):
    """Leave the map and ordinary trip checks usable if this optional layer is absent."""
    path = folder/FILE
    if "roads" not in layers or not path.exists():
        return
    from road_study import panel
    try:
        info = json.loads(path.read_bytes())
        if sha256(encode(info["data"])).hexdigest() != info["sha256"]:
            raise ValueError("Detour file changed")
        layers["detours"] = validate(info["data"], panel(rows), layers["roads"])
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        print("Skipping inconsistent optional detour layer", file=sys.stderr)


def make(folder, atlas):
    import road_study as roads
    from atlas_map import read_layers
    from stability import save
    sites = roads.panel(roads.read_sites(atlas/"campsites.csv"))
    reports = {k: verify(folder, k)[1] for k in STATES}
    report = detour.build(folder, sites)
    shortcuts = detour.check(report, sites, reports)
    destination = ROOT.parent/"experiments"/"detours-v1"
    destination.mkdir(parents=True, exist_ok=True)
    print("Private shortcut snapshot", save(destination, report).name, flush=True)
    screened = {}
    for code in STATES:
        path, receipt = verify(folder, code)
        if receipt != reports[code]:
            raise ValueError("Road source changed during processing")
        pins = {a: roads.point(s) for a, s in sites.items() if s["state"] == code}
        screened.update(screen(roads.load(path, receipt), pins, shortcuts))
    layer = pack(sites, reports, shortcuts, screened)
    validate(layer, sites, read_layers(atlas)["roads"])
    atomic_write(atlas/FILE, encode(dict(data=layer, sha256=sha256(encode(layer)).hexdigest())))
    print(len(shortcuts), "directed pairs,", len(screened), "screened connections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    make(args.source, ROOT.parent/"sites")
