"""Adjacent IFS issues and the same five-day drive. No station or user records."""
import argparse
from datetime import datetime, timedelta
import json
from math import isclose
import subprocess

from beach_change import eligible
from collect import require
from evaluate import distance
import gulf_study as gulf
from offer_study import compare
from outlook import cached_issue, digest, request_points
from paired_errors import table
import sites
from stability import save

HERE = gulf.HERE
PLAN = "4a059dc108749a3a94363db7ca4ec7566b3aa63b64f37094931974099cdec33e"
MANIFEST = "bba32ac35d4eb64dea236dc3643c5495df0c09d98c2c5590ed09c4d27f64e059"
HOUR = timedelta(hours=1)
SLOTS = [datetime(2026,12,17,12)+i*12*HOUR for i in range(25)]


def inputs():
    require(digest((HERE/"repeat_design.md").read_text(encoding="utf8").encode())==PLAN,"Check plan")
    roster = gulf.REVIEW/"sites"/"campsites.csv"
    require(digest(roster.read_bytes())==gulf.NEW[0],"Check roster")
    rows = sites.read_sites(roster)
    targets,points,version = request_points(rows)
    require(len(targets)==len(points)==len(rows)==62,"Unexpected requests")
    manifest,runs = {},[]
    for init in SLOTS:
        path = sites.ROOT/"forecasts"/f"{init:%Y%m%d_%H}_{version}.json.gz"
        if not path.is_file():
            runs.append(None)
            continue
        manifest[path.name] = digest(path.read_bytes())
        f = cached_issue(sites.ROOT,rows,init)
        require(stamp(f["init"])==init and init+6*HOUR<=stamp(f["fetched"])<init+24*HOUR,
                "Unexpected issue or receipt")
        runs.append(f)
    require(digest(json.dumps(manifest,sort_keys=True).encode())==MANIFEST,"Changed archive")
    return dict(sites=rows,runs=runs,centers=triplets(runs)),manifest


def stamp(value):
    return datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ")


def triplets(runs):
    centers = []
    for i in range(1,len(runs)-1):
        a,b,c = runs[i-1:i+2]
        if a and b and c:
            require(a["fetched"]<b["fetched"]<c["fetched"],"Receipt order")
            centers.append(i)
    return centers


def offset(site):
    # Fixed local standard times for this December and early January only.
    return (8 if site["state"]=="BC" else 7)*HOUR


def days(run,site,first):
    """Independently reconstruct 120 hours from the initial UTC index."""
    start = datetime.combine(first,datetime.min.time())+offset(site)
    if stamp(run["fetched"])>=start:
        return None
    k = (start-stamp(run["init"]))//HOUR
    require(0<=k and k+120<=run["hours"],"Outside coverage")
    g = run["data"][site["id"]]
    out = []
    for base in range(k,k+120,24):
        values = []
        for i in range(base,base+24):
            speed,gust = g["speed"][i]/1.609344,g["gust"][i]/1.609344
            values.append(100-min(75,5*max(0,speed-5))-min(25,max(0,gust-15)))
        daytime = sum(values[9:17])/8
        general = .75*daytime+.25*sum(values[:9]+values[17:])/16
        out.append((daytime,general,[t for t in range(9,17) if values[t]>=80]))
    return out


def check(rows,source):
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    free = {k for k,s in pool.items() if s["fee_status"] in ("free_reported","free_verified")}
    groups = dict(free=free,beach_all={k for k,s in pool.items() if s["shore"]=="beach"})
    require(len(pool)==32,"Changed starts")
    missing = {(i,k,s,w) for i in source["centers"] for k in pool for s in groups for w in (False,True)}
    scores = {}
    def cell(i,k):
        grid = source["runs"][i]["data"][k]
        return grid["lat"],grid["lon"]
    def get(i,k,first):
        key = i,k,first
        if key not in scores:
            scores[key] = days(source["runs"][i],pool[k],first)
        return scores[key]
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    for r in rows:
        i,a,scope,wait = (r[k] for k in ("index","origin","scope","wait"))
        require((i,a,scope,wait) in missing,"Unexpected or duplicate search")
        missing.remove((i,a,scope,wait))
        issued = stamp(source["runs"][i]["fetched"])
        first = (issued-offset(pool[a])).date()+timedelta(days=1+wait)
        require([datetime.strptime(d,"%b %d, %Y").date() for d in r["dates"]]==
                [first+timedelta(days=j) for j in range(5)],"Changed travel dates")
        estimates = {}
        for b in groups[scope]:
            km = distance(xy[a],xy[b])
            if cell(i,a)!=cell(i,b) and km<=100 and get(i,b,first):
                estimates[b] = compare(get(i,a,first),get(i,b,first),km)
        require(r["choices"]==len(estimates),"Search mismatch")
        best = min(estimates,key=lambda k:(not estimates[k]["wind"],-estimates[k]["rank"],
                                             k not in free,estimates[k]["km"],k),default=None)
        move = best is not None and estimates[best]["wind"]
        kind = "move" if move else "stay" if estimates else "watch"
        require((r["kind"],r["target"])==(kind,best if move else a),"Selection mismatch")
        if not move:
            continue
        selected = estimates[best]
        require(r["net"]==selected["hours"] and isclose(r["gain"],selected["gain"],abs_tol=1e-8),
                "Selection score mismatch")
        for name,j in (("previous",i-1),("next",i+1)):
            actual = r[name]
            if any(cell(i,k)!=cell(j,k) for k in (a,best)):
                require(actual==dict(unavailable="incomparable"),"Changed point")
            elif not get(j,a,first) or not get(j,best,first):
                require(actual==dict(unavailable="late"),"Late follow-up")
            else:
                other = compare(get(j,a,first),get(j,best,first),selected["km"])
                require(actual["pass"]==other["wind"] and actual["net"]==other["hours"] and
                        isclose(actual["gain"],other["gain"],abs_tol=1e-8),"Adjacent run mismatch")
    require(not missing,"Missing search")


def counts(rows):
    moves = [r for r in rows if r["kind"]=="move"]
    available = [r for r in moves if all("pass" in r[k] for k in ("previous","next"))]
    def drives(group):
        return len({(r["origin"],r["target"]) for r in group})
    out = dict(searches=len(rows),watch=sum(r["kind"]=="watch" for r in rows),
               stay=sum(r["kind"]=="stay" for r in rows),moves=len(moves),drives=drives(moves),
               unavailable=len(moves)-len(available),
               next_late=sum(r["next"].get("unavailable")=="late" for r in moves),
               comparable=len(available),comparable_drives=drives(available))
    for flag,key in ((True,"repeat"),(False,"new")):
        group = [r for r in available if r["previous"]["pass"]==flag]
        kept = [r for r in group if r["next"]["pass"]]
        out.update({key:len(group),key+"_drives":drives(group),key+"_retained":len(kept),
                    key+"_lost":len(group)-len(kept)})
    return out


def summary(rows,centers):
    for scope in ("free","beach_all"):
        for wait in (False,True):
            current = [r for r in rows if r["scope"]==scope and r["wait"]==wait]
            for i in [None,*centers]:
                sample = current if i is None else [r for r in current if r["index"]==i]
                yield dict(scope=scope,first_day=1+int(wait),
                           middle_utc="all" if i is None else SLOTS[i].isoformat()+"Z",**counts(sample))


def run():
    source,manifest = inputs()
    result = subprocess.run(["node","repeat_study.js"],cwd=HERE,input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=120)
    rows = json.loads(result.stdout)
    check(rows,source)
    receipts = [None if f is None else (f["init"],f["fetched"]) for f in source["runs"]]
    return table(list(summary(rows,source["centers"]))),dict(plan=PLAN,roster=gulf.NEW[0],files=manifest,
                  receipts=receipts,centers=source["centers"],rows=rows)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    text,record = run()
    if args.verify:
        require((HERE/"summary"/"repeat.csv").read_text(encoding="utf8")==text,"Changed counts")
    if args.save:
        folder = sites.DATA/"experiments"/"repeat-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private evidence",save(folder,record).name)
    print(text,end="")
