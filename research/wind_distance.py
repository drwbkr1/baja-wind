"""Separate the Daytime floor from distance and setup in the archived wind examples."""
import argparse
from collections import Counter
from datetime import datetime
import json
from math import ceil, floor, isfinite
import platform
import subprocess

import setup_wind as sw
from setup_wind import HERE, atlas, digest, require, save, table

ROOT = sw.ROOT.parent/"wind-distance-v1"
DESIGN = "dd39a7538c6d060f16d0ceb6a32663d8c4249d4e1a28953294dc3cc1f90d821a"
PRIOR = "a8bd866604c939206694b456b1f44612185f13f87dfc9c8aa0943c9ca70b4a6a"
SCOPES = ("both","free","beach_all")
SHIFTS = ("calmer","windier","split")
EXTRAS = (25,10,50)
SETUPS = (12,9,15)
TABLES = ("direct","detours")


def ceiling(gain,km,backtrack=False):
    """Enumerate allowed whole entries. Treat the direct check separately."""
    require(isfinite(gain) and -100<=gain<=100 and isfinite(km) and km>=0,"Bad margin")
    minimum = max(1,floor(km+.5))
    def fits(k):
        return gain>=15+(.05*max(km,k)+(5 if backtrack else 0))
    if not fits(km):
        return None
    return max((k for k in range(minimum,1701) if fits(k)),default=0)


def profile(here,away,km,opened):
    """Check original motion tests and compute the road limit independently."""
    c = atlas.repeat.compare(here,away,km)
    d = c["gain"]
    cap = ceiling(d,km)
    nets = [c["hours"]-sum(h<t for h in away[0][2]) for t in sw.SETUPS]
    by = max((h for h,v in zip(sw.SETUPS,nets) if v>=5),default=None)
    changes = [b[0]-a[0] for a,b in zip(here,away,strict=True)]
    require(len(changes)==5,"Expected five complete dates")
    before = ("already-comfortable" if sum(a[0] for a in here)>=400 else
              "destination" if sum(b[0] for b in away)<300 else None)
    after = ("general" if c["general"]<10 else "hours" if c["hours"]<5 else
             "consistency" if sum(x>=10 for x in changes)<3 else "worse-day" if min(changes)<-10 else None)
    result = before or ("daytime" if cap is None else after) or ("passes" if by==17 else "conditional")
    expected = dict(low=nets[-1],high=nets[0],result=result,limit=by if c["wind"] else None)
    require(opened==expected and c["wind"]==(not (before or after) and cap is not None),
            "Different opening wind example")
    return dict(before=before,after=after,cap=cap,gain=d,by=by,nets=nets)


def direct(p):
    if p["before"]:
        return "other"
    if p["cap"] is None:
        return "floor" if p["gain"]<15 else "distance"
    if p["after"]:
        return "other"
    return "pass_direct" if p["cap"] else "no_entry"


def classify(p,km,hour):
    """Exclusive reasons for a changed-wind example at a fixed setup and distance."""
    require(hour in sw.SETUPS and type(km) is int and km>0,"Invalid trip")
    if p["before"]:
        return "other"
    if p["cap"] is None:
        return "floor" if p["gain"]<15 else "distance"
    if p["after"]:
        return "other"
    if not p["cap"]:
        return "no_entry"
    late = p["by"]<hour
    if km>p["cap"]:
        return "both" if late else "shorter"
    return "late" if late else "pass_road"


def totals(rows,key,extra,hour):
    counts = Counter()
    pairs,issues = set(),set()
    for r in rows:
        km = ceil(r["km"])+extra
        if classify(r["profiles"]["forecast"],km,hour)!="pass_road":
            continue
        result = classify(r["profiles"][key],km,hour)
        counts[result] += 1
        if result=="shorter":
            pairs.add((r["origin"],r["target"]))
            issues.add(r["index"])
    keys = ("pass_road","shorter","both","late","other","floor","distance","no_entry")
    require(set(counts)<=set(keys),"Unknown status")
    return dict(example=key,extra=extra,setup=hour,starts=len(rows),proposed=sum(counts.values()),
                **{k:counts[k] for k in keys},shorter_routes=len(pairs),shorter_issues=len(issues))


def summaries(rows):
    base,road = [],[]
    for scope in SCOPES:
        group = [r for r in rows if scope=="both" or r["scope"]==scope]
        for key in SHIFTS:
            counts = Counter(direct(r["profiles"][key]) for r in group)
            base.append(dict(scope=scope,example=key,starts=len(group),
                             **{k:counts[k] for k in ("floor","distance","other","no_entry","pass_direct")}))
            for extra in EXTRAS:
                for hour in SETUPS:
                    road.append(dict(scope=scope,**totals(group,key,extra,hour)))
    return base,road


def run():
    require(digest((HERE/"wind_distance_design.md").read_text(encoding="utf8").encode())==DESIGN,"Changed design")
    source,manifest = atlas.inputs()
    previous = sw.original(atlas.ROOT,sw.ATLAS)
    study = sw.original(sw.ROOT,PRIOR)
    require(previous["files"]==manifest and study["archive"]==sw.ATLAS and study["design"]==sw.DESIGN,
            "Prior archive or calendar changed")
    atlas.verify(source,previous["rows"])
    pool = {s["id"]:s for s in source["sites"]}
    rows = []
    for move in study["moves"]:
        a,b = pool[move["origin"]],pool[move["target"]]
        km = atlas.distance((a["lat"],a["lon"]),(b["lat"],b["lon"]))
        f = source["runs"][move["index"]]
        first = datetime.strptime(move["dates"][0],"%b %d, %Y").date()
        profiles = {k:profile(sw.daily(f,a,first,x),sw.daily(f,b,first,y),km,move["opening"][k])
                    for k,(x,y) in sw.SHIFTS.items()}
        rows.append(dict(**{k:move[k] for k in ("origin","target","scope","wait","index","dates","opening")},
                         km=km,profiles=profiles))
    require(len(previous["rows"])==2432 and len(rows)==181,"Unexpected sample")
    payload = dict(**source,original=previous["rows"],moves=rows,extras=EXTRAS,setups=SETUPS)
    output = subprocess.run(["node","wind_distance.js"],cwd=HERE,input=json.dumps(payload).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=180)
    checks = json.loads(output.stdout)
    require(checks["moves"]==len(rows) and checks["trials"]==len(rows)*len(EXTRAS)*len(SETUPS),
            "Incomplete trials")
    base,road = summaries(rows)
    files = ("wind_distance.py","wind_distance.js","planner.js","wind.js","setup_wind.py",
             "gain_hours.py","repeat_study.py","offer_study.py")
    return dict(design=DESIGN,prior=PRIOR,archive=sw.ATLAS,files=manifest,moves=rows,checks=checks,
                direct=base,detours=road,python=platform.python_version(),
                node=subprocess.check_output(["node","-v"],text=True).strip(),
                code={k:sw.lh.sha(HERE/k) for k in files})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("wind_distance_"+k+".csv"):table(report[k]) for k in TABLES}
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
    print(report["checks"])
    print(table(report["direct"]),end="")
    print(table([r for r in report["detours"] if r["extra"]==25 and r["setup"]==12]),end="")


if __name__=="__main__":
    main()
