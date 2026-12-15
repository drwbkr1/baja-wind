"""Check local beach coverage on the same weekend across three private atlas snapshots."""
import argparse
from datetime import datetime, timedelta
import gzip
import hashlib
import json
from math import floor, isclose
from pathlib import Path
import subprocess

from collect import require
from drive_study import table
from evaluate import distance
import outlook
import sites

DESIGN = "31528cd5c5afd36b44eac8b4397913a883c614a4473f304fc7125acd13caf462"
SNAPSHOT = "9959162be4812049be825beb6dec1b6f6ff91071e856d18779112694e554f1d8"
RADII = (25, 50, 100, 150, 200, 300)
FIELDS = ("state", "coasts", "radius_km", "centers", "empty", "single", "shared_only",
          "multi_pin", "multi_point", "different_from_center", "requires_crossing",
          "expanded", "nearest_across", "expanded_single", "gain_1", "gain_2", "gain_3",
          "gain_all", "loss_1", "loss_2", "loss_3", "wider_gain_1", "wider_gain_2", "wider_gain_3",
          "new_gain_1", "new_gain_2", "new_gain_3", "new_across_1", "new_across_2", "new_across_3")


def inputs():
    spec = Path(__file__).with_name("nearby_design.md").read_text(encoding="utf-8")
    require(outlook.digest(spec.encode()) == DESIGN, "Comparison design changed")
    path = sites.DATA / "review" / "campsites-beach-20261215.csv"
    catalog_hash = hashlib.sha256(path.read_bytes()).digest()
    catalog = sites.read_sites(path)
    require(hashlib.sha256(path.read_bytes()).digest() == catalog_hash, "Roster changed while reading")
    coords = {s["id"]: outlook.weather_point(s) for s in catalog if s["forecast_point"] == "rounded"}
    points = sorted(set(coords.values()))
    require(len(points) == len(catalog) == 57, "Unexpected forecast roster")
    version = outlook.digest(json.dumps(points).encode())[:20]
    hashes = [catalog_hash]
    runs, cells = [], {}
    for i in range(3):
        init = datetime(2026, 12, 14, 12) + timedelta(hours=12*i)
        raw = (sites.ROOT / "forecasts" / f"{init:%Y%m%d_%H}_{version}.json.gz").read_bytes()
        hashes.append(hashlib.sha256(raw).digest())
        record = json.loads(gzip.decompress(raw))
        grids = outlook.decode(record, init, points)
        data = {k: grids[p] for k, p in coords.items()}
        for k, g in data.items():
            cell = g["lat"], g["lon"]
            require(cells.setdefault(k, cell) == cell, "Changed model point")
        runs.append(dict(init=record["init"], fetched=record["batches"][-1]["fetched"],
                         hours=outlook.HOURS, data=data))
    require(outlook.digest(b"".join(hashes)) == SNAPSHOT, "Unexpected review or receipts")
    return catalog, runs, cells


def ratings(run, centers):
    """Independent December offsets, km/h conversion, hourly scores and rounding."""
    result = {}
    for key, s in centers.items():
        g = run["data"][key]
        first = (17 if s["state"] == "BC" else 16)  # 09 local in UTC on these dates
        lead = int((datetime(2026, 12, 18, first) - datetime.fromisoformat(run["init"][:-1]))
                   / timedelta(hours=1))
        require(lead >= 0 and lead+55 < run["hours"], "Incomplete dates")
        scores = []
        for d in range(3):
            for h in range(8):
                i = lead + 24*d + h
                speed, gust = g["speed"][i]/1.609344, g["gust"][i]/1.609344
                scores.append(100 - min(75, max(0, speed-5)*5) - min(25, max(0, gust-15)))
        result[key] = dict(score=floor(sum(scores)/24+.5), hours=sum(x >= 80 for x in scores))
    return result


def classify(key, origin, beaches, cells, estimates, coast, radius):
    def location(s):
        return s["lat"], s["lon"]
    distances = {k: distance(location(origin), location(s)) for k, s in beaches.items()
                 if coast == "both" or origin["coast"] == s["coast"]}
    ids = [k for k, km in distances.items() if km <= radius]
    points = {cells[k] for k in ids}
    same = {cells[k] for k in ids if beaches[k]["coast"] == origin["coast"]}
    nearest, larger = None, None
    if len(points) < 2:
        new = [k for k, km in distances.items() if km <= max(RADII) and cells[k] not in points]
        if new:
            nearest = min(new, key=distances.get)
            larger = min(r for r in RADII if r >= distances[nearest])
    expanded = [k for k, km in distances.items() if larger and km <= larger]
    after = len({cells[k] for k in expanded})
    row = dict(empty=not points, single=len(points) == 1, shared_only=len(points) == 1 and len(ids) > 1,
               multi_pin=len(ids) > 1, multi_point=len(points) > 1, different_from_center=bool(points-{cells[key]}),
               requires_crossing=len(points) > 1 and len(same) < 2, expanded=bool(expanded),
               nearest_across=bool(nearest and beaches[nearest]["coast"] != origin["coast"]),
               expanded_single=after == 1)
    for i, (ratings_by_id, searches) in enumerate(estimates, 1):
        match = searches[key, coast, radius]
        require(match["camps"] == len(ids) and match["points"] == len(points), "Counts disagree")
        if nearest:
            offer = match["next"]
            require(offer["radius"] == larger and offer["points"] == after and
                    isclose(offer["km"], distances[nearest], abs_tol=1e-7) and
                    offer["coast"] == beaches[nearest]["coast"], "Wrong expansion")
        else:
            require("next" not in match, "Unexpected expansion")

        def hours_delta(group, search):
            best = min(group, key=lambda k: (-ratings_by_id[k]["score"], beaches[k]["precision"] != "site", k),
                       default=None)
            require(search["leader"] == best, "Ranking mismatch")
            if best is None:
                return 0
            return ratings_by_id[best]["hours"] - ratings_by_id[key]["hours"]

        delta = hours_delta(ids, match)
        wider = hours_delta(expanded, searches[key, coast, larger]) if larger else 0
        row[f"gain_{i}"] = delta >= 3
        row[f"loss_{i}"] = delta <= -3
        row[f"wider_gain_{i}"] = wider >= 3
        row[f"new_gain_{i}"] = wider >= 3 and delta < 3
        # Post hoc check of the actual expanded leader, which can differ from the nearest pin.
        row[f"new_across_{i}"] = (row[f"new_gain_{i}"] and
                                  beaches[searches[key, coast, larger]["leader"]]["coast"] != origin["coast"])
    row["gain_all"] = all(row[f"gain_{i}"] for i in range(1, 4))
    return row


def report():
    catalog, runs, cells = inputs()
    centers = {s["id"]: s for s in catalog if s["review"] == "check_local"
               and s["kind"] in ("dispersed", "campground")}
    beaches = {k: s for k, s in centers.items() if s["shore"] == "beach"
               and s["fee_status"] in ("free_reported", "free_verified")}
    require(len(centers) == 27 and len(beaches) == 14 and
            all(s["coast"] in ("Gulf", "Pacific") for s in centers.values()), "Unexpected center or beach")
    output = subprocess.run(["node", str(Path(__file__).with_suffix(".js"))], check=True, timeout=90,
                            input=json.dumps(dict(sites=catalog, runs=runs), allow_nan=False).encode(),
                            capture_output=True)
    estimates = []
    for run, frame in zip(runs, json.loads(output.stdout), strict=True):
        values = ratings(run, centers)
        require(frame["init"] == run["init"] and values == frame["ratings"], "Score or hour mismatch")
        searches = {(r["center"], r["coast"], r["radius"]): r for r in frame["rows"]}
        require(len(searches) == len(frame["rows"]) == 2*len(RADII)*len(centers), "Missing or duplicate search")
        estimates.append((values, searches))
    for state in ("BC", "BCS"):
        for coast in ("both", "same"):
            for radius in RADII:
                rows = [classify(k, s, beaches, cells, estimates, coast, radius)
                        for k, s in centers.items() if s["state"] == state]
                yield dict(state=state, coasts=coast, radius_km=radius, centers=len(rows),
                           **{field: sum(row[field] for row in rows) for field in FIELDS[4:]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Compare with published group counts")
    args = parser.parse_args()
    rows = table(report(), FIELDS)
    if args.verify:
        path = Path(__file__).with_name("summary") / "nearby.csv"
        require(rows == path.read_text(encoding="utf-8"), "Different nearby counts")
        print("Checked 81 camp forecasts, 972 searches and 24 aggregate rows")
    else:
        print(rows, end="")
