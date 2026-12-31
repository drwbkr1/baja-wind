"""Where could two local measurements test the same five-day move?"""
import argparse
from contextlib import closing
from datetime import datetime, timedelta
from functools import cache
from itertools import product
import sqlite3

import meter_networks as meter
from meter_networks import collect, screen
import road_gaps as road
from road_gaps import HERE, digest, require, save, table
from gain_hours import offset, stamp, HOUR, distance
import station_context
import upwind_layer as shore

ROOT = road.ROOT.parent/"drive-stations-v1"
DESIGN = "c40b0824e93e88f5e9b16bc1b741f74e8c23e2e821e799dd98d4553c73de2048"
PRIOR = "cfeecc16b3fbc73fddc57b09daa4ee717b41ee5096d5161d58c75ceba736d16e"
FORECASTS = "af79fc49a3982e9eeb39492e7f3a99dc7087abc713161ad63eb6403f7e8cd1a0"
CHECKED = datetime(2026,12,31,21)
RADII = (10,25,50,None)
CLOCKS = ("within_five","exact","any_exact")
FIELD = "4a5d5d8e9a44182614fdbabc1f48cbb5b1e5547bbb40d39e9fcad7035d4a9302"
TABLES = ("moves","distance","timing","field")
DAY = timedelta(days=1)


def opportunities(zones,first):
    """Common daytime starts, on each of five local dates."""
    require(len(zones)==2 and set(zones)<={7,8},"Expected December offsets")
    for d in range(5):
        yield [first+d*DAY+h*HOUR for h in range(9+max(zones),17+min(zones))]


def coincide(a,b,marks):
    x,y = (meter.nearest(minutes,mark)[0] for minutes,mark in zip((a,b),marks,strict=True))
    matched = x is not None and y is not None
    return (matched and abs(x-y)<=5, matched and x==y,
            any(a[t]==b[t]=="usable" for t in a.keys() & b.keys()))


def blocks(zones,ids,networks,index):
    require(len(ids)==2 and ids[0]!=ids[1],"Need two different instruments")
    marks = [meter.PRESET[networks[k]] for k in ids]
    rows = []
    for week in range(3):
        days = list(opportunities(zones,meter.START+week*7*DAY))
        results = [[coincide(*(index.get((k,t),{}) for k in ids),marks) for t in day] for day in days]
        row = dict(week=week,possible=sum(map(len,days)))
        for j,label in enumerate(CLOCKS):
            counts = [sum(flag[j] for flag in day) for day in results]
            row[label] = dict(hours=sum(counts),days=counts,passes=min(counts)>=6)
        rows.append(row)
    return rows


def evidence(issues):
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        panel,held,receipts = screen.inputs(db)
        _,cells = screen.positions(db,panel,held,receipts)
        networks = meter.networks(panel)
        require(set(networks)<=set(cells) and len(cells)==33,"Review station holds")
        manifest = db.execute("""SELECT key,url,fetched_utc,sha256,info FROM raw
                WHERE key LIKE 'ifs/%' AND fetched_utc<? ORDER BY key""",(collect.stamp(CHECKED),)).fetchall()
        require(meter.digest(manifest)==FORECASTS,"Different station forecast receipts")
        for issue in sorted(issues):
            points = station_context.points(db,panel,issue,CHECKED)
            require(all(points.get(k)==list(xy) for k,xy in cells.items()),
                    "Missing or changed station point. Separate unresolved comparisons.")
        targets = list(meter.targets(panel,networks))
        clock = meter.check_clock(targets)
        slots = {t for z in (7,8) for week in range(3)
                 for day in opportunities((z,z),meter.START+week*7*DAY) for t in day}
        require(len(slots)==135 and max(slots)+HOUR<=meter.CUTOFF and
                slots=={r["utc"] for r in targets},"Calendar outside frozen study")
        # Use camp hours even when the reference is across the state line.
        rows = [dict(station=k,utc=t) for k,t in product(networks,sorted(slots))]
        index,files = meter.load_reports(db,panel,networks,rows)
    xy = {k:shore.position(panel[k]) for k in sorted(cells)}
    return xy,cells,networks,index,dict(clock=clock,forecast=FORECASTS,roster=screen.ROSTER,
                                        catalog=screen.RECEIPTS,observations=meter.digest(files))


def assignments(ranks,groups,radius):
    """Nearest in each ordered list, then any two references in distinct groups."""
    def valid(a,b):
        return groups[a["key"]]!=groups[b["key"]]
    a,b = [[s for s in side if radius is None or s["km"]<=radius] for side in ranks]
    paired = bool(a and b and valid(a[0],b[0]))
    return dict(ends=int(bool(a))+int(bool(b)),paired=paired,
                aligned=paired and a[0]["aligned"] and b[0]["aligned"],
                possible=any(valid(x,y) for x,y in product(a,b)),
                possible_aligned=any(x["aligned"] and y["aligned"] and valid(x,y) for x,y in product(a,b)))


def geography(sites,grids,keys,xy,cells,groups):
    ranks = [sorted((dict(key=k,km=distance(shore.position(s),xy[k]),aligned=cells[k]==grid)
                     for k in keys),key=lambda r:(r["km"],r["key"]))
             for s,grid in zip(sites,grids,strict=True)]
    return dict(nearest=[side[0] for side in ranks],
                coverage=[assignments(ranks,groups,r) for r in RADII])


def exposure(pin,station,bearings):
    result = []
    for i in bearings:
        if i is None:
            result.append(None)
            continue
        a,b = (sum(map(int,p["rays"][i])) for p in (pin,station))
        result.append(min(a,b)<=30 and max(a,b)>=90)
    require(len(result)==40,"Need five daytime windows")
    return dict(missing=result.count(None),opposed=result.count(True))


def directions(site,f,first):
    start = first+offset(site)
    base = (start-stamp(f["init"]))//HOUR
    require(stamp(f["fetched"])<start and 0<=base<=f["hours"]-120,"Invalid opening")
    grid = f["data"][site["id"]]
    result = []
    for i in range(base,base+120,24):
        for j in range(i+9,i+17):
            angle = grid["direction"][j]
            result.append(None if not grid["speed"][j] or angle is None else shore.exposure.sector(angle))
    return result


def key(row):
    return row["pair"],row["scope"],row["index"],row["wait"]


def proposals():
    old = road.wind.sw.original(road.ROOT,PRIOR)
    replay = road.run()
    for field in old.keys()-{"code"}:
        require(replay[field]==old[field],"Changed road study")
    earlier = road.wind.sw.original(road.wind.ROOT,road.PRIOR)
    source,manifest = road.wind.atlas.inputs()
    require(manifest==earlier["files"],"Changed forecast sample")
    base = [r for r in old["rows"] if r["example"]=="forecast"]
    split = {key(r):r["result"] for r in old["rows"] if r["example"]=="split"}
    require(len(set(map(key,base)))==len(base)==181,"Unexpected or repeated proposal")
    rows = []
    for r,m in zip(base,earlier["moves"],strict=True):
        require(key(r)==(m["origin"]+"|"+m["target"],m["scope"],m["index"],m["wait"]),
                "Different opening proposal")
        failure = road.wind.direct(m["profiles"]["split"])!="pass_direct"
        require(failure==(key(r) not in split),"Missing changed-wind test")
        group = ("other" if r["result"]!="within" else "wind" if failure else
                 "distance" if split[key(r)]!="within" else "retained")
        rows.append(dict(**r,group=group,dates=m["dates"]))
    return rows,source


def summaries(rows):
    moves,coverage,timing = [],[],[]
    samples = {"fit":{"wind","distance","retained"},"sensitive":{"wind","distance"},
               "retained":{"retained"},"other":{"other"}}
    for sample,labels in samples.items():
        selected = [r for r in rows if r["group"] in labels]
        routes = {r["pair"]:r for r in selected}
        pairs = [tuple(pair.split("|")) for pair in routes]
        for inventory in ("catalog","timed"):
            unique = [r[inventory] for r in routes.values()]
            ends = [e for r in selected for e in r[inventory]["exposure"]]
            def flagged(n):
                return len({r["pair"] for r in selected if
                            any(e["opposed"]>=n for e in r[inventory]["exposure"])})
            base = dict(sample=sample,inventory=inventory,routes=len(routes))
            moves.append(dict(**base,proposals=len(selected),
                windows=len({(r["pair"],r["index"],tuple(r["dates"])) for r in selected}),
                issues=len({r["index"] for r in selected}),unordered=len({tuple(sorted(p)) for p in pairs}),
                pins=len(set().union(*pairs)),area_routes=sum(r["area"] for r in routes.values()),
                area_pins=len({k for r in selected for k in r["areas"]}),
                separate_grids=sum(r["distinct"] for r in routes.values()),
                stations=len({s["key"] for x in unique for s in x["nearest"]}),
                single_station=sum(x["nearest"][0]["key"]==x["nearest"][1]["key"] for x in unique),
                one_grid_match=sum(sum(s["aligned"] for s in x["nearest"])==1 for x in unique),
                two_grid_matches=sum(all(s["aligned"] for s in x["nearest"]) for x in unique),
                wind_losses=sum(r["group"]=="wind" for r in selected),
                road_losses=sum(r["group"]=="distance" for r in selected),
                before_cutoff=sum(r["before"] for r in selected),hours=40*len(ends),
                skipped=sum(e["missing"] for e in ends),opposed=sum(e["opposed"] for e in ends),
                flagged=flagged(1),repeated=flagged(8)))
            for i,radius in enumerate(RADII):
                tests = [x["coverage"][i] for x in unique]
                counts = [sum(x["ends"]==j for x in tests) for j in range(3)]
                alone = {pin for pair,x in zip(pairs,unique,strict=True) if x["coverage"][i]["ends"]==1
                         for pin,ref in zip(pair,x["nearest"],strict=True) if ref["km"]>radius}
                coverage.append(dict(**base,radius=radius or "any",neither=counts[0],one=counts[1],
                    missing_pins=len(alone),both=counts[2],
                    **{k:sum(x[k] for x in tests) for k in ("paired","aligned","possible","possible_aligned")}))
                if inventory!="timed":
                    continue
                kept = [x for x in unique if x["coverage"][i]["paired"]]
                windows = [b for x in kept for b in x["blocks"]]
                for method in CLOCKS:
                    timing.append(dict(sample=sample,radius=radius or "any",method=method,routes=len(kept),
                        references=len({tuple(sorted(s["key"] for s in x["nearest"])) for x in kept}),
                        blocks=len(windows),possible=sum(b["possible"] for b in windows),
                        coincident=sum(b[method]["hours"] for b in windows),
                        sufficient=sum(b[method]["passes"] for b in windows),
                        all_three=sum(all(b[method]["passes"] for b in x["blocks"]) for x in kept)))
    return dict(moves=moves,distance=coverage,timing=timing)


def single_clock(k,z,networks,index):
    mark = meter.PRESET[networks[k]]
    return [sum(meter.nearest(index.get((k,t),{}),mark)[0] is not None for t in day)
            for week in range(3) for day in opportunities((z,z),meter.START+week*7*DAY)]


def field_screen(rows,roster,networks,index):
    """Post hoc study of a single reference. Never create a synthetic partner."""
    require(digest((HERE/"drive_stations_field.md").read_text(encoding="utf8").encode())==FIELD,
            "Changed follow-up")
    unique = {}
    for r in rows:
        catalog = r["catalog"]
        if r["group"]=="other" or catalog["coverage"][0]["ends"]!=1:
            continue
        (side,ref), = [(j,x) for j,x in enumerate(catalog["nearest"]) if x["km"]<=10]
        k = ref["key"]
        zone = offset(roster[r["pair"].split("|")[side]])//HOUR
        daily = single_clock(k,zone,networks,index) if k in networks else []
        r["single"] = dict(side=side,station=k,aligned=ref["aligned"],daily=daily,
                           **catalog["exposure"][side])
        key = (r["pair"],r["index"],tuple(r["dates"]))
        item = {label:r[label] for label in ("group","pair","single","area")}
        require(unique.setdefault(key,item)==item,"Filter changes a fixed trip")
    keep = list(unique.values())
    result = []
    for step,passed in (("one_near",lambda x:True),
                        ("enrolled",lambda x:bool(x["single"]["daily"])),
                        ("six_daily",lambda x:min(x["single"]["daily"])>=6),
                        ("same_point",lambda x:x["single"]["aligned"]),
                        ("both_specific",lambda x:not x["area"])):
        keep = [x for x in keep if passed(x)]
        pairs = {x["pair"] for x in keep}
        references = [x["single"] for x in keep]
        # Describe the same-point subset *before* and after the daily filter.
        # Count each shared historical station calendar just once per step.
        same = [x for x in keep if x["single"]["aligned"]]
        panels = {x["station"]:x["daily"] for x in references if x["aligned"] and x["daily"]}
        days = [n for panel in panels.values() for n in panel]
        result.append(dict(step=step,routes=len(pairs),windows=len(keep),
            sensitive=sum(x["group"]!="retained" for x in keep),
            stations=len({ref["station"] for ref in references}),
            near_destination=len({x["pair"] for x in keep if x["single"]["side"]==1}),
            hours=40*len(keep),skipped=sum(x["missing"] for x in references),
            opposed=sum(x["opposed"] for x in references),
            matching_routes=len({x["pair"] for x in same}),
            matching_stations=len(panels),matching_hours=8*len(days),matching_reports=sum(days),
            matching_empty_days=days.count(0)))
    return result


def run():
    require(digest((HERE/"drive_stations_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Design changed")
    rows,source = proposals()
    roster = {s["id"]:s for s in source["sites"]}
    runs = source["runs"]
    xy,cells,networks,index,inputs = evidence({runs[r["index"]]["init"] for r in rows})
    groups = screen.location_groups(xy,cells)
    land,receipt = shore.coastline()
    profile = cache(lambda point:shore.profile(land,point))
    assigned,grid = {},{}
    for r in rows:
        f = runs[r["index"]]
        sites = [roster[k] for k in r["pair"].split("|")]
        zones = [offset(s)//HOUR for s in sites]
        r["areas"] = [s["id"] for s in sites if s["precision"]=="area"]
        require(bool(r["areas"])==r["area"],"Changed precision")
        grids = [shore.position(f["data"][s["id"]]) for s in sites]
        for s,p in zip(sites,grids,strict=True):
            require(grid.setdefault(s["id"],p)==p,"Stratify changing camp points")
        r["distinct"] = grids[0]!=grids[1]
        dates = [datetime.strptime(s,"%b %d, %Y") for s in r["dates"]]
        first = dates[0]
        require(dates==[first+d*DAY for d in range(5)],"Changed trip dates")
        r["before"] = first+5*DAY+max(zones)*HOUR<=meter.CUTOFF
        bearings = [directions(s,f,first) for s in sites]
        for inventory,keys in (("catalog",xy),("timed",networks)):
            result = geography(sites,grids,keys,xy,cells,groups)
            token = r["pair"],inventory
            require(assigned.setdefault(token,result["nearest"])==result["nearest"],"Changing reference")
            ids = [s["key"] for s in result["nearest"]]
            result["exposure"] = [exposure(profile(shore.position(s)),profile(xy[k]),b)
                                  for s,k,b in zip(sites,ids,bearings,strict=True)]
            if inventory=="timed" and result["coverage"][-1]["paired"]:
                result["blocks"] = blocks(zones,ids,networks,index)
            r[inventory] = result
    require(sum(r["group"]!="other" for r in rows)==139,"Different fit group")
    files = ("drive_stations.py","meter_networks.py","station_screen.py","collect.py","station_context.py",
             "upwind_layer.py","exposure.py","exposure_sources.py","evaluate.py","gain_hours.py",
             "repeat_study.py","setup_wind.py","airport_turns.py","prospective.py","outlook.py")
    code = {k:meter.sha(HERE/k) for k in files}
    dependencies = {**road.current_code(),**code,"road_gaps.py":meter.sha(HERE/"road_gaps.py")}
    field = field_screen(rows,roster,networks,index)
    return dict(prior=PRIOR,design=DESIGN,followup=FIELD,code=dependencies,inputs=inputs,
                shore=receipt,rows=rows,field=field,**summaries(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("drive_stations_"+k+".csv"):table(report[k]) for k in TABLES}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
    for k in TABLES:
        print(table([r for r in report[k] if r.get("sample","fit")=="fit"]),end="")


if __name__=="__main__":
    main()
