"""Private paired road and forecast trials. No travel observations or winter station data."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
from math import ceil, floor
import subprocess

from collect import require
import crossing_layer as layer
import drive_study as drive
from evaluate import distance
from outlook import digest
from paired_errors import table
import reach_study as reach
import repeat_study as repeat
import sites
from stability import save
from trip_trial import score, outcome

HERE = repeat.HERE
FOLDER = sites.DATA/"experiments"/"backup-v1"
PLAN = "3f8905b6e743a10cf8a5a49975c53e0e8add9b942758d91320e4715d4c18f2dd"
# Column order in the national snapshots is 1 km motor/local, then 3 km motor/local.
TESTS = ((1,12,"floor"),(0,12,"floor"),(3,12,"floor"),(2,12,"floor"),
         (1,15,"floor"),(1,12,"ceil"))


def design():
    require(digest((HERE/"backup_design.md").read_text(encoding="utf8").encode())==PLAN,"Changed design")


def autumn_maps():
    """Measure the historical pins independently. Never write into the live layer folder."""
    design()
    _,data = drive.inputs()
    rows = data["sites"]
    layers = {}
    for other,key in ((False,"crossings"),(True,"otherRoads")):
        with layer.source.connect(layer.source.prepare()) as conn:
            part = layer.compile_layer(rows,conn,other=other)
        layer.verify(rows,part,other=other)
        layers[key] = part
    reach.coverage({r["id"]:r for r in rows},layers["crossings"]["links"],layers["otherRoads"]["links"])
    FOLDER.mkdir(exist_ok=True,parents=True)
    path = save(FOLDER,dict(plan=PLAN,source=drive.SNAPSHOT,layers=layers))
    print("Verified historical roads",path.name,digest(path.read_bytes()))


HISTORICAL = "357b534d4124a575836f391b1dca63f80a4e513e208a4b0883b61b8cfc45915f"
MISSING = {"endpoint","disconnected"}
OUTCOMES = ("complete","partial","none","comparable","all_over","lead_fail","alternative",
            "rescue","unresolved","lead_unknown","both","saves_ten","shared")


def historical(rows):
    raw = (FOLDER/("replay-"+HISTORICAL[:20]+".json")).read_bytes()
    require(digest(raw)==HISTORICAL,"Changed autumn map file")
    info = json.loads(raw)
    require(info["source"]==drive.SNAPSHOT and info["plan"]==PLAN,"Historical map provenance")
    parts = info["layers"]
    layer.validate(parts["crossings"],rows)
    layer.validate(parts["otherRoads"],rows,other=True)
    return parts


def classify(choices,drives):
    """Compute one set of outcomes per opening. Never count a gap as a rejection."""
    require(len(drives)==len(choices) and len(drives)>1,"Need multiple drives")
    require(all(d["status"] in MISSING|{"distance","setup","pass"} for d in drives),"Unknown outcome")
    lead = drives[0]
    available = [i for i,d in enumerate(drives) if d["status"] not in MISSING]
    passing = [i for i in available if i and drives[i]["status"]=="pass"]
    i = min(passing,key=lambda j:drives[j]["km"],default=None)
    known = 0 in available
    result = dict(complete=len(available)==len(drives),partial=0<len(available)<len(drives),
                  none=not available,comparable=known and len(available)>1,
                  all_over=all(d["status"]=="distance" for d in drives),
                  lead_fail=known and lead["status"]!="pass", alternative=i is not None,
                  rescue=False,unresolved=False,lead_unknown=False,both=False,saves_ten=False,shared=False)
    result["unresolved"] = result["lead_fail"] and i is None and result["partial"]
    if i is not None:
        result.update(rescue=result["lead_fail"],lead_unknown=not known,both=lead["status"]=="pass",
                      shared=choices[i]["cell"]==choices[0]["cell"],
                      saves_ten=lead["status"]=="pass" and lead["km"]-drives[i]["km"]>=10 and
                      drives[i]["net"]>=lead["net"])
    return i,result


def check(rows,sites_by_id,runs,raw,autumn):
    """Rebuild choices from hourly km/h and check the later issue only on the frozen drive."""
    expected = {(i,k,s) for i,f in enumerate(runs) if f and (not autumn or i%2==0)
                for k in sites_by_id for s in (["free"] if autumn else ["beach","beach_all"])}
    cache = {}
    def available(i):
        return (datetime.fromisoformat(runs[i]["init"])+timedelta(hours=10) if autumn else
                datetime.fromisoformat(runs[i]["fetched"]))

    def values(i,k,first):
        stamp = (i,k,first)
        if stamp not in cache:
            days = [first+timedelta(days=j) for j in range(3 if autumn else 5)]
            cache[stamp] = score(runs[i],sites_by_id[k],days)
        return cache[stamp]

    def late(i,k,first):
        midnight = datetime.combine(first,datetime.min.time(),tzinfo=timezone.utc)
        return not autumn and available(i)>=midnight+repeat.offset(sites_by_id[k])

    def later(i,a,b,first,km,hour):
        if i+1>=len(runs) or not runs[i+1]:
            return "missing"
        require(datetime.fromisoformat(runs[i+1]["init"])-datetime.fromisoformat(runs[i]["init"])==
                timedelta(hours=12) and available(i+1)>available(i),"Issue sequence")
        for k in (a,b):
            if any(runs[i]["data"][k][f]!=runs[i+1]["data"][k][f] for f in ("lat","lon")):
                return "incomparable"
        if any(late(i+1,k,first) for k in (a,b)):
            return "late"
        again = outcome(values(i+1,a,first),values(i+1,b,first),km,hour)
        return "pass" if again["passed"] else "fail"

    for r in rows:
        i,a,scope = r["index"],r["origin"],r["scope"]
        require((i,a,scope) in expected,"Unexpected search")
        expected.remove((i,a,scope))
        start = available(i)
        if not autumn:
            start -= repeat.offset(sites_by_id[a])
        first = start.date()+timedelta(days=1)
        require([datetime.strptime(d,"%b %d, %Y").date() for d in r["dates"]]==
                [first+timedelta(days=j) for j in range(3 if autumn else 5)],"Local dates")
        home = values(i,a,first)
        options,order = {},[]
        for b,site in sites_by_id.items():
            free = site["fee_status"] in ("free_verified","free_reported")
            if (scope!="beach_all" and not free) or (scope!="free" and site["shore"]!="beach"):
                continue
            km = distance(layer.point(sites_by_id[a]),layer.point(site))
            if km>100 or late(i,b,first):
                continue
            away = values(i,b,first)
            if home["cell"]==away["cell"]:
                continue
            options[b] = (km,away)
            if outcome(home,away,km)["passed"]:
                order.append((-floor(away["daytime"]-.05*km+.5),not free,km,b))
        ids = [t[-1] for t in sorted(order)]
        require([d["id"] for d in r["choices"]]==ids and
                r["kind"]==("move" if ids else "stay" if options else "watch"),"Wind ranking")
        r["group"] = ("mon" if i%8==0 else "tue-thu") if autumn else scope
        for item in r["choices"]:
            _,away = options[item["id"]]
            lead = away["daytime"]-home["daytime"]
            limit = next(n for n in range(2001) if lead<15+n*.05)-1
            require(item["limit"]==limit and tuple(map(float,item["cell"].split(",")))==away["cell"],
                    "Cell or distance cutoff")
        for test,(col,hour,rounding) in zip(r["trials"],TESTS if ids else (),strict=True):
            drives = test["drives"]
            for b,trial in zip(ids,drives,strict=True):
                direct,away = options[b]
                m = raw[a+"|"+b][col]
                if isinstance(m,str):
                    require(trial==dict(status=m),"Missing road distance")
                    continue
                km = max(1,floor(direct+.5),(ceil if rounding=="ceil" else floor)(m/1000))
                result = outcome(home,away,max(direct,km),hour)
                state = "distance" if result["short"] else "pass" if result["passed"] else "setup"
                require(trial==dict(status=state,km=km,net=result["net"]),"Travel discrepancy")
            selected = classify(r["choices"],drives)[0] if len(ids)>1 else None
            require(test["chosen"]==selected,"Different backup selection")
            expected_follow = None
            if selected is not None:
                b = ids[selected]
                km = max(options[b][0],drives[selected]["km"])
                expected_follow = later(i,a,b,first,km,hour)
            require(test["follow"]==expected_follow,"Different 12-hour result")
    require(not expected,"Incomplete replay")

def summarize(rows,group,j):
    col,hour,rounding = TESTS[j]
    radius,mode = layer.SCENARIOS[col]
    panel = [r for r in rows if r["group"]==group]
    multi = [r for r in panel if len(r["choices"])>1]
    counts = dict(group=group,endpoint_km=radius,mode=mode,setup=hour,rounding=rounding,
                  openings=len(panel),moves=sum(r["kind"]=="move" for r in panel),
                  multiple=len(multi),issues=len({r["index"] for r in multi}),
                  candidates=sum(len(r["choices"]) for r in multi))
    pair_keys = set()
    totals = dict.fromkeys((*OUTCOMES,
                            "broader_restores","pass","fail","missing","late","incomparable","rescue_repeat"),0)
    for r in multi:
        trial = r["trials"][j]
        chosen,flags = classify(r["choices"],trial["drives"])
        for k,v in flags.items():
            totals[k] += int(v)
        if chosen is not None:
            pair_keys.add((r["origin"],r["choices"][chosen]["id"]))
            totals[trial["follow"]] += 1
            totals["rescue_repeat"] += int(flags["rescue"] and trial["follow"]=="pass")
        if j in (0,2) and flags["all_over"]:
            totals["broader_restores"] += int(any(d["status"]=="pass" for d in r["trials"][j+1]["drives"]))
    if j not in (0,2):
        totals["broader_restores"] = ""
    require(sum(totals[k] for k in ("complete","partial","none"))==len(multi) and
            totals["unresolved"]+totals["rescue"]<=totals["lead_fail"] and
            totals["alternative"]==sum(totals[k] for k in ("both","lead_unknown","rescue"))==
            sum(totals[k] for k in ("pass","fail","missing","late","incomparable")),"Inconsistent totals")
    return dict(**counts,**totals,chosen_drives=len(pair_keys))


def previous(rows,autumn):
    """Check the retained historical opening totals and the published December lead outcomes."""
    def read(name):
        with (HERE/"summary"/name).open(encoding="utf8") as f:
            return list(csv.DictReader(f))
    if autumn:
        for group in ("mon","tue-thu"):
            old = [p for p in read("road_choices.csv") if p["starts"]==group and
                   p["profile"]=="roads" and p["setup"]=="12"]
            sub = [r for r in rows if r["group"]==group]
            expected = [sum(int(o[k]) for o in old) for k in ("origins","move","multiple","candidates","comparable")]
            require(len(old)==8 and expected==[len(sub),sum(r["kind"]=="move" for r in sub),
                    sum(len(r["choices"])>1 for r in sub),sum(len(r["choices"]) for r in sub),0],
                    "Earlier road study differs")
    else:
        for scope in ("beach","beach_all"):
            moves = [r for r in rows if r["scope"]==scope and r["choices"]]
            for j,(col,_,_) in enumerate(TESTS[:4]):
                radius,mode = layer.SCENARIOS[col]
                old = [p for p in read("reach.csv") if p["scope"]==scope and
                       p["endpoint_km"]==str(radius) and p["mode"]==mode]
                statuses = [r["trials"][j]["drives"][0]["status"] for r in moves]
                require(len(old)==2 and [sum(int(o[k]) for o in old) for k in
                        ("moves","endpoint","disconnected","noon_pass")]==
                        [len(moves),statuses.count("endpoint"),statuses.count("disconnected"),statuses.count("pass")],
                        "Earlier first-choice results differ")


def panel(autumn):
    if autumn:
        _,data = drive.inputs()
        roster = data["sites"]
        runs = [r for week in data["weeks"] for r in week]
        maps = historical(roster)
    else:
        data,_ = repeat.inputs()
        roster,runs = data["sites"],data["runs"]
        maps = reach.maps(roster)
    pool = {s["id"]:s for s in roster if layer.eligible(s)}
    raw = {}
    for key,other in (("crossings",False),("otherRoads",True)):
        raw.update(layer.validate(maps[key],roster,other=other))
    reach.coverage(pool,maps["crossings"]["links"],maps["otherRoads"]["links"])
    layers = {mode:{key:{k:[m if isinstance(m,str) else fn(m/1000) for m in values]
                        for k,values in part["links"].items()} for key,part in maps.items()}
              for mode,fn in (("floor",floor),("ceil",ceil))}
    payload = dict(sites=roster,runs=runs,layers=layers,tests=TESTS,autumn=autumn)
    result = subprocess.run(["node","backup_study.js"],cwd=HERE,check=True,timeout=180,
                            input=json.dumps(payload,allow_nan=False).encode(),stdout=subprocess.PIPE)
    rows = json.loads(result.stdout)
    check(rows,pool,runs,raw,autumn)
    previous(rows,autumn)
    return rows


def run():
    design()
    rows = panel(True)+panel(False)
    summary = [summarize(rows,group,j) for group in ("mon","tue-thu","beach","beach_all")
               for j in range(len(TESTS))]
    record = dict(design=PLAN,autumn=drive.SNAPSHOT,december=repeat.MANIFEST,roster=repeat.gulf.NEW[0],
                  maps=[HISTORICAL,reach.crossing.MAP,reach.MAP],credit=layer.source.CREDIT,tests=TESTS,rows=rows)
    return table(summary),record


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-maps",action="store_true")
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    if args.build_maps:
        autumn_maps()
    else:
        text,record = run()
        if args.verify:
            require(text==(HERE/"summary/backup.csv").read_text(encoding="utf8"),"Different backup counts")
        if args.save:
            print("Private replay",save(FOLDER,record).name)
        print(text,end="")
