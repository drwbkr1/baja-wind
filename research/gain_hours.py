"""Audit comfortable hours on a fixed drive across two consecutive campsite forecasts."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
import platform
import subprocess

from collect import require
from evaluate import distance
from outlook import cached_issue, digest, request_points
from paired_errors import table
import repeat_study as repeat
from repeat_study import HERE, HOUR, sites, stamp, offset
from stability import save

ROOT = sites.DATA/"experiments"/"gain-hours-v1"
DESIGN = "37069680ee9d11b165ae53f6ef2813316af68013bfc226e2587bac683ec9071d"
MANIFEST = "07168608dcb9f6c96ab52b28b419542ae65cd231a3852610768df914f57c2d33"
ISSUES = [datetime(2026,12,17,12)+12*i*HOUR for i in range(29)]
SETUPS = (9,12,15)
TABLES = ("coverage","persistence")


def inputs():
    note = (HERE/"gain_hours_design.md").read_text(encoding="utf8")
    require(digest(note.encode())==DESIGN, "Changed design")
    source, manifest = repeat.inputs()
    require(repeat.SLOTS == ISSUES[:25], "Original calendar changed")
    roster, runs = source["sites"], source["runs"]
    _, _, version = request_points(roster)
    for init in ISSUES[25:]:
        path = sites.ROOT/"forecasts"/f"{init:%Y%m%d_%H}_{version}.json.gz"
        manifest[path.name] = digest(path.read_bytes())
        runs.append(cached_issue(sites.ROOT,roster,init))
    require(digest(json.dumps(manifest,sort_keys=True).encode())==MANIFEST, "Changed archive")
    previous = datetime.min
    for init, run in zip(ISSUES,runs,strict=True):
        if run is None:
            continue
        receipt = stamp(run["fetched"])
        require(stamp(run["init"])==init and init+6*HOUR<=receipt<init+24*HOUR
                and receipt>previous and run["hours"]==216, "Unexpected receipt")
        previous = receipt
    return dict(sites=roster,runs=runs), manifest


def score(run,site,date,h):
    """Use the winter offsets on this calendar only, even across the state line."""
    utc = datetime.combine(date,datetime.min.time())+offset(site)+h*HOUR
    i = (utc-stamp(run["init"]))//HOUR
    require(0<=i<run["hours"], "Forecast ends before target")
    g = run["data"][site["id"]]
    mph, gust = g["speed"][i]/1.609344, g["gust"][i]/1.609344
    return 100-min(75,5*max(0,mph-5))-min(25,max(0,gust-15))


def warning(runs, pair, dates, wait):
    start = stamp(runs[1]["fetched"]).replace(minute=0,second=0)
    segments = [(pair[1],dates)]
    if wait:
        segments.insert(0,(pair[0],[dates[0]-timedelta(days=1)]))
    for site,days in segments:
        last = None
        for date in days:
            daytime = []
            for hour in range(24):
                t = datetime.combine(date,datetime.min.time())+offset(site)+hour*HOUR
                if t<start or (date==dates[-1] and hour>=17) or (wait and date==dates[0] and hour<9):
                    continue
                old,new = (score(f,site,date,hour) for f in runs)
                if 9<=hour<17:
                    daytime.append((old,new))
                if old-new>=30 and new<40:
                    if last==t-HOUR:
                        return True
                    last = t
            if len(daytime)>=3:
                a,b = (sum(v)/len(v) for v in zip(*daytime))
                if a-b>=20 and b<60:
                    return True
    return False


def longest(slots):
    """Enumerate all uninterrupted blocks without joining adjacent dates."""
    blocks = [(end-h,d,h,end) for d,h in slots for end in range(h+1,18)
              if all((d,k) in slots for k in range(h,end))]
    return min(blocks,key=lambda x:(-x[0],x[1],x[2])) if blocks else (0,None,None,None)


def compare(before, after, hour):
    def gains(pair):
        stay, dest = pair
        moving = {(d,h) for d,h in dest if d or h>=hour}
        return moving-stay,stay-moving
    a,b = gains(before)
    x,y = gains(after)
    block = longest(a)[0]
    return dict(hour=hour,original=len(a),kept=len(a&x),new=len(x-a),gone=len(a-x),
                before=len(a)-len(b),after=len(x)-len(y),block=block), (a,b,x,y)


def audit_view(view, dates, stats, sets):
    a,b,x,y = sets
    for field,value in dict(hour=stats["hour"],added=len(x),lost=len(y),original=len(a),kept=len(a&x)).items():
        require(view[field]==value,"Different "+field)
    n,d,h,end = longest(x)
    want = dict(date=dates[d],start=h,end=end) if n else None
    require(view["longest"]==want,"Different longest block")
    for i,(row,date) in enumerate(zip(view["rows"],dates,strict=True)):
        require(row["date"]==date,"Different local date")
        for field,good,bad in (("prior",a,b),("cells",x,y)):
            expected = [int((i,k) in good)-int((i,k) in bad) for k in range(9,17)]
            require(row[field]==expected,"Different hour in "+field)


def verify(source,rows):
    runs = source["runs"]
    pool = {s["id"]:s for s in source["sites"] if repeat.eligible(s)}
    free = {k for k,s in pool.items() if s["fee_status"] in ("free_reported","free_verified")}
    groups = dict(free=free,beach_all={k for k,s in pool.items() if s["shore"]=="beach"})
    pending = {(i,k,s,w) for i,f in enumerate(runs[:-1]) if f for k in pool for s in groups for w in (False,True)}
    require(len(pool)==32,"Changed starts")
    cache = {}

    def days(i,k,date):
        key = i,k,date
        if key not in cache:
            cache[key] = repeat.days(runs[i],pool[k],date)
        return cache[key]

    def cell(i,k):
        g = runs[i]["data"][k]
        return g["lat"],g["lon"]

    for r in rows:
        i,a,scope,wait = key = tuple(r[k] for k in ("index","origin","scope","wait"))
        require(key in pending,"Duplicate or unknown search")
        pending.remove(key)
        home = pool[a]
        first = (stamp(runs[i]["fetched"])-offset(home)).date()+timedelta(days=1+wait)
        dates = [first+timedelta(days=j) for j in range(5)]
        require([datetime.strptime(d,"%b %d, %Y").date() for d in r["dates"]]==dates,"Travel dates")
        choices = {}
        for b in groups[scope]:
            away = pool[b]
            km = distance((home["lat"],home["lon"]),(away["lat"],away["lon"]))
            if cell(i,a)!=cell(i,b) and km<=100 and days(i,b,first):
                choices[b] = repeat.compare(days(i,a,first),days(i,b,first),km)
        best = min(choices,key=lambda b:(not choices[b]["wind"],-choices[b]["rank"],
                                         b not in free,choices[b]["km"],b),default=None)
        kind = "watch" if not best else "move" if choices[best]["wind"] else "stay"
        require((r["kind"],r["choices"],r["target"])==(kind,len(choices),best if kind=="move" else a),
                "Wrong original selection")
        if kind!="move":
            continue
        pair = home,pool[best]
        follow = runs[i+1]
        midnight = datetime.combine(first,datetime.min.time())+min(map(offset,pair))
        if not follow:
            status = "missing"
        elif stamp(follow["fetched"])>midnight+9*HOUR:
            status = "late"
        elif any(cell(i,k)!=cell(i+1,k) for k in (a,best)):
            status = "grid"
        elif warning(runs[i:i+2],pair,dates,wait):
            status = "warning"
        else:
            status = "remaining" if stamp(follow["fetched"])>=midnight else "full"
        require(r["status"]==status,"Unexpected follow-up category")
        if status not in ("remaining","full"):
            require("scenarios" not in r,"Unexpected comparison")
            continue
        panels = [[{(j,h) for j,date in enumerate(dates) for h in range(9,17)
                    if score(f,s,date,h)>=80} for s in pair] for f in runs[i:i+2]]
        r["checks"] = []
        for hour,view in zip(range(9,18),r["scenarios"],strict=True):
            stats, sets = compare(*panels,hour)
            audit_view(view,r["dates"],stats,sets)
            r["checks"].append(stats)
    require(not pending,"Missing searches")


def metrics(rows):
    out = {k:sum(r[k] for r in rows) for k in ("original","kept","new","gone")}
    same = [r for r in rows if r["before"]>=5]
    still = [r for r in same if r["after"]>=5]
    changed = [r for r in still if r["new"] or r["gone"]]
    fragile = [r for r in same if r["before"]-r["block"]<5]
    return dict(comparable=len(rows),**out,initial_pass=len(same),still_pass=len(still),
                changed=len(changed),same_net=sum(r["before"]==r["after"] for r in changed),
                single_block=len(fragile),block_pass=sum(r["after"]>=5 for r in fragile),
                other=len(same)-len(fragile),other_pass=sum(r["after"]>=5 and
                r["before"]-r["block"]>=5 for r in same))


def summarize(rows):
    coverage, persistence = [], []
    for scope in ("free","beach_all"):
        for wait in (False,True):
            group = dict(scope=scope,first_day=1+int(wait))
            sample = [r for r in rows if r["scope"]==scope and r["wait"]==wait]
            moves = [r for r in sample if r["kind"]=="move"]
            status = Counter(r["status"] for r in moves)
            usable = [r for r in moves if "checks" in r]
            coverage.append(dict(**group,searches=len(sample),watch=sum(r["kind"]=="watch" for r in sample),
                                 stay=sum(r["kind"]=="stay" for r in sample),moves=len(moves),
                                 drives=len({(r["origin"],r["target"]) for r in moves}),
                                 issues=len({r["index"] for r in moves}),
                                 **{k:status[k] for k in ("missing","late","grid","warning","full","remaining")},
                                 comparable=len(usable),routes=len({(r["origin"],r["target"]) for r in usable}),
                                 starts=len({r["index"] for r in usable})))
            for setup in SETUPS:
                persistence.append(dict(**group,setup=setup,**metrics([r["checks"][setup-9] for r in usable])))
    return dict(coverage=coverage,persistence=persistence)


def run():
    source,manifest = inputs()
    result = subprocess.run(["node","gain_hours.js"],cwd=HERE,input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=120)
    rows = json.loads(result.stdout)
    verify(source,rows)
    files = ("gain_hours.js","gain_hours.py","repeat_study.py","offer_study.py","planner.js","wind.js")
    return dict(design=DESIGN,files=manifest,roster=repeat.gulf.NEW[0],rows=rows,
                python=platform.python_version(),node=subprocess.check_output(["node","-v"],text=True).strip(),
                code={name:digest((HERE/name).read_bytes()) for name in files},**summarize(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("gain_"+k+".csv"):table(report[k]) for k in TABLES}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(text==path.read_text(encoding="utf8"),"Changed "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
    for text in outputs.values():
        print(text,end="")


if __name__=="__main__":
    main()
