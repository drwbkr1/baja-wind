"""Offline geography check. Keep all real lead records and results in the private atlas."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

from atlas_map import encode
from collect import require
from evaluate import distance
from exposure import project
import map_leads
from outlook import atomic_write, cached_issue, digest
import shore_pair
import upwind_layer as wind

FILE = "atlas-lead-area.json"
DESIGN = "b248f3830c0db4dd385e4e8804092ebdf76d5cc3dac62c5e186609af06ac23e1"
HERE = Path(__file__).resolve().parent
ROOT = map_leads.ROOT.parent/"experiments"/"lead-area-v1"


def signature(groups):
    return dict(version=1,groups=digest(encode(groups)),globalSource=wind.source.COAST_SHA,
                localSources=shore_pair.SOURCES)


def groups_of(layers):
    return [p for p in layers.get("leads",[]) if p["kind"]=="camp_group"]


def validate(layer,groups):
    require(layer["inputs"]==signature(groups),"Changed area or shoreline inputs")
    checks = layer["checks"]
    require(isinstance(checks,list) and len(checks)==len(groups),"Missing area checks")
    for item in checks:
        require(set(item)=={"globalLand","localLand","landCount","near","far"} and
                type(item["globalLand"]) is bool and
                (type(item["localLand"]) is bool or item["localLand"] is None),"Invalid map side")
        n = item["landCount"]
        require(type(n) is int and 0<=n<=33 and (item["localLand"] is not None or n==0) and
                (n>0 or not (item["localLand"] and item["globalLand"])),"Invalid land samples")
        for name in ("near","far"):
            dirs = item[name]
            require(isinstance(dirs,list) and all(type(k) is int and 0<=k<16 for k in dirs)
                    and dirs==sorted(set(dirs)) and (n>=2 or not dirs),"Invalid bearings")
    return checks


def attach(layers,folder):
    groups = groups_of(layers)
    path = folder/FILE
    if not groups or not path.exists():
        return
    try:
        record = json.loads(path.read_bytes())
        data = record["data"]
        require(digest(encode(data))==record["sha256"],"Changed area check")
        layers["leadShore"] = validate(data,groups)
    except (OSError,TypeError,ValueError,KeyError,RecursionError,OverflowError):
        print("Skipping unmatched shoreline checks for camp leads.",file=sys.stderr)


def center(group):
    x,y = group["point"]
    return y,x


def samples(group):
    c = center(group)
    yield c
    for scale in (.5,1):
        km = group["radius_km"]*scale
        for k in range(16):
            p = project(*c,k*22.5,km*1000)
            require(abs(distance(p,c)-km)<1e-7,"Check sampling distance")
            yield p


def contrasts(profiles,steps):
    """The same two land positions must supply the two extremes in both maps."""
    require(steps in (4,40),"Use 1 or 10 km")
    n = steps*3
    result = []
    for k in range(16):
        low = high = False
        for pair in profiles:
            a,b = [sum(map(int,p["rays"][k][:steps])) for p in pair]
            low |= 4*max(a,b)<=n
            high |= 4*min(a,b)>=3*n
        if low and high:
            result.append(k)
    return result


def measure(group,global_land,tree):
    import shapely as sh
    c = center(group)
    local_land = shore_pair.local_land(tree,c,12+group["radius_km"])
    raw = []
    for y,x in samples(group):
        a = bool(sh.intersects_xy(global_land,x,y))
        b = None if local_land is None else bool(sh.intersects_xy(local_land,x,y))
        pair = None
        if a and b:
            pair = [wind.profile(land,(y,x)) for land in (global_land,local_land)]
            require(all(profile["land"] for profile in pair),"Unmatched land position")
        raw.append(dict(point=[y,x],globalLand=a,localLand=b,profiles=pair))

    def summarize(entries):
        profiles = [r["profiles"] for r in entries if r["profiles"]]
        return dict(landCount=len(profiles),near=contrasts(profiles,4),far=contrasts(profiles,40))

    item = dict(globalLand=raw[0]["globalLand"],localLand=raw[0]["localLand"],**summarize(raw))
    return item,dict(half=summarize(raw[:17]),samples=raw)


def inside(group,rows):
    return [dict(id=s["id"],km=d,fee=s["fee_status"],review=s["review"],precision=s["precision"])
            for s in rows if (d:=distance(center(group),(s["lat"],s["lon"])))<=group["radius_km"]]


def coverage(groups,rows,forecast):
    matches = [inside(g,rows) for g in groups]
    eligible = [s for s in rows if s["kind"] in ("campground","dispersed") and s["review"]=="check_local"]
    beaches = [s for s in eligible if s.get("shore")=="beach" and s["fee_status"] in ("free_reported","free_verified")]
    def point(s):
        return s["lat"],s["lon"]
    def cell(s):
        return point(forecast["data"][s["id"]])
    gaps = []
    for s in eligible:
        if any(cell(s)!=cell(t) and distance(point(s),point(t))<=100 for t in beaches):
            continue
        reach = []
        for i,g in enumerate(groups):
            km = distance(point(s),center(g))
            if km<=100+g["radius_km"]:
                reach.append(dict(group=i+1,km=km,centerInside=km<=100,listed=bool(matches[i])))
        gaps.append(dict(id=s["id"],areas=reach))
    return dict(matches=matches,eligible=len(eligible),gaps=gaps)


def queue(reach):
    """Prioritize evidence collection, counting each uncovered origin once per group."""
    hits = {}
    for gap in reach["gaps"]:
        for area in gap["areas"]:
            if not area["listed"]:
                hits.setdefault(area["group"],set()).add(gap["id"])
    return sorted(((k,len(v)) for k,v in hits.items()),key=lambda row:(-row[1],row[0]))


def run(folder,issue):
    import sites
    require(digest((HERE/"lead_area_design.md").read_text(encoding="utf8").encode())==DESIGN,"Check design")
    layers = {}
    map_leads.attach(layers,sites.ROOT)
    groups = groups_of(layers)
    require(groups,"No private camp areas")
    roster = sites.ROOT/"campsites.csv"
    rows = sites.read_sites(roster)
    forecast = cached_issue(sites.ROOT,rows,issue)
    reach = coverage(groups,rows,forecast)
    land,receipt = wind.coastline()
    require(receipt["sha256"]==wind.source.COAST_SHA,"Changed global shoreline")
    tree,sources = shore_pair.segments(folder)
    items,geometry = zip(*(measure(group,land,tree) for group in groups))
    layer = dict(inputs=signature(groups),checks=list(items))
    validate(layer,groups)
    record = dict(data=layer,sha256=digest(encode(layer)))
    files = ["lead_area.py","shore_pair.py","upwind_layer.py","exposure.py","approach.py",
             "evaluate.py","map_leads.py","outlook.py"]
    report = dict(design=DESIGN,atlas=record,globalMap=receipt,localMaps=sources,
                  code={k:digest((HERE/k).read_bytes()) for k in files},roster=digest(roster.read_bytes()),
                  leads=digest((sites.ROOT/map_leads.FILE).read_bytes()),forecast=digest(encode(forecast)),
                  init=forecast["init"],received=forecast["fetched"],coverage=reach,geometry=list(geometry))
    return record,report


def summary(report):
    items = report["atlas"]["data"]["checks"]
    reach = report["coverage"]
    matches,gaps = reach["matches"],reach["gaps"]
    count = lambda checks,k:sum(bool(row[k]) for row in checks)
    half = [r["half"] for r in report["geometry"]]
    return dict(groups=len(items),with_pin=sum(map(bool,matches)),pins=sum(map(len,matches)),
                origins=reach["eligible"],no_free_beach=len(gaps),reach=count(gaps,"areas"),
                center=sum(any(a["centerInside"] for a in g["areas"]) for g in gaps),
                unlisted=sum(any(not a["listed"] for a in g["areas"]) for g in gaps),
                missing=sum(s["localLand"] is None for s in items),
                both_water=sum(s["localLand"] is False and not s["globalLand"] for s in items),
                split=sum(s["localLand"] is not None and s["localLand"]!=s["globalLand"] for s in items),
                usable=sum(s["landCount"]>=2 for s in items),near=count(items,"near"),far=count(items,"far"),
                half_usable=sum(s["landCount"]>=2 for s in half),half_near=count(half,"near"),half_far=count(half,"far"))


def review(report,rows):
    """Write only under the private experiment directory, with lead numbers in import order."""
    names = {s["id"]:s["name"].replace("|","/") for s in rows}
    reach = report["coverage"]
    metrics = summary(report)
    items = report["atlas"]["data"]["checks"]
    label = lambda number:f"{number:02d}"
    def length(km):
        return f"{km*1000:.0f} m" if km<1 else f"{km:.1f} km"
    def map_side(q):
        return ("Unknown" if q["localLand"] is None else "Disagree" if q["globalLand"]!=q["localLand"]
                else "Land" if q["globalLand"] else "Water")
    bearings = "N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW".split()
    lines = [
        "# Private field review · Unverified camping areas", "",
        "Use **Layers → Camp leads → Find a place** in the matching atlas. Numbers follow the imported file order. "
        "Keep this review private. No area has been added to the scored camps.", "",
        "## Where to look for another free beach option", "",
        f"{metrics['no_free_beach']} of {metrics['origins']} starting camps lack another free beach listing within "
        f"100 km at a different forecast point. {metrics['reach']} of those searches touch a reported area. "
        f"{metrics['center']} contain an area center and {metrics['unlisted']} touch an area with no listed pin.", "",
        "### Evidence to collect first", "",
        "Check the areas with the most uncovered starts nearby. Ties follow the file order. The same start can "
        "appear in several rows. Verify the parking location, entrance, overnight van access, beach setting and "
        "fees independently. An existing listing may cover an area even when its pin lies outside the circle.", "",
        "| Lead | Starts in reach | Nearest listed pin to center | Center on both maps |",
        "|---|---:|---|---|"]
    for i,n in queue(reach):
        point = report["geometry"][i-1]["samples"][0]["point"]
        km,key = min((distance(point,(s["lat"],s["lon"])),s["id"]) for s in rows)
        lines.append(f"| {label(i)} | {n} | {names[key]} · {length(km)} | {map_side(items[i-1])} |")
    lines += ["","### Searches without another free beach forecast", "",
              "Distances run straight to the center. A blank search says nothing about places outside the files.", "",
              "| Starting camp | Areas without a listed pin | Areas containing a listed pin |",
              "|---|---|---|"]
    for g in reach["gaps"]:
        def cells(listed):
            return ", ".join(f"{label(a['group'])} ({length(a['km'])})" for a in
                             sorted(g["areas"],key=lambda a:a["km"]) if a["listed"]==listed) or "—"
        lines.append(f"| {names[g['id']]} | {cells(False)} | {cells(True)} |")
    lines += ["",f"Forecast grid reference · {report['init']} · Received {report['received']}. "
              "Only existing camps have forecast points.", "",
              "## Which areas need a closer look?", "",
              f"{metrics['with_pin']} of {len(items)} circles contain a listed pin. Fees and holds belong to that "
              "listing alone. A center on land can still be inaccessible.", "",
              "| Lead | Listed pin and status | Center on both maps | Land samples of 33 | Directions at 1 km | Directions at 10 km |",
              "|---|---|---|---:|---|---|"]
    for i,(q,links) in enumerate(zip(items,reach["matches"],strict=True),1):
        side = map_side(q)
        pins = ", ".join(names[s["id"]]+" · "+s["review"].replace("_"," ")+" · "+
                         s["fee"].replace("_"," ") for s in links) or "—"
        def directions(key):
            if q["landCount"]<2:
                return "Unavailable"
            return ", ".join(bearings[k] for k in q[key]) or "None"
        lines.append(f"| {label(i)} | {pins} | {side} | {q['landCount']} | {directions('near')} | {directions('far')} |")
    lines += ["","## How much does the radius matter?", "",
              "We used the center and two rings of test positions. Only points on land on both maps enter the "
              "comparison. Directions are where the wind comes from. Both maps must show mostly ocean upwind "
              "(at least 75%) at one test position and mostly land (at most 25% ocean) at another.", "",
              "| Sampling extent | Areas with two or more land positions | Contrast at 1 km | Contrast at 10 km |",
              "|---|---:|---:|---:|",
              f"| Full radius | {metrics['usable']} | {metrics['near']} | {metrics['far']} |",
              f"| Inner half only | {metrics['half_usable']} | {metrics['half_near']} | {metrics['half_far']} |","",
              "These are simulated positions. Confirm the actual parking spot before inferring exposure. The "
              "screen measures shoreline geometry alone. It cannot establish wind speed, road access or shelter.", "",
              "GSHHG 2.3.7 · Wessel and Smith · LGPL v3. "
              "[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · ODbL 1.0.", ""]
    return "\n".join(lines)


if __name__=="__main__":
    from stability import save
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot",type=Path)
    cli.add_argument("--issue",required=True,help="Cached initialization in UTC, YYYYMMDD_HH")
    cli.add_argument("--verify",action="store_true")
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    record,report = run(args.snapshot,datetime.strptime(args.issue,"%Y%m%d_%H"))
    path = map_leads.ROOT/FILE
    if args.verify:
        require(encode(record)==path.read_bytes(),"Changed private layer")
    if args.save:
        import sites
        ROOT.mkdir(parents=True,exist_ok=True)
        evidence = save(ROOT,report)
        roster = sites.ROOT/"campsites.csv"
        require(digest(roster.read_bytes())==report["roster"],"Roster changed")
        notes = review(report,sites.read_sites(roster)).encode("utf8")
        guide = evidence.with_suffix(".md")
        if guide.exists():
            require(guide.read_bytes()==notes,"Changed area review")
        else:
            with guide.open("xb") as out:
                out.write(notes)
        print("Private area report",evidence.name,guide.name)
        if not args.verify:
            atomic_write(path,encode(record))
    print(summary(report))
