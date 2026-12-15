"""Screen private beach pins against oriented coastline segments, offline."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import pairwise
from math import cos, hypot, radians
from pathlib import Path

from road_sources import CREDIT, LICENSE, STATES, verify, verify_header
from sites import ROOT, read_sites

METRES = 111195  # per degree latitude, local spherical approximation
RANGE = 2000
BUFFER = 50


def segments(points):
    # Never join across a missing node in a clipped extract.
    for a, b in pairwise(points):
        if a and b and a != b:
            yield a, b


def coastline(path, receipt):
    import osmium
    verify_header(path, receipt)
    ways = osmium.FileProcessor(str(path)).with_locations().with_filter(
        osmium.filter.TagFilter(("natural", "coastline")))
    for way in ways:
        if way.is_way():
            yield from segments((n.lat, n.lon) if n.location.valid() else None for n in way.nodes)


def screen(lat, lon, lines):
    """Return a review flag and approximate metres. A vertex alone gives no reliable side."""
    scale = METRES * cos(radians(lat))
    dy, dx = RANGE / METRES, RANGE / scale
    nearest, sides = float("inf"), set()
    for (ay, ax), (by, bx) in lines:
        if (max(ay, by) < lat-dy or min(ay, by) > lat+dy or
                max(ax, bx) < lon-dx or min(ax, bx) > lon+dx):
            continue
        x, y = (ax-lon)*scale, (ay-lat)*METRES
        u, v = (bx-ax)*scale, (by-ay)*METRES
        if not (u or v):
            continue
        t = -(x*u+y*v)/(u*u+v*v)
        f = min(1, max(0, t))
        distance = hypot(x+f*u, y+f*v)
        if distance > RANGE or distance > nearest + 1e-6:
            continue
        if distance < nearest - 1e-6:
            sides.clear()
        nearest = min(distance, nearest)
        # OSM draws coastlines with land to the left of the directed way.
        sides.add("vertex" if not 0 < t < 1 else "land" if v*x-u*y > 0 else "water")
    if not sides:
        return "unmatched", None
    flag = "near" if nearest <= BUFFER else next(iter(sides)) if len(sides) == 1 else "ambiguous"
    return flag, round(nearest)


def audit(folder, roster, details=False):
    camps = [s for s in read_sites(roster) if s.get("shore") == "beach"]
    print(CREDIT, LICENSE)
    print("Roster SHA256", sha256(roster.read_bytes()).hexdigest())
    for code in STATES:
        path, receipt = verify(folder, code)
        lines = list(coastline(path, receipt))
        counts = Counter()
        for site in camps:
            if site["state"] != code:
                continue
            flag, metres = screen(site["lat"], site["lon"], lines)
            counts[flag] += 1
            if details:
                print(site["id"], site["precision"], site["review"], flag, metres)
        print(code, receipt["replication_utc"], len(lines), "segments", dict(counts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--roster", type=Path, default=ROOT/"campsites.csv")
    parser.add_argument("--details", action="store_true", help="Print private pin IDs and distances in metres")
    args = parser.parse_args()
    audit(args.snapshot, args.roster, args.details)
