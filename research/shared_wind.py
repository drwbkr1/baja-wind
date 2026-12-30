"""Replay same-clock planning across adjacent campsite files. No live requests or trip records."""
import argparse
from datetime import datetime, timedelta
import gzip
import json
import subprocess

from collect import require
from evaluate import distance
from offer_study import compare
from outlook import cached_issue, digest, request_points
from paired_errors import table
import repeat_study as r
from stability import save

HERE = r.HERE
DESIGN = "3469c8ceb14aacd46204806d9c674ac2392c3d4f3dd2b41c363c717d7929d29a"
DAY = timedelta(days=1)


def overlap(a,b):
    if a is None or b is None:
        return "missing"
    require(r.stamp(a["init"])+12*r.HOUR==r.stamp(b["init"]) and a["fetched"]<b["fetched"],
            "Unmatched issues")
    return "overlap" if r.stamp(b["fetched"])<r.stamp(a["init"])+DAY else "late"


def scores(fc,k,site,first):
    """Full local dates in the original December forecast array."""
    first_utc = datetime.combine(first,datetime.min.time())+r.offset(site)
    require(r.stamp(fc["fetched"])<first_utc,"First day underway")
    i = (first_utc-r.stamp(fc["init"]))//r.HOUR
    require(0<=i and i+120<=fc["hours"],"Incomplete days")
    grid = fc["data"][k]
    result = []
    for h in range(i,i+120):
        speed,gust = grid["speed"][h]/1.609344,grid["gust"][h]/1.609344
        result.append(100-min(75,5*max(0,speed-5))-min(25,max(0,gust-15)))
    return result


def warning(a,b):
    require(len(a)==len(b)==120,"Missing forecast hours")
    last = False
    for i in range(4*24+17):
        drop = a[i]-b[i]>=30 and b[i]<40
        if drop and last:
            return "consecutive"
        last = drop
        if i%24==16:
            x,y = (sum(series[i-7:i+1])/8 for series in (a,b))
            if x-y>=20 and y<60:
                return "daytime"
    return ""


def verify(rows,sites,runs,indices):
    pool = {s["id"]:s for s in sites if r.eligible(s)}
    require(len(pool)==32,"Changed search roster")
    free = {k for k,s in pool.items() if s["fee_status"] in ("free_reported","free_verified")}
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    expected = {(i,k) for i in indices for k in pool}
    windows = {}
    for row in rows:
        i,k = row["index"],row["origin"]
        require((i,k) in expected,"Duplicate or unexpected search")
        expected.remove((i,k))
        old,new = runs[i-1:i+1]
        first = (r.stamp(new["fetched"])-r.offset(pool[k])).date()+DAY
        dates = [datetime.strptime(d,"%b %d, %Y").date() for d in row["dates"]]
        require(dates==[first+j*DAY for j in range(5)],"Different local dates")
        for fc,kind,target,counts in ((old,"old","first","before"),(new,"next","second","after")):
            def cell(key):
                grid = fc["data"][key]
                return grid["lat"],grid["lon"]
            here = r.days(fc,pool[k],first)
            bids = {other:compare(here,r.days(fc,pool[other],first),distance(xy[k],xy[other]))
                    for other in free if cell(k)!=cell(other) and distance(xy[k],xy[other])<=100}
            require(sorted(bids)==row["choices"],"Alternatives changed")
            valid = [key for key,bid in bids.items() if bid["wind"]]
            best = min(valid,key=lambda key:(-bids[key]["rank"],bids[key]["km"],key),default=k)
            action = "move" if valid else "stay" if bids else "watch"
            require((row[kind],row[target])==(action,best),"Different decision")
            s = pool[row["first"]]
            require(row[counts]==[len(day[2]) for day in r.days(fc,s,first)],"Hours changed")
        camp = row["first"]
        grid = old["data"][camp]
        windows[i,k] = (i,grid["lat"],grid["lon"],pool[camp]["state"],tuple(row["dates"]))
        require(row["warning"]==warning(*(scores(fc,camp,pool[camp],first) for fc in (old,new))),
                "Warning changed")
    require(not expected,"Missing previews")
    return windows


def counts(rows,windows):
    change = [sum(q["after"])-sum(q["before"]) for q in rows]
    moves = lambda key:sum(q[key]=="move" for q in rows)
    # Descriptive follow-up. Multiple searches can monitor the same place and hours.
    unique = {}
    for q in rows:
        key = windows[q["index"],q["origin"]]
        event = q["warning"],q["before"],q["after"]
        require(unique.setdefault(key,event)==event,"Different outcomes for the same forecast window")
    return dict(searches=len(rows),watch=sum(q["old"]=="watch" for q in rows),
                old_stay=sum(q["old"]=="stay" for q in rows),old_move=moves("old"),
                new_stay=sum(q["next"]=="stay" for q in rows),new_move=moves("next"),
                added=sum(q["old"]!="move" and q["next"]=="move" for q in rows),
                withdrawn=sum(q["old"]=="move" and q["next"]!="move" for q in rows),
                redirected=sum(q["old"]==q["next"]=="move" and q["first"]!=q["second"] for q in rows),
                lost_five=sum(d<=-5 for d in change),gained_five=sum(d>=5 for d in change),
                warnings=sum(bool(q["warning"]) for q in rows),
                warnings_same_target=sum(bool(q["warning"]) and q["first"]==q["second"] for q in rows),
                first_daytime=sum(q["warning"]=="daytime" for q in rows),
                first_consecutive=sum(q["warning"]=="consecutive" for q in rows),
                distinct_windows=len(unique),distinct_warnings=sum(bool(event[0]) for event in unique.values()))


def run(transfer=False):
    require(digest((HERE/"shared_wind_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Check study design")
    data,files = r.inputs()
    sites,runs = data["sites"],data["runs"]
    targets,points,version = request_points(sites)
    groups = [[*p,[k for k,v in targets.items() if v==p]] for p in points]
    slots = r.SLOTS
    if transfer:
        # Separate regression example selected after seeing the stale preview.
        # Never add these outcomes to the fixed 25-slot December study.
        slots = [datetime(2026,12,30,hour) for hour in (0,12)]
        runs,files = [],{}
        for init in slots:
            path = r.sites.ROOT/"forecasts"/f"{init:%Y%m%d_%H}_{version}.json.gz"
            files[path.name] = digest(path.read_bytes())
            runs.append(cached_issue(r.sites.ROOT,sites,init))
        require(overlap(*runs)=="overlap","Expected two usable local files")
    status = {i:overlap(runs[i-1],runs[i]) for i in range(1,len(runs))}
    pairs = []
    for i,kind in status.items():
        if kind!="overlap":
            continue
        name = slots[i].strftime("%Y%m%d_%H_")+version+".json.gz"
        raw = (r.sites.ROOT/"forecasts"/name).read_bytes()
        require(digest(raw)==files[name],"Changed group file")
        batches = json.loads(gzip.decompress(raw))["batches"]
        pairs.append(dict(index=i,before=runs[i-1],after=runs[i],batches=batches))
    source = dict(sites=sites,points=groups,version=version,pairs=pairs)
    proc = subprocess.run(["node","shared_wind.js"],cwd=HERE,input=json.dumps(source).encode(),
                          stdout=subprocess.PIPE,check=True,timeout=120)
    rows = json.loads(proc.stdout)
    windows = verify(rows,sites,runs,[p["index"] for p in pairs])
    summary = [] if transfer else [dict(later_init_utc="all",status="overlap",**counts(rows,windows))]
    for i,kind in status.items():
        summary.append(dict(later_init_utc=slots[i].isoformat()+"Z",status=kind,
                            **counts([q for q in rows if q["index"]==i],windows)))
    tools = ["shared_wind.py","shared_wind.js","browser_weather.js","wind.js","planner.js",
             "repeat_study.py","offer_study.py","outlook.py","evaluate.py"]
    receipts = [None if not f else [f["init"],f["fetched"]] for f in runs]
    return table(summary),dict(design="exploratory file transfer" if transfer else DESIGN,
                               roster=r.gulf.NEW[0],files=files,receipts=receipts,
                               code={k:digest((HERE/k).read_bytes()) for k in tools},rows=rows)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--transfer",action="store_true",help="Separate December 30 file transfer example")
    args = parser.parse_args()
    text,record = run(args.transfer)
    path = HERE/"summary"/("file_update.csv" if args.transfer else "shared_wind.csv")
    if args.verify or (args.save and path.exists()):
        require(path.read_text(encoding="utf8")==text,"Different shared wind table")
    if args.save:
        if not path.exists():
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(text)
        root = r.sites.DATA/"experiments"/("file-update-v1" if args.transfer else "shared-wind-v1")
        root.mkdir(exist_ok=True,parents=True)
        print("Private report",save(root,record).name)
    print(text,end="")
