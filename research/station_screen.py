"""Coastal observation availability in the autumn archive. Never score forecasts."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime, timedelta
from functools import cache
import gzip
from hashlib import sha256
from importlib.metadata import version
from itertools import combinations
import io
import json
from math import cos, radians
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit

import acquire
from asof import observations
import collect
from collect import require
from evaluate import distance
import exposure
import exposure_sources as source
from prospective import digest, SECTORS

ROOT = source.ROOT.parent / "coastal-coverage-v1"
MAPS = source.ROOT / "sources"
START = datetime(2026, 10, 5)
END = START + timedelta(weeks=8)
CUTOFF = datetime(2026, 12, 15, 1)
OLD = frozenset(acquire.PILOT + ["SN_FELIPE_SEMAR"])
ROSTER = "f8f46050d34a652c2044c88dbc2a08aecbc7e1df487c71b9d1434d7c6cc3c675"
RECEIPTS = "2e54463828e7c4eadd661acd3d7a766334f52dea8f3f74bb88aed5e418c21365"
GEOGRAPHY = "84de5e1bb429dc1706450786bc9b1d1ccc60586780d61b04f7f075ac440b06e4"
TILES = ((22,-110), (23,-111), (23,-110), (24,-112), (24,-111), (25,-112),
         (26,-112), (27,-114), (27,-113), (28,-119), (28,-116), (29,-115),
         (30,-116), (30,-115), (31,-117), (31,-115), (32,-118), (32,-117), (32,-116))
CLOCK = [START + timedelta(days=d, hours=h) for d in range(56) for h in range(16,24)]


def inputs(db):
    panel = collect.roster(db)
    require(digest(panel)==ROSTER and list(panel)==sorted(panel), "Station panel changed")
    held = collect.holds(db)
    require("CABOS" in held, "Reassess the historical identity conflict before changing this screen")
    # Exclude the original held station and airport reports from the frozen inventory.
    receipts = db.execute("""SELECT key,url,fetched_utc,sha256 FROM raw
        WHERE fetched_utc<? AND key NOT LIKE 'obs/CABOS/%' AND key NOT LIKE 'obs/IEM/%'
        ORDER BY key""", (collect.stamp(CUTOFF),)).fetchall()
    require(digest(receipts)==RECEIPTS, "Unexpected receipt list or metadata")
    return panel, held, receipts


def payload(db, key, expected):
    packed, = db.execute("SELECT compressed FROM raw WHERE key=?", (key,)).fetchone()
    raw = gzip.decompress(packed)
    require(sha256(raw).hexdigest()==expected, "Changed archive payload "+key)
    return raw


def positions(db, panel, held, receipts):
    """Read only geographic fields from forecasts and cross-check the archived model points."""
    hashes = {k:h for k,_,_,h in receipts}
    heights = {}
    catalog = json.loads(payload(db,"panel",hashes["panel"]))
    for item in catalog:
        k = item["estacion_m"].strip()
        if k not in panel or k in held:
            continue
        meta = dict(lat=float(item["latitud"]),lon=float(item["longitud"]),name=item["nombre_estacion"],
                    state=item["estado"],agency=item["organismo"])
        require(panel[k]==meta and k not in heights, "Station metadata mismatch")
        heights[k] = float(item["altitud"])
    require(set(heights)==set(panel)-set(held)-set(acquire.AIRPORTS), "Incomplete station list")
    seen = set()
    for item in json.loads(payload(db,"airports",hashes["airports"]))["features"]:
        k = item["id"]
        if k in acquire.AIRPORTS and k not in held:
            require(k not in seen and item["geometry"]["coordinates"][:2]==[panel[k]["lon"],panel[k]["lat"]],
                    "Airport position mismatch")
            seen.add(k)
    require(seen==set(acquire.AIRPORTS)-set(held), "Incomplete airport catalog")
    cells = {}
    issues = [row for row in receipts if row[0].startswith("ifs/")]
    require(len(issues)==5, "Missing forecast grid")
    for key,url,when,h in issues:
        init = datetime.fromisoformat(key[4:])
        query = parse_qs(urlsplit(url).query)
        require(query["run"]==[init.isoformat(timespec="minutes")] and
                init <= datetime.fromisoformat(when) < CUTOFF, "Wrong forecast receipt time")
        body = json.loads(payload(db,key,h))
        indexed = {}
        for k,y,x,n in db.execute("""SELECT station,cell_lat,cell_lon,count(*) FROM forecast
                WHERE source_key=? AND init_utc=? GROUP BY station,cell_lat,cell_lon""", (key,key[4:])):
            require(n==168 and k not in indexed, "Missing or mixed model points")
            indexed[k] = (y,x)
        require(set(indexed)==set(panel), "Forecast stations differ")
        coords = zip(map(float,query["latitude"][0].split(",")),
                     map(float,query["longitude"][0].split(",")), strict=True)
        for i,(k,xy,point) in enumerate(zip(panel,coords,body,strict=True)):
            if k in held:
                continue
            require(xy==(panel[k]["lat"],panel[k]["lon"]) and point.get("location_id",0)==i,
                    "Station request order changed")
            loc = point["latitude"],point["longitude"]
            require(indexed[k]==loc==cells.setdefault(k,loc), "Changed forecast point")
    return heights, cells


def station_hours(db, panel, held, receipts, heights):
    # Reconstruct the pre-cutoff reports, including conflicting and repeated readings.
    with closing(sqlite3.connect(":memory:")) as labels:
        labels.executescript("""
            CREATE TABLE raw(key TEXT PRIMARY KEY, fetched_utc TEXT);
            CREATE TABLE observation(station TEXT,valid_utc TEXT,speed_kmh REAL,source_key TEXT);
            CREATE INDEX obs ON observation(station,valid_utc);
            CREATE TABLE station_holds(station TEXT PRIMARY KEY);
        """)
        lo,hi = map(collect.stamp, (START,END))
        for key,url,when,h in receipts:
            if not key.startswith("obs/"):
                continue
            _,k,_ = key.split("/")
            if k in held:
                continue
            require(k in heights and parse_qs(urlsplit(url).query)["nombre_estacion"]==[panel[k]["name"]],
                    "Unknown station report")
            raw = payload(db,key,h)
            header = next(csv.reader([raw.decode("utf-8-sig").splitlines()[7]]))
            require(header[0]=="Altitud" and float(header[1])==heights[k],"Elevation metadata changed")
            labels.execute("INSERT INTO raw VALUES (?,?)", (key,when))
            samples = collect.parse_sivea(raw,k,panel[k])
            labels.executemany("INSERT INTO observation VALUES (?,?,?,?)",
                ((k,t,v,key) for _,t,v,_,_ in samples if lo<=t<hi and t[14:16]=="00"))
        result = {}
        for k in heights:
            series = observations(labels,k,START,END,CUTOFF)
            result[k] = summarize([series[t] for t in CLOCK])
        return result


def summarize(samples):
    require(len(samples)==448, "Expected 56 days with eight hours each")
    values = [v for v,_ in samples]
    mask = [v is not None for v in values]
    flat = any(None not in values[i:i+24] and len(set(values[i:i+24]))==1 for i in range(0,425,8))
    return dict(mask=mask, hours=sum(mask), zeros=values.count(0), flat=flat,
                minimum=min(sum(mask[j:224:8]) for j in range(8)),
                reasons=dict(Counter(reason for _,reason in samples)))


def geography(panel, heights, fetch=False):
    import shapely
    from shapely.affinity import scale
    tiles, records = {}, []
    for y,x in TILES:
        url = source.tile_url(y,x)
        if fetch:
            source.acquire(MAPS,url,"surface")
        p = MAPS / url.split("/")[-1]
        records.append(source.verify(p,url,"surface"))
        tiles[y,x] = source.tile(p,y,x)
    if fetch:
        source.acquire(MAPS,source.COAST,"shore")
    path = MAPS / source.COAST.split("/")[-1]
    records.append(source.verify(path,source.COAST,"shore"))
    require(digest({m["url"]:m["sha256"] for m in records})==GEOGRAPHY,"Changed geographic inputs")
    land = exposure.coast(path)
    peninsula = max(shapely.get_parts(land),key=lambda p:p.area)
    anchors = set(SECTORS).intersection(heights)
    require(anchors and all(peninsula.covers(shapely.Point(panel[k]["lon"],panel[k]["lat"])) for k in anchors),
            "Check mainland mask against reference locations")
    data = {}
    for k,z in heights.items():
        y,x = panel[k]["lat"],panel[k]["lon"]
        p = shapely.Point(x,y)
        unit = 6371*radians(1)
        edges = scale(land.boundary,xfact=unit*cos(radians(y)),yfact=unit,origin=p)
        surface = exposure.height(tiles,y,x)
        zone = "peninsula" if peninsula.covers(p) else "island" if land.covers(p) else "offshore"
        data[k] = dict(zone=zone, shore_km=p.distance(edges), surface=surface, catalog=z)
    return data, records


def location_groups(xy,cells):
    """Conservatively join shared model points and near neighbours, including chains."""
    require(set(xy)==set(cells),"Unmapped station")
    group = {k:k for k in xy}
    for a,b in combinations(sorted(xy),2):
        if cells[a]==cells[b] or distance(xy[a],xy[b])<=10:
            keep,drop = sorted((group[a],group[b]))
            group = {k:(keep if label==drop else label) for k,label in group.items()}
    return group


def exclusions(time,geo,limit):
    flags = []
    if time["hours"]<.8*448 or time["minimum"]<20:
        flags.append("coverage")
    if time["flat"] or (time["hours"] and time["zeros"]>=.95*time["hours"]):
        flags.append("constant")
    if geo["zone"]!="peninsula":
        flags.append(geo["zone"])
    if geo["shore_km"]>limit:
        flags.append("inland")
    if not 0<=geo["catalog"]<=100:
        flags.append("elevation")
    if abs(geo["catalog"]-geo["surface"])>25:
        flags.append("mismatch")
    if geo["surface"]==0 and geo["shore_km"]<=.25:
        flags.append("water_edge")
    return flags


def coverage(a,b):
    """Return daily overlap and the qualifying windows in week, start-day order."""
    require(len(a)==len(b)==448,"Incomplete station timeline")
    common = [x and y for x,y in zip(a,b)]
    days = [sum(common[j:j+8]) for j in range(0,448,8)]
    windows = [min(days[j:j+3])>=6 for i in range(0,56,7) for j in (i,i+3)]
    return days,windows


def disjoint(edges):
    """Maximum number of comparisons using each geography group at most once."""
    graph = {}
    for a,b in edges:
        require(a!=b,"Pair within geographic group")
        graph.setdefault(a,set()).add(b)
        graph.setdefault(b,set()).add(a)

    @cache
    def best(left):
        if len(left)<2:
            return 0
        a = min(left)
        remaining = left-{a}
        use = [1+best(remaining-{b}) for b in graph[a]&remaining]
        return max([best(remaining),*use])
    return best(frozenset(graph))


def screen(panel,held,cells,timing,geo,limit):
    xy = {k:(v["lat"],v["lon"]) for k,v in panel.items() if k not in held}
    groups = location_groups(xy,cells)
    old = {groups[k] for k in OLD if k in groups}
    status = {}
    for k in sorted(panel):
        if k in held:
            flags = ["identity_hold"]
        elif panel[k]["agency"]=="IEM":
            flags = ["airport"]
        else:
            flags = exclusions(timing[k],geo[k],limit)
            if k not in SECTORS and groups[k] in old:
                flags.append("diagnostic" if k in OLD else "near_prior")
        state = flags[0] if flags else "reference" if k in SECTORS else "candidate"
        status[k] = dict(state=state,flags=flags,group=groups.get(k))
    eligible = [k for k,r in status.items() if not r["flags"]]
    pairs = []
    for a,b in combinations(eligible,2):
        km = distance(xy[a],xy[b])
        if groups[a]==groups[b] or km>200:
            continue
        days,windows = coverage(timing[a]["mask"],timing[b]["mask"])
        pairs.append(dict(a=a,b=b,km=km,new=int(a not in SECTORS)+int(b not in SECTORS),
                          common_by_day=days,windows=windows,n=sum(windows)))
    counts = []
    for radius in (100,200):
        for label,kinds in (("reference",[0]),("mixed",[1]),("both_new",[2]),("all",[0,1,2])):
            near = [p for p in pairs if p["km"]<=radius and p["new"] in kinds]
            repeated = [p for p in near if p["n"]>=12]
            edges = [(groups[p["a"]],groups[p["b"]]) for p in repeated]
            counts.append(dict(coast_km=limit,radius_km=radius,comparison=label,pairs=len(near),
                               windows=sum(p["n"] for p in near),recurring=len(repeated),disjoint=disjoint(edges)))
    return dict(stations=status,attrition=dict(Counter(r["state"] for r in status.values())),
                pairs=pairs,counts=counts)


def run(fetch=False):
    archive = collect.HOME/"wind.sqlite3"
    # Release the archive snapshot before any slow geography downloads.
    with closing(sqlite3.connect(archive.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        panel,held,receipts = inputs(db)
        heights,cells = positions(db,panel,held,receipts)
        timing = station_hours(db,panel,held,receipts,heights)
    geo,records = geography(panel,heights,fetch)
    with closing(sqlite3.connect(archive.as_uri()+"?mode=ro",uri=True)) as db:
        require(held==collect.holds(db),"Location holds changed during screen")
    code = ("station_screen","asof","collect","quality","exposure","exposure_sources",
            "acquire","prospective","evaluate")
    return dict(scope="Autumn coverage and December geography only",cutoff=collect.stamp(CUTOFF),
                receipts=receipts,geography=records,holds=held,cells=cells,timing=timing,siting=geo,
                code={k:source.sha(Path(__file__).with_name(k+".py")) for k in code},
                versions={k:version(k) for k in ("shapely","numpy","pillow","pyshp")},
                screens={str(k):screen(panel,held,cells,timing,geo,k) for k in (5,10,20)})


def csv_output(report,table):
    rows = []
    screens = report["screens"]
    if table=="stations":
        for k,s in sorted(screens["10"]["stations"].items()):
            hours = report["timing"].get(k,{})
            rows.append(dict(station=k,hours=hours.get("hours",""),min_days_per_hour=hours.get("minimum",""),
                             first_reason_or_role=s["state"],coast_5km=screens["5"]["stations"][k]["state"],
                             coast_20km=screens["20"]["stations"][k]["state"]))
    elif table=="pairs":
        for p in screens["10"]["pairs"]:
            rows.append(dict(station_a=p["a"],station_b=p["b"],new_endpoints=p["new"],
                             within_100km=int(p["km"]<=100),usable_windows=p["n"],possible_windows=16))
    elif table=="counts":
        rows = [r for limit in ("5","10","20") for r in screens[limit]["counts"]]
    else:
        raise ValueError("Unknown table")
    require(rows,"Empty table")
    out = io.StringIO()
    fields = (["coast_km","radius_km","comparison","pairs","windows","recurring","disjoint"]
              if table=="counts" else list(rows[0]))
    writer = csv.DictWriter(out,fieldnames=fields,lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def save(report):
    ROOT.mkdir(exist_ok=True,parents=True)
    raw = json.dumps(report,sort_keys=True,allow_nan=False).encode()
    path = ROOT/("screen-"+sha256(raw).hexdigest()[:20]+".json")
    if path.exists():
        require(path.read_bytes()==raw,"Changed station report")
    else:
        with path.open("xb") as f:
            f.write(raw)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="Fetch missing public geography files")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true",help="Retain private evidence and hourly availability")
    mode.add_argument("--csv",choices=("stations","pairs","counts"),help="Print one aggregate table")
    args = parser.parse_args()
    report = run(args.fetch)
    if args.csv:
        print(csv_output(report,args.csv),end="")
    else:
        print(report["scope"])
        for limit,s in report["screens"].items():
            print(limit,"km from shore",s["attrition"])
            print("Candidates",sorted(k for k,r in s["stations"].items() if r["state"]=="candidate"))
        print(csv_output(report,"counts"),end="")
        if args.save:
            print("Private report",save(report).name)


if __name__=="__main__":
    main()
