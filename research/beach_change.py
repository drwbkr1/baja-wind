"""Compare two private, append-only atlas rosters on one IFS run. No network."""
import argparse
from collections import Counter
from datetime import datetime
import gzip
import json
from pathlib import Path
import subprocess

import approach
import atlas_map
from atlas_map import encode
from collect import require
from evaluate import distance
import outlook
from outlook import decode, digest, weather_point
from paired_errors import table
import sites

HERE = Path(__file__).resolve().parent
REVIEW = sites.DATA/"review"/"gulf-20261216"
INIT = datetime(2026,12,15,12)
HASHES = {
    "before": ("a211080bc3e951124fd80465ff140b126a885bb441fabc598b32c6c030ebbb8a",
               "c427d2799cb77be5efd5c0fa125b38562dbc0f29e7090e912351c7ecdc3e5e14"),
    "after": ("0d9180e85bfe7acc9aadac31a02c26716dc14db2f1132372af49c926e92a69a0",
              "0d500699795f96b7d2e24d1b990e929cb3225c3d81ebcad215dcb16b89382356")}
MAP_HASH = "8c55bbcd5cf79a84262bdbfc0c618859ce87df5e1031b85d4d5806d0dd67a810"
RADII = (25,50,100,150,200,300)


def verified_run(label, folder):
    return verified_pair(REVIEW/(label+".csv"), folder, HASHES[label])


def verified_pair(roster, folder, hashes):
    csv_hash, forecast_hash = hashes
    require(digest(roster.read_bytes())==csv_hash, "Roster changed")
    rows = sites.read_sites(roster)
    locations = {s["id"]:weather_point(s) for s in rows if s["forecast_point"]=="rounded"}
    points = sorted(set(locations.values()))
    require(len(rows)==len(locations)==len(points), "Missing or shared request coordinate")
    version = digest(json.dumps(points).encode())[:20]
    path = folder/"forecasts"/f"{INIT:%Y%m%d_%H}_{version}.json.gz"
    raw = path.read_bytes()
    require(digest(raw)==forecast_hash, "Changed forecast receipt")
    snapshot = json.loads(gzip.decompress(raw))
    grids = decode(snapshot, INIT, points)
    data = {key:grids[p] for key,p in locations.items()}
    return rows,dict(init=snapshot["init"],fetched=snapshot["batches"][-1]["fetched"],
                     hours=outlook.HOURS,data=data)


def read_snapshot(label, folder):
    rows,run = verified_run(label,folder)
    return rows,run["data"]


def eligible(s):
    return s["review"]=="check_local" and s["kind"] in ("campground","dispersed")


def beaches(rows, free):
    return [r for r in rows if eligible(r) and r["shore"]=="beach" and
            (not free or r["fee_status"] in ("free_reported","free_verified"))]


def compare(centers, candidates, cells, radius):
    result = []
    for s in centers:
        pins = [r for r in candidates if
                distance((s["lat"],s["lon"]), (r["lat"],r["lon"]))<=radius]
        points = {cells[r["id"]] for r in pins}
        own = cells[s["id"]]
        result.append(dict(pins=len(pins), cells=len(points),
                           other=bool(points-{own}), multiple=len(points)>=2))
    return result


def coverage(before, after, cells):
    # Keep the denominator fixed for the change. Also describe all current searches.
    for region in ("all","BC","BCS","BC_Gulf"):
        def included(s):
            return (region=="all" or s["state"]==region or
                    region=="BC_Gulf" and s["state"]=="BC" and s["coast"]=="Gulf")
        for free in (True,False):
            first,second = (beaches(g,free) for g in (before,after))
            for radius in RADII:
                previous = [s for s in before if eligible(s) and included(s)]
                old = compare(previous,first,cells,radius)
                current = compare(previous,second,cells,radius)
                all_now = compare([s for s in after if eligible(s) and included(s)],second,cells,radius)
                yield dict(region=region, fees="free" if free else "all", km=radius,
                           original_starts=len(old), other_before=sum(r["other"] for r in old),
                           other_after=sum(r["other"] for r in current),
                           multi_before=sum(r["multiple"] for r in old),
                           multi_after=sum(r["multiple"] for r in current),
                           more_points=sum(b["cells"]>a["cells"] for a,b in zip(old,current,strict=True)),
                           current_starts=len(all_now), current_other=sum(r["other"] for r in all_now),
                           current_multi=sum(r["multiple"] for r in all_now))


def road_group(lines):
    # Work in integer metres. Compare the squared cross product directly to
    # the squared distance threshold for projections inside the segment.
    track = False
    for kind,_,coords in lines:
        if kind=="shore":
            continue
        for (x,y),(u,v) in zip(coords,coords[1:]):
            dx,dy = u-x,v-y
            length = dx*dx+dy*dy
            if not length:
                continue
            dot = -(x*dx+y*dy)
            near = (x*x+y*y<=250**2 if dot<=0 else u*u+v*v<=250**2 if dot>=length
                    else (x*v-y*u)**2<=250**2*length)
            if near:
                if kind!="track":
                    return "road"
                track = True
    return "track" if track else "none"


def roads(rows):
    raw = (REVIEW/"after-atlas-approaches.json").read_bytes()
    require(digest(raw)==MAP_HASH, "Map snapshot changed")
    record = json.loads(raw)
    inputs = record["data"]
    require(digest(encode(inputs))==record["sha256"], "Corrupt layer")
    regional = json.loads((REVIEW/"after-atlas-roads.json").read_bytes())
    require(digest(encode(regional["data"]))==regional["sha256"], "Changed regional roads")
    tiles = approach.checked(inputs,rows,atlas_map.checked(regional["data"],"roads"))
    lines = [tiles[s["id"]]["lines"] for s in rows]
    script = """const m=require('./local-map.js');
      const rows=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
      process.stdout.write(JSON.stringify(rows.map(m.coverage)));"""
    js = subprocess.run(["node","-e",script],cwd=HERE,check=True,input=json.dumps(lines).encode(),
                        stdout=subprocess.PIPE,timeout=30)
    flags = [road_group(g) for g in lines]
    require(flags==json.loads(js.stdout), "Atlas and independent geometry disagree")
    for label,group in (("all",rows),("eligible",list(filter(eligible,rows))),
                        ("beach",beaches(rows,False)),("free_beach",beaches(rows,True))):
        totals = Counter(f for f,s in zip(flags,rows,strict=True) if s in group)
        yield dict(group=label,pins=len(group),road=totals["road"],track_only=totals["track"],
                   no_line=totals["none"])


def audit(before_folder=sites.ROOT, after_folder=sites.ROOT):
    before,first = read_snapshot("before",before_folder)
    after,second = read_snapshot("after",after_folder)
    require(len(before)==57 and len(after)==60 and after[:len(before)]==before,"Existing records changed")
    require(all(second[k]==v for k,v in first.items()), "Prior forecast changed")
    cells = {k:(v["lat"],v["lon"]) for k,v in second.items()}
    require(len(set(cells.values()))-len({cells[k] for k in first})==3, "New points overlap")
    return {"beach_change":list(coverage(before,after,cells)), "pin_roads":list(roads(after))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    for name,rows in audit().items():
        if args.verify:
            target = HERE/"summary"/(name+".csv")
            require(target.read_text(encoding="utf8")==table(rows),"Changed "+name+" totals")
        print(table([r for r in rows if r.get("km",100)==100]),end="")


if __name__=="__main__":
    main()
