"""Recheck two fixed issues at the same three shared-point pairs and local hours."""
import argparse
from datetime import timedelta, timezone
from hashlib import sha256
import json
import subprocess

from atlas_map import encode
from collect import require
import pair_wind
from paired_errors import table
import peer
from stability import save

HERE = peer.HERE
SUMMARY = HERE/"summary"/"pair_pins.csv"
LATER = "e9a9755d64f2c7b38705ca5685096c491a8623fd2a33003ce718e94bd2c74eaa"
DIRECTIONS = "N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW".split()


def sample(profiles,sector,km):
    rays,counts = profiles
    n = 4 if km==1 else 40
    water = [sum(map(int,r[sector][:n])) for r in rays]
    side = peer.contrast(*water,3*n)
    osm = [r[sector] for r in counts] if km==10 else None
    if osm and peer.contrast(*osm,120)!=side:
        side = None
    return dict(from_sector=sector,side=side,water=water,osm=osm)


def detail(profiles,k,km):
    center = sample(profiles,k,km)
    turns = [sample(profiles,i,km) for i in ((k-1)%16,(k+1)%16)]
    return dict(**center,turns=[dict(from_sector=t["from_sector"],side=t["side"]) for t in turns])


def display(row,km):
    side = row[km]
    return dict(offset=row["day"],utc=row["utc"],hour=row["hour"],between=row["between"],km=km,
                side=side["side"],water=[n/(12*km) for n in side["water"]],
                osm=[n/120 for n in side["osm"]] if km==10 else None,
                turns=[{"from":DIRECTIONS[t["from_sector"]],"side":t["side"]} for t in side["turns"]],
                **{"from":DIRECTIONS[side["from_sector"]]})


def evaluate(keys,roster,fc,layers,issue):
    a,b = [fc["data"][k] for k in keys]
    require((a["lat"],a["lon"])==(b["lat"],b["lon"]),"Forecast points differ")
    states = {s["state"] for s in roster if s["id"] in keys}
    require(len(states)==1,"Check dates and time zones")
    midnight = peer.ISSUE+timedelta(days=1,hours={"BC":8,"BCS":7}[states.pop()])
    first = (midnight-issue)//timedelta(hours=1)
    for field in ("speed","direction","gust"):
        values = a[field][first:first+120]
        require(len(values)==120 and values==b[field][first:first+120] and None not in values,
                "Paired forecasts differ or have gaps")
    pins = [layers["upwind"][k]["pin"] for k in keys]
    other = [layers["upwindPair"][k] for k in keys]
    require(all(p["land"] for p in pins) and all(p["localLand"] for p in other),"Check land pins")
    profiles = [p["rays"] for p in pins],[p["pinCounts"] for p in other]
    sectors = [{km:detail(profiles,i,km) for km in (1,10)} for i in range(16)]
    hours = []
    for d in range(5):
        for h in range(9,17):
            lead = first+24*d+h
            stamp = (issue+timedelta(hours=lead)).replace(tzinfo=timezone.utc)
            row = dict(utc=int(stamp.timestamp())*1000,day=d+1,hour=h,between=peer.interpolated(lead))
            if a["speed"][lead]>0:
                i = int(((a["direction"][lead]+11.25)%360)//22.5)
                row.update(sectors[i])
            hours.append(row)
    return hours,sectors


def check(keys,hours,app):
    expected = [display(r,km) for r in hours for km in (1,10) if km in r and r[km]["side"]]
    profile = app.pop(tuple(keys))
    require(profile and profile["contrasts"]==expected,"Hourly pin views differ")
    used = [r for r in hours if 1 in r]
    require(profile["stats"]==dict(total=len(hours),used=len(used),between=sum(r["between"] for r in used),
            first=sum(bool(r[1]["side"]) for r in used),both=sum(bool(r[10]["side"]) for r in used),
            disagree=sum(r[10]["side"] is None for r in used)),"Different summary")


def holds(side):
    return bool(side["side"]) and all(t["side"]==side["side"] for t in side["turns"])


def aggregate(group,pairs,km):
    used = [r[km] for seq in pairs for r in seq if km in r]
    return dict(group=group,km=km,possible=sum(map(len,pairs)),used=len(used),
                strong=sum(bool(r["side"]) for r in used),holds=sum(map(holds,used)),
                disagree=sum(r["side"] is None for r in used))


def transitions(before,after,km):
    counts = dict(common=0,retained=0,new=0,lost=0,reversed=0,absent=0)
    for left,right in zip(before,after,strict=True):
        for a,b in zip(left,right,strict=True):
            require(a["utc"]==b["utc"],"Changed hour")
            if km not in a or km not in b:
                continue
            x,y = a[km]["side"],b[km]["side"]
            counts["common"] += 1
            if x and y:
                counts["retained" if x==y else "reversed"] += 1
            elif x or y:
                counts["lost" if x else "new"] += 1
            else:
                counts["absent"] += 1
    return counts


def run():
    pair_wind.check_design()
    original = peer.run()
    for name,body in peer.artifacts(original).items():
        require(body==(HERE/"summary"/name).read_text(encoding="utf8"),"Prior comparison changed")
    pairs = [p["keys"] for p in original["pairs"] if p["exact"] and p["land"]]
    require(len(pairs)==3,"Shared point coverage changed")
    roster = peer.sites.read_sites(peer.sites.ROOT/"campsites.csv")
    cases = {}
    for hour,fingerprint in [(0,peer.INPUTS),(12,LATER)]:
        issue = peer.ISSUE+timedelta(hours=hour)
        fc = peer.cached_issue(peer.sites.ROOT,roster,issue)
        layers = {}
        peer.upwind_layer.attach(layers,peer.sites.ROOT,roster,fc)
        peer.shore_pair.attach(layers,peer.sites.ROOT,roster)
        require(sha256(encode([fc,roster,layers["upwind"],layers["upwindPair"]])).hexdigest()==fingerprint,
                "Changed forecast, roster or coastline")
        raw = subprocess.check_output(["node","check_peers.js","--hours"],cwd=HERE,timeout=60,
                                      input=encode(dict(roster=roster,forecast=fc,layers=layers)))
        output = json.loads(raw)
        app = {tuple(r["keys"]):r["profile"] for r in output}
        require(len(output)==len(app)==6,"Different app pairs")
        rows,angles,points = [],[],[]
        for keys in pairs:
            for order in (keys,keys[::-1]):
                hours,sectors = evaluate(order,roster,fc,layers,issue)
                check(order,hours,app)
                if order==keys:
                    rows.append(hours)
                    angles.append(sectors)
                    p = fc["data"][keys[0]]
                    points.append((p["lat"],p["lon"]))
        require(not app,"Unmatched app results")
        if hour==0:
            first_points = points
            directions = angles
        else:
            require(points==first_points and angles==directions,"Point or geometry changed")
        cases[f"{hour:02d} UTC"] = rows
    counts = []
    for km in (1,10):
        changes = transitions(*cases.values(),km)
        for group,records in [*cases.items(),("sectors",directions)]:
            shifts = changes if group=="12 UTC" else dict.fromkeys(changes)
            counts.append(dict(**aggregate(group,records,km),**shifts))
    names = ("pair_pins.py","peer.py","check_peers.js","wind.js","shore_pair.py","upwind_layer.py")
    # Convert integer distance keys before saving alongside the hour metadata.
    return dict(design=pair_wind.DESIGN,earlier=peer.INPUTS,later=LATER,pairs=pairs,counts=counts,
                code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names},
                cases=json.loads(json.dumps(cases)),directions=directions)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = run()
    text = table(result["counts"])
    if args.verify or args.save and SUMMARY.exists():
        require(text==SUMMARY.read_text(encoding="utf8"),"Changed pin results")
    if args.save:
        if not SUMMARY.exists():
            with SUMMARY.open("x",encoding="utf8",newline="") as out:
                out.write(text)
        pair_wind.ROOT.mkdir(parents=True,exist_ok=True)
        save(pair_wind.ROOT,result)
    print(text,end="")
