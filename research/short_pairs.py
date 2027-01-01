"""Offline availability of close station pairs. No wind or forecast scoring."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sqlite3

import airport_screen as air
from airport_screen import coast, collect, digest, distance, require
from paired_errors import table
import station_context

HERE = Path(__file__).resolve().parent
DESIGN = "7e5f25a2ab6dede4e61cd4b497acd1850e95038fae275d6ca917dea081fa658a"
CHECKS = "1fd02f246abf6b2706c734a7625a0a08d625f1a3877fd1d9388817fc31eda04a"
AS_OF = ("2027-01-01T00:03:41","2027-01-01T13:36:10")
INIT = "2027-01-01T00:00:00Z"
STEPS = ("all","recurring","coverage","siting","different_group")


def recent(db,panel,held,cells):
    rows = db.execute("""SELECT id,started_utc,finished_utc,outcome,report FROM collection_runs
        WHERE finished_utc IN (?,?) ORDER BY id""", AS_OF).fetchall()
    require(digest(rows)==CHECKS,"Changed January checks")
    layers = []
    for expected,(rid,start,end,state,raw) in zip(AS_OF,rows,strict=True):
        r = json.loads(raw)
        require((rid,start,end)==(r["run_id"],r["started_utc"],r["finished_utc"]) and
                start<=end==expected and state=="held" and set(r["stations"])==set(panel)
                and set(r["identity_holds"])==set(held),"Check station availability")
        layers.append({k for k,s in r["stations"].items() if k not in held and s["status"]=="recent"})
    require(len(layers[0])==28 and layers[0]==layers[1],"Changed station layer")
    points = station_context.points(db,panel,INIT,datetime.fromisoformat(AS_OF[1]))
    require(all(tuple(points[k])==v for k,v in cells.items()),"Changed model point")
    return layers[0]


def slots(a,b,airports,masks,rule):
    """Pair available UTC minutes, keeping each station's choice independent of its partner's gaps."""
    require(rule in ("earlier","drop","target") and a!=b,"Unknown comparison")
    # Airport offsets were chosen independently by the historical screen.
    def minute(i,key,other):
        if key in airports:
            return airports[key][i]
        mark = 0
        if other in airports:
            mark = air.scheduled(airports[other][i],rule=="drop")
        if mark is not None and masks[mark][key][i]:
            return mark
        return None
    used = {a:set(),b:set()}
    hits = []
    for i,t in enumerate(coast.CLOCK):
        x,y = minute(i,a,b),minute(i,b,a)
        for key,d in ((a,x),(b,y)):
            if d is not None:
                valid = t+timedelta(minutes=d)
                require(type(d) is int and -20<=d<=20 and valid not in used[key],"Invalid or reused report")
                used[key].add(valid)
        hits.append(x is not None and y is not None and abs(x-y)<=5 and (rule!="target" or x==y==0))
    days,windows = coast.coverage(hits,hits)
    complete = sum(min(days[i:i+3])==8 for week in range(0,56,7) for i in (week,week+3))
    return dict(hours=sum(hits),days=sum(n>=6 for n in days),windows=sum(windows),complete=complete)


def count_pairs(rows,groups):
    totals = []
    for sample in ("all","recent"):
        eligible = [r for r in rows if sample=="all" or r["recent"]]
        for step in STEPS:
            if step!="all":
                eligible = [r for r in eligible if r[step]]
            ids = {k for r in eligible for k in (r["a"],r["b"])}
            edges = [(groups[r["a"]],groups[r["b"]]) for r in eligible if r["different_group"]]
            totals.append(dict(sample=sample,step=step,pairs=len(eligible),stations=len(ids),
                               groups=len({groups[k] for k in ids}),
                               shared_point=sum(r["shared_point"] for r in eligible),
                               disjoint=coast.disjoint(edges)))
    return totals


def compare(xy,cells,active,sites,airports,masks):
    groups = coast.location_groups(xy,cells)
    rows = []
    for a,b in combinations(sorted(xy),2):
        km = distance(xy[a],xy[b])
        if km>50:
            continue
        require(km>0,"Check collocated IDs")
        main,drop,target = (slots(a,b,airports,masks,rule) for rule in ("earlier","drop","target"))
        require(target["hours"]<=drop["hours"]<=main["hours"] and
                target["windows"]<=drop["windows"]<=main["windows"],"Inconsistent clocks")
        rows.append(dict(a=a,b=b,km=f"{km:.2f}",recent=int({a,b}<=active),
                         shared_point=int(cells[a]==cells[b]),different_group=int(groups[a]!=groups[b]),
                         **main,drop_hours=drop["hours"],drop_windows=drop["windows"],
                         target_hours=target["hours"],target_windows=target["windows"],
                         recurring=int(main["windows"]>=12),
                         coverage=int(all(sites[k]["timing"]=="pass" for k in (a,b))),
                         siting=int(all(sites[k]["geography"]=="pass" for k in (a,b)))))
    require(len(rows)==24 and sum(r["recent"] for r in rows)==14,"Changed close pairs")
    rows.sort(key=lambda r:float(r["km"]))
    return dict(sites=list(sites.values()),overlap=rows,counts=count_pairs(rows,groups))


def run():
    require(sha256((HERE/"short_pairs_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Changed design")
    baseline = air.run()
    for name in air.PUBLIC:
        path = HERE/"summary"/("airport_"+("hours" if name=="airports" else name)+".csv")
        require(air.table(baseline,name)==path.read_text(encoding="utf8"),"Changed airport "+name)
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        panel,held,receipts = coast.inputs(db)
        heights,cells = coast.positions(db,panel,held,receipts)
        require(held==baseline["holds"] and cells==baseline["cells"],"Changed identities")
        active = recent(db,panel,held,cells)
        timing = coast.station_hours(db,panel,held,receipts,heights)
        require(digest(timing)==air.MASKS,"Changed original availability")
        masks = air.shifted_masks(db,panel,receipts,heights,timing)
    aligned, = [r["alignment"] for r in baseline["detail"] if r["shift_min"]==0 and r["tolerance_min"]==20]
    airports = {k:r["offsets"] for k,r in aligned.items()}
    sites = {}
    xy = {}
    for k in sorted(cells):
        xy[k] = (panel[k]["lat"],panel[k]["lon"])
        obs = aligned[k] if k in airports else timing[k]
        flags = coast.exclusions(obs,baseline["siting"][k],10)
        temporal = ("coverage","constant")
        sites[k] = dict(station=k,agency=panel[k]["agency"],recent=int(k in active),
                        timing="|".join(x for x in flags if x in temporal) or "pass",
                        geography="|".join(x for x in flags if x not in temporal) or "pass")
    return compare(xy,cells,active,sites,airports,masks)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true",help="Write new aggregate tables only")
    args = parser.parse_args()
    for name,rows in run().items():
        path = HERE/"summary"/("short_pairs_"+name+".csv")
        text = table(rows)
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(text)
        if name=="counts":
            print(text,end="")
