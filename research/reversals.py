"""Can Monday wind forecasts identify when to leave the usual station? Development data only."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
from itertools import permutations
import json
from math import fsum
import platform
import sqlite3

import collect
from collect import require
import local_hours as lh
from local_hours import HERE, table
import outing
import start_update as archive
import two_hours as two
import week_match as wm

ROOT = lh.ROOT.parent / "reversals-v1"
DESIGN = "4c6033148bd9a10679b721812c3483816125c68c813f844675a5b7ebc82f08a9"
FROZEN = "b315d95ccbee7ed0bac46f1c6423cbf6027abc80a4e633ceb46fa025e376e718"
METHODS = ("stay", *two.DRIVES[2:])
RULES = ("count", "sum")
STEP = timedelta(minutes=10)


def rank(matched, skip=None):
    """One complete October pair per date. A tied order leaves no usual endpoint."""
    dates = [(a,b) for week,a,b in matched if week != skip]
    gap = sum(b-a for a,b in dates)
    order = 0 if len(dates)<10 else (gap>0)-(gap<0)
    return dict(dates=len(dates), gap=gap, order=order)


def history(train, pairs):
    data = defaultdict(dict)
    for group in two.days(train,lh.TRAIN):
        a,b = group[3:5]
        require(a["hour"]==12 and b["hour"]==13, "Wrong local window")
        if a["n"]==b["n"]==6:
            data[a["station"]][a["init"],a["day"]] = int(a["passed"]+b["passed"]==12)
    ranks = []
    for a,b,_ in pairs:
        overlap = sorted(data[a].keys() & data[b].keys())
        matched = [(t,data[a][t,d],data[b][t,d]) for t,d in overlap]
        full = rank(matched)
        leave = [rank(matched,t) for t in lh.TRAIN]
        ranks.append(dict(a=a,b=b,sector=lh.SECTORS[a],full=full,leave=leave,matched=matched))
    return ranks


def predict(a,b,model):
    require(a["hour"]==12 and a["init"] in wm.WEEKS and
            all(not {"n","passed","mean","y","readings","labels"}.intersection(r) for r in (a,b)),
            "Invalid prediction input")
    x = two.features(a,b)
    k,s = a["station"],a["sector"]
    fold,local = model["folds"][s]["all"],model["local"][k]
    require(lh.SECTORS[k]==s and len(fold["donors"])>=2 and
            all(lh.SECTORS[v]!=s for v in fold["donors"]), "Invalid training fold")
    p = dict(raw=int(x["peak"]<=lh.LIMIT), donor_rate=fold["rate"][3],
             local_rate=local["rate"][3], local_offset=int(x["peak"]+local["offset"]<=lh.LIMIT))
    p.update({m:lh.predict(f,x) for m,f in fold["fits"].items()})
    require(set(p)==set(METHODS[1:]) and all(0<=v<=1 for v in p.values()), "Invalid scores")
    return dict(init=a["init"],station=k,day=a["day"],valid=a["valid"],x=x,scores=p)


def calls(home,away):
    require(len(home)==len(away)==5 and all(0<=p<=1 for p in home+away), "Invalid dates")
    return dict(count=sum(p>=.5 for p in away)>sum(p>=.5 for p in home),
                sum=fsum([*away,*(-p for p in home)])>=1)


def choices(rows, ranks):
    idx = {(r["init"],r["station"],r["day"]):r for r in rows}
    require(len(idx)==len(rows) and set(idx)=={(t,k,d) for t in wm.WEEKS for k in lh.SECTORS
            for d in range(1,6)}, "Changed prediction calendar")
    cases = []
    for r in ranks:
        order = r["full"]["order"]
        if not order:
            continue
        a,b = (r["a"],r["b"]) if order<0 else (r["b"],r["a"])
        for t in wm.WEEKS:
            def values(k,m):
                return [idx[t,k,d]["scores"][m] for d in range(1,6)]
            decisions = {"stay":dict.fromkeys(RULES,False)}
            decisions.update({m:calls(values(a,m),values(b,m)) for m in METHODS[1:]})
            cases.append(dict(init=t,origin=a,target=b,sector=r["sector"],start=12,calls=decisions))
    require(cases and len(cases)==len({(c["init"],frozenset((c["origin"],c["target"])))
                                      for c in cases}), "Missing or duplicate comparisons")
    return cases


def prepare(db):
    for name,expected in (("reversals_design.md",DESIGN),("outing_design.md",outing.PLAN),
                          ("two_hours_design.md",two.DESIGN)):
        require(sha256((HERE/name).read_text(encoding="utf8").encode()).hexdigest()==expected,
                "Design changed")
    hours,_,meta = wm.prepare(db)
    require(meta["prediction_digest"]==wm.FROZEN, "Changed six-week forecast source")
    test,train,_,pairs,receipts,_,_ = lh.prepare()
    require(receipts==meta["pilot"] and test==[r for r in hours if r["init"]!=wm.LAST] and
            two.projection(train,"station valid n passed speed angle x mean")==two.TRAINING,
            "Changed inputs")
    model = two.fit(train)
    earlier = [two.predict(group,model) for group in two.days(test,two.TEST)]
    old = outing.choose(earlier,list(two.trips(earlier,pairs)))
    require(two.digest(old)==outing.FROZEN, "Changed original choices")
    prior = {(r["init"],r["station"],r["day"]):r["results"]["all"]["scores"] for r in earlier}
    previous = {(r["init"],r["origin"],r["target"]):r["fixed"] for r in old if r["start"]==12}
    by_time = {(r["init"],r["station"],r["day"],r["hour"]):r for r in hours}
    rows = []
    for t in wm.WEEKS:
        for k in lh.SECTORS:
            for d in range(1,6):
                row = predict(by_time[t,k,d,12],by_time[t,k,d,13],model)
                if t!=wm.LAST:
                    require(all(prior[t,k,d][m][3]==p for m,p in row["scores"].items()),
                            "Earlier noon forecasts changed")
                rows.append(row)
    ranks = history(train,pairs)
    cases = choices(rows,ranks)
    for c in cases:
        if c["init"]!=wm.LAST:
            original = previous[c["init"],c["origin"],c["target"]]
            require(all(original[m]==c["calls"][m]["count"] for m in METHODS),
                    "Noon decisions changed")
    return dict(rows=rows,cases=cases,ranks=ranks,model=model),test,meta


def database():
    return sqlite3.connect((collect.HOME/"wind.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)


def verify_dates(db, panel, test, meta):
    """Evaluate each station-date once, even when it appears in multiple comparisons."""
    require(two.digest(panel)==FROZEN, "Choices differ before verification")
    historical = two.readings(test,meta["pilot"])
    targets = defaultdict(set)
    for r in panel["rows"]:
        if r["init"]==wm.LAST:
            targets[r["station"]].update(r["valid"]+i*STEP for i in range(12))
    latest = archive.scheduled_reports(db,meta["inputs"],collect.roster(db),targets)
    require(len(latest)==360, "Wrong number of receipt targets")
    readings,observed = [],{}
    for r in panel["rows"]:
        t,k,d,noon = (r[key] for key in ("init","station","day","valid"))
        if t==wm.LAST:
            flags = [latest[k,noon+i*STEP] for i in range(12)]
        else:
            flags = historical[k,noon]+historical[k,noon+6*STEP]
        label = two.event(flags)
        require(t==wm.LAST or label is not None, "Incomplete timing check")
        observed[t,k,d,12] = label
        readings.append(dict(init=t,station=k,day=d,flags=flags,label=label))
    require(two.digest(panel)==FROZEN and len(observed)==180, "Changed verification panel")
    return readings,observed


def outcome(lo,hi):
    require(lo<=hi, "Reversed interval")
    if lo>0:
        return "better"
    if hi<0:
        return "worse"
    return "tied" if lo==hi else "unknown"


def summary(group, observed, method, rule):
    active = Counter()
    counts = Counter()
    winning,hit = set(),set()
    for c in group:
        w = outing.weights(c)
        status = outcome(*outing.bounds(w,observed))
        counts[status] += 1
        pair = c["origin"],c["target"]
        if status=="better":
            winning.add(pair)
        if c["calls"][method][rule]:
            active.update(w)
            counts["moves"] += 1
            counts["move_"+status] += 1
            if status=="better":
                hit.add(pair)
    lo,hi = outing.bounds(active,observed)
    fields = ("better","tied","worse","unknown","moves","move_better","move_tied",
              "move_worse","move_unknown")
    return dict(method=method,rule=rule,choices=len(group),**{k:counts[k] for k in fields},
                missed=counts["better"]-counts["move_better"],pairs_better=len(winning),
                pairs_hit=len(hit),low=lo,high=hi)


def timing(cases, observed, method, rule, weeks):
    """Move every prediction for one week together. Keep both places and all labels fixed."""
    gains = Counter()
    for c in cases:
        if c["calls"][method][rule]:
            for t in weeks:
                lo,hi = outing.bounds(outing.weights(dict(c,init=t)),observed)
                require(lo==hi, "Unresolved timing outcome")
                gains[c["init"],t] += lo
    totals = [sum(gains[t,u] for t,u in zip(weeks,order)) for order in permutations(weeks)]
    actual = totals[0]
    return dict(method=method,rule=rule,actual=actual,minimum=min(totals),maximum=max(totals),
                below=sum(v<actual for v in totals),equal=totals.count(actual),
                above=sum(v>actual for v in totals))


def results(panel, observed):
    rows,checks,training = [],[],[]
    for sector in wm.SECTORS:
        ranks = [r for r in panel["ranks"] if sector in ("all",r["sector"])]
        gaps = [r["full"]["dates"] for r in ranks]
        sensitivity = Counter("undecided" if not s["order"] else
                              "same" if s["order"]==r["full"]["order"] else "opposite"
                              for r in ranks if r["full"]["order"] for s in r["leave"])
        training.append(dict(sector=sector,pairs=len(ranks),ranked=sum(bool(r["full"]["order"]) for r in ranks),
                             min_dates=min(gaps),max_dates=max(gaps),same=sensitivity["same"],
                             opposite=sensitivity["opposite"],undecided=sensitivity["undecided"]))
        periods = [("five",two.TEST),("earlier",lh.ISSUES),("main",lh.EXTENSION)]
        periods.extend((str(t.date()),[t]) for t in wm.WEEKS)
        for period,weeks in periods:
            group = [c for c in panel["cases"] if c["init"] in weeks and sector in ("all",c["sector"])]
            for m in METHODS:
                for rule in RULES:
                    row = summary(group,observed,m,rule)
                    rows.append(dict(period=period,sector=sector,**row))
                    if period=="five":
                        check = timing(group,observed,m,rule,weeks)
                        require(row["low"]==row["high"]==check["actual"], "Timing result disagrees")
                        checks.append(dict(sector=sector,**check))
    return dict(reversals=rows,reversals_timing=checks,reversals_history=training)


def run():
    import numpy
    with closing(database()) as db:
        db.execute("BEGIN")
        panel,test,meta = prepare(db)
        readings,observed = verify_dates(db,panel,test,meta)
    tables = results(panel,observed)
    sources = ("reversals.py","outing.py","week_match.py","start_update.py","two_hours.py",
               "local_hours.py","wind.js","prospective.py","paired_errors.py","evaluate.py",
               "sampling.py","collect.py","acquire.py","exposure_sources.py","exposure.py",
               "exposure_study.py","move_study.py","stability.py")
    evidence = json.loads(json.dumps(dict(**panel,readings=readings),default=two.encode))
    return dict(**evidence,metadata=meta,design=DESIGN,binding=FROZEN,tables=tables,
                python=platform.python_version(),numpy=numpy.__version__,
                hashes={k:lh.sha(HERE/k) for k in sources})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    for name,rows in report["tables"].items():
        path = HERE/"summary"/(name+".csv")
        content = table(rows)
        if args.verify or (args.save and path.exists()):
            require(path.read_text(encoding="utf8")==content, "Changed table "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(content)
    if args.save:
        ROOT.mkdir(exist_ok=True,parents=True)
        print("Private replay",lh.stability.save(ROOT,report).name)
    print(table([r for r in report["tables"]["reversals"] if r["sector"]=="all"
                 and r["method"]=="raw" and r["rule"]=="count"]),end="")
