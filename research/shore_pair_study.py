"""Map-source sensitivity on fixed pins, forecast points and autumn development cases."""
import argparse
from copy import deepcopy
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import sys

from atlas_map import encode, read_layers
from collect import require
import local_hours as base
from paired_errors import table
import repeat_study
import shore_pair as coast
import sites
from stability import save
import upwind_layer as wind
import upwind_study as prior

PLAN = "53c107fffab45abdc570da4b8ee400f0be4dbdd72950d507a686ab9f112607b0"
TABLES = ("sides","sectors","skill","travel")


def side_counts(entries,profiles):
    for role in ("pin","cell"):
        points = {tuple(e[role]["point"]):e[role]["land"] for e in entries.values()}
        pairs = [(land,profiles[pos]) for pos,land in points.items() if profiles[pos]]
        yield dict(role=role,total=len(points),paired=len(pairs),unknown=len(points)-len(pairs),
                   land_both=sum(a and b["land"] for a,b in pairs),
                   water_both=sum(not a and not b["land"] for a,b in pairs),
                   water_global_only=sum(not a and b["land"] for a,b in pairs),
                   water_local_only=sum(a and not b["land"] for a,b in pairs),
                   global_water_near_local=sum(not a and b["review"]=="near" for a,b in pairs),
                   global_water_local_land_over_50m=sum(not a and b["review"]=="land" for a,b in pairs))


def sector_counts(entries,profiles,steps):
    differences,changed,pins,points = [],[],set(),set()
    both,neither,local_only,global_only,opposite = 0,0,0,0,0
    for key,e in entries.items():
        pin,cell = (tuple(e[t]["point"]) for t in ("pin","cell"))
        a,b = profiles[pin],profiles[cell]
        if not a or not b:
            continue
        original = prior.flags(e["pin"],e["cell"],steps)
        other = prior.flags(a,b,steps)
        for i,(g,o) in enumerate(zip(original,other,strict=True)):
            if g!=o:
                changed.append((key,i))
                pins.add(key)
                points.add(cell)
            both += int(g==o and g!=0)
            neither += int(g==o==0)
            local_only += int(g==0 and o!=0)
            global_only += int(g!=0 and o==0)
            opposite += int(g*o<0)
        differences.extend(abs(x-y) for x,y in zip(wind.shares(e["pin"],steps),wind.shares(a,steps),strict=True))
    n = len(differences)
    require(n and n==both+neither+len(changed) and len(changed)==local_only+global_only+opposite,
            "Check paired directions")
    return dict(km=steps//4,sectors=len(entries)*16,paired=n,unknown=len(entries)*16-n,
                same_strong=both,neither=neither,global_only=global_only,local_only=local_only,
                reversed=opposite,changed=len(changed),pins_affected=len(pins),points_affected=len(points),
                mean_absolute_pp=100*sum(differences)/n,max_absolute_pp=100*max(differences))


def check_tiles(rows,profiles):
    """Even-odd fill test against the actual private local map, independent of the new polygons."""
    layers = read_layers(sites.ROOT)
    coast.approach.attach(layers,sites.ROOT,rows)
    require(layers["roads"]["sources"]==coast.SOURCES,"Unexpected local map receipts")
    checked = 0
    for s in rows:
        item = profiles[wind.position(s)]
        wet = layers["approaches"][s["id"]]["water"]
        if not wet or not item or item["distance"] is None or item["distance"]<=2:
            continue
        crossings = sum((a>0)!=(b>0) and x-a*(y-x)/(b-a)>0 for ring in wet
                        for (x,a),(y,b) in zip(ring,ring[1:]))
        require(bool(crossings%2)!=item["land"],"Shoreline differs from the rendered fill")
        checked += 1
    return checked


def transects(tree,profile,km):
    """Check sample counts directly against oriented segments, without closing any rings."""
    import numpy as np
    import shapely as sh
    from exposure import project
    point = profile["point"]
    mask = coast.local_land(tree,point,km)
    require(mask is not None,"No matching reference polygon")
    ids = tree.query(coast.extent(point,16))
    if not len(ids):
        return 0
    x,y,u,v = sh.get_coordinates(tree.geometries.take(ids)).reshape(-1,4).T
    dx,dy = u-x,v-y
    checked = 0
    for i,ray in enumerate(profile["rays"]):
        # For each probe, look along its latitude, then longitude if necessary.
        # Use the first intersection, never a presumed land or ocean endpoint.
        lat,lon = np.array([project(*point,22.5*i+off,d) for d in range(250,10001,250)
                            for off in (-7.5,0,7.5)]).T[:,:,None]
        side = dx*(lat-y)-dy*(lon-x)
        wet = np.full(len(lat),-1)
        for axis,lo,hi,div in ((lat,y,v,dy),(lon,x,u,dx)):
            hits = (lo>axis)!=(hi>axis)
            distances = np.abs(np.divide(side,div,out=np.full(side.shape,np.inf),where=hits))
            rows = np.flatnonzero((wet<0)&hits.any(axis=1))
            wet[rows] = side[rows,distances.argmin(axis=1)[rows]]<0
        reference = ~sh.intersects_xy(mask,lon[:,0],lat[:,0])
        known = wet>=0
        require(np.array_equal(reference[known],wet[known]),"Direct shoreline sample disagrees")
        for n,group in zip(ray,wet.reshape(-1,3),strict=True):
            if (group<0).any():
                continue
            require(int(n)==sum(group),"Directional shoreline check disagrees")
            checked += 3
    return checked


def models(tree,land,km):
    test,train,fits,pairs,receipts,manifest,tz = base.prepare()
    stations,diffs = prior.contrasts(land)
    paired,local = {},{}
    for k,e in stations.items():
        p,c = (coast.local_profile(tree,tuple(e[t]["point"]),km) for t in ("station","cell"))
        paired[k] = dict(station=p,cell=c)
        if p and c:
            local[k] = [a-b for a,b in zip(wind.shares(p),wind.shares(c),strict=True)]
    probes = {k:{role:transects(tree,p,km) if p else None for role,p in group.items()} for k,group in paired.items()}
    if len(local)!=len(stations):
        return dict(stations=paired,probes=probes,missing=sorted(set(stations)-set(local)),skill=[],travel=[])
    predictions,models,digests = {},{},{}
    for source,delta in (("global",diffs),("local",local)):
        sample,training,fit = deepcopy((test,train,fits))
        prior.augment(training,sample,fit,delta)
        models[source] = fit
        predictions[source] = sample
        serial = [dict(r,init=r["init"].isoformat(),valid=r["valid"].isoformat()) for r in sample]
        digests[source] = sha256(encode(serial)).hexdigest()
    # The evaluation readings are first joined here, after both maps' predictions are fixed.
    rows = base.observed(predictions["global"],receipts)
    # observed() groups by station, while prediction order starts with issue.
    def key(r):
        return r["station"],r["init"],r["valid"]
    by_hour = {key(r):r for r in predictions["local"]}
    require(len(rows)==len(by_hour)==len(predictions["local"])==len(set(map(key,rows))),"Duplicate hour")
    for r in rows:
        alt = by_hour[key(r)]
        require(all(r[f]==alt[f] for f in ("angle","speed")),"Changed hour")
        for label in ("prob","omit"):
            require(all(r[label][m]==alt[label][m] for m in base.METHODS),"Changed baseline")
            r[label]["local_contrast"] = alt[label]["contrast"]
    cases = list(base.travel_cases(rows,pairs,(*prior.MODELS,"local_contrast")))
    require(len(cases)==120,"Missing travel cases")
    for k,v in prior.summarize(rows,cases).items():
        require((base.HERE/"summary"/f"upwind_{k}.csv").read_text(encoding="utf8")==table(v),
                "Earlier results changed")
    skill,travel = summarize(rows,cases)
    return dict(stations=paired,probes=probes,global_stations=stations,missing=[],inputs=receipts,extension=manifest,
                node_tz=tz,prediction_digests=digests,models=models,skill=skill,travel=travel,
                cases=[dict(c,init=c["init"].isoformat()) for c in cases])


def summarize(rows,cases):
    skill,travel = [],[]
    for region in ("all","north","south"):
        hours = [r for r in rows if region=="all" or r["sector"]==region]
        for label in (("prob",) if region=="south" else ("prob","omit")):
            meta = dict(region=region,donors="all" if label=="prob" else "omit_cabo_pulmo")
            for method in ("raw","speed","direction","contrast","local_contrast"):
                skill.append(dict(**meta,method=method,**base.hourly(hours,label,method)))
                for setup in base.SETUPS:
                    group = [c for c in cases if c["setup"]==setup and (region=="all" or c["sector"]==region)]
                    changed = sum((c[label][method]>=5-1e-10)!=(c[label]["contrast"]>=5-1e-10) for c in group)
                    travel.append(dict(**meta,setup=setup,method=method,changed_from_global=changed,
                                       **base.trips(group,label,method)))
    return skill,travel


def run(folder,km=12):
    for name,digest in (("shore_pair_design",PLAN),("upwind_design",prior.PLAN)):
        require(sha256((base.HERE/f"{name}.md").read_text(encoding="utf8").encode()).hexdigest()==digest,
                "Check study design")
    source,archive = repeat_study.inputs()
    land,receipt = wind.coastline()
    tree,road = coast.segments(folder)
    global_layer = wind.compile_layer(source["sites"],source["runs"][-1],land)
    entries = wind.validate(global_layer)
    require(len(entries)==62,"Incomplete frozen atlas")
    layer,profiles = coast.compile_layer(global_layer,land,tree,km)
    coast.validate(layer)
    count = check_tiles(source["sites"],profiles)
    code = ("shore_pair.py","shore_pair_study.py","approach.py","upwind_layer.py","upwind_study.py",
            "local_hours.py","exposure.py","shore_check.py","road_sources.py","repeat_study.py")
    return dict(plan=PLAN,source=receipt,road=road,archive=archive,window_km=km,fill_checks=count,
                packages={m:version(m) for m in ("numpy","shapely","pyshp","osmium")},
                code={k:base.sha(base.HERE/k) for k in code},layer_digest=sha256(encode(layer)).hexdigest(),
                profiles=[dict(point=list(pos),local=p) for pos,p in profiles.items()],
                sides=list(side_counts(entries,profiles)),
                sectors=[sector_counts(entries,profiles,n) for n in (40,4,20)],**models(tree,land,km))


def coverage(report):
    return dict(window_km=report["window_km"],eligible_pairs=len(report["stations"])-len(report["missing"]),
                stations=sum(bool(s["station"]) for s in report["stations"].values()),
                station_cells=sum(bool(s["cell"]) for s in report["stations"].values()),
                samples_checked=sum(n or 0 for p in report["probes"].values() for n in p.values()),
                tile_checks=report["fill_checks"],model_scored=bool(report["skill"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--wide",action="store_true",help="Repeat with a wider clipping window")
    parser.add_argument("--csv",choices=TABLES)
    args = parser.parse_args()
    report = run(args.snapshot,16 if args.wide else 12)
    if args.save:
        coast.ROOT.mkdir(parents=True,exist_ok=True)
        print("Private report",save(coast.ROOT,report).name)
    if report["missing"]:
        print("Station test withheld, incomplete pairs",len(report["missing"]),file=sys.stderr)
    print(table([coverage(report)]),end="",file=sys.stderr)
    if args.verify:
        with (base.HERE/"summary"/"shore_pair_coverage.csv").open(encoding="utf8",newline="") as f:
            reference = [r for r in csv.DictReader(f) if r["window_km"]==str(report["window_km"])]
        require(len(reference)==1 and table(reference)==table([coverage(report)]),"Changed station coverage")
        for key in TABLES:
            if report["missing"] and key in ("skill","travel"):
                require(not report[key],"Unexpected score with incomplete map coverage")
                continue
            target = base.HERE/"summary"/f"shore_pair_{key}.csv"
            require(report[key] and target.read_text(encoding="utf8")==table(report[key]),"Changed "+key)
    if args.csv:
        if report[args.csv]:
            print(table(report[args.csv]),end="")
        return
    print("Local fills checked",report["fill_checks"])
    for k in TABLES:
        if report[k]:
            print(table([r for r in report[k] if r.get("region","all")=="all" and
                         r.get("donors","all")=="all" and r.get("setup",12)==12]),end="")


if __name__=="__main__":
    main()
