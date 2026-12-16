"""Replay private wind offers on INEGI's 2026 road network. Publish only group counts."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import floor
from pathlib import Path
import subprocess

import atlas_map
import beach_change as beach
from collect import require
import detour_layer
import offer_study as offers
from paired_errors import table
import rnc_network as rn
import rnc_source as source
import road_study
import sites
from stability import save

HERE = Path(__file__).resolve().parent
DESIGN = "64a79e10bd4da5f4766e708434aefae2cd69612c69d0352512db1db4d0ffb0aa"
LAYER = "1dfbf1dfcf62ead3ee7afbf3a7f6c5da563de08adeaca2cd7e68b17515823bc2"
ROADS = "2ec22d1180306a3805bbb9debc9f9b5caea2f52e85a4250d286d3de703043b33"


def layer(name,expected):
    raw = (beach.REVIEW/("after-atlas-"+name+".json")).read_bytes()
    record = json.loads(raw)
    require(sha256(raw).hexdigest()==expected and
            sha256(atlas_map.encode(record["data"])).hexdigest()==record["sha256"],"Changed OSM inputs")
    return record["data"]


def sample():
    require(sha256((HERE/"rnc_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Changed study design")
    roster,run = beach.verified_run("after",sites.ROOT)
    replay = subprocess.run(["node","offer_study.js"],cwd=HERE,check=True,stdout=subprocess.PIPE,
                            input=json.dumps(dict(sites=roster,run=run)).encode(),timeout=60)
    rows = json.loads(replay.stdout)
    offers.check(rows,roster,run)
    published = (HERE/"summary"/"offers.csv").read_text(encoding="utf8")
    require(table(list(offers.summarize(rows)))==published and len(rows)==630,"Changed offer replay")
    links = detour_layer.validate(layer("detours",LAYER),road_study.panel(roster),
                                  atlas_map.checked(layer("roads",ROADS),"roads"))
    cases = []
    for row in rows:
        if not row["watch"]:
            continue
        for side in ("wider","local"):
            a = row[side]
            if not a["wind"]:
                continue
            start,end = row["origin"],a["id"]
            limit = a["limit"]
            require(type(limit) is int and 15+limit*.05<=a["gain"]<15+(limit+1)*.05,
                    "Unexpected Daytime cutoff")
            loose,screened = links[start+"|"+end]
            cases.append(dict(start=start,end=end,side=side,limit=limit,km=a["km"],
                              first=row["start"],last=row["end"],loose=loose,screened=screened))
    pairs = {(r["start"],r["end"]) for r in cases}
    require(len(cases)==49 and len(pairs)==7, "Unexpected trip set")
    points = {s["id"]:(s["lat"],s["lon"]) for s in roster if any(s["id"] in p for p in pairs)}
    return cases,pairs,points


def classify(km,limit):
    return "missing" if km is None else "over" if floor(km)>limit else "within"


def compare(cases,records):
    index = {(r["start"],r["end"],r["radius"],r["mode"]):r for r in records}
    require(len(index)==len(records),"Duplicate map results")
    for r in cases:
        for radius in rn.RADII:
            row = dict(r,radius=radius)
            for mode in rn.MODES:
                result = index[r["start"],r["end"],radius,mode]
                m = result["metres"]
                if m is None:
                    require(result["state"] in ("endpoint","disconnected"),"Unknown missing reason")
                    row[mode] = result["state"]
                else:
                    require(result["state"]=="found" and m>=0,"Incorrect road state")
                    row[mode] = classify(m/1000,r["limit"])
            for mode in ("loose","screened"):
                row[mode] = classify(row[mode],r["limit"])
            yield row


def distinct(rows):
    return len({(r["start"],r["end"]) for r in rows})


def summarize(rows):
    for window in ("first_five","all_windows"):
        for side in ("wider","local","both"):
            for radius in reversed(rn.RADII):
                group = [r for r in rows if r["radius"]==radius and (side=="both" or r["side"]==side)
                         and (window=="all_windows" or (r["first"],r["last"])==(1,5))]
                swaps = [r for r in group if r["motor"]=="within" and r["local"]=="over"]
                lost = [r for r in group if r["motor"]=="within" and r["local"] in ("endpoint","disconnected")]
                result = dict(sample=window,offer=side,radius_km=radius,calls=len(group),pairs=distinct(group),
                              destinations=len({r["end"] for r in group}),
                              new_over=len(swaps),new_over_pairs=distinct(swaps),
                              lost=len(lost),lost_pairs=distinct(lost))
                for name in rn.MODES+("loose","screened"):
                    counts = Counter(r[name] for r in group)
                    states = ("endpoint","disconnected") if name in rn.MODES else ("missing",)
                    for state in ("within","over")+states:
                        result[name+"_"+state] = counts[state]
                yield result


def run(folder,validate=False):
    cases,pairs,pins = sample()
    with source.connect(source.prepare(folder)) as conn:
        graph = rn.build(conn,pins)
        rows = rn.measure(graph,pairs)
        audit = dict(graph.audit,junctions=len(graph.junctions),max_gap_m=graph.max_gap)
        del graph
        if validate:
            import rnc_verify
            rnc_verify.check(conn,pins,pairs,rows)
    counts = table(list(summarize(list(compare(cases,rows)))))
    return counts,dict(cases=cases,road=rows,design=DESIGN,source=source.ZIP_SHA,
                       package=source.GPKG_SHA,credit=source.CREDIT,audit=audit)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,default=source.ROOT)
    p.add_argument("--verify",action="store_true",help="Check against published counts")
    p.add_argument("--validate",action="store_true",help="Recalculate in reverse and check coverage")
    p.add_argument("--save",action="store_true",help="Save local evidence")
    args = p.parse_args()
    counts,report = run(args.folder,args.validate)
    if args.verify:
        require((HERE/"summary"/"rnc.csv").read_text(encoding="utf8")==counts,"Different road totals")
    if args.save:
        folder = sites.DATA/"experiments"/"rnc-v1"
        folder.mkdir(exist_ok=True)
        print("Private evidence",save(folder,report).name)
    print(counts,end="")
