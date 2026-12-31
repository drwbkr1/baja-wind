"""Prior agreement and every reason for a lost road fit. Frozen forecast triples only."""
import argparse
from collections import Counter
from datetime import datetime,timedelta
import json
from math import isclose
import subprocess

import road_followup as follow
from road_followup import HERE, digest, require, save, table, gaps, wind, FIT
from gain_hours import stamp, HOUR, offset, repeat

ROOT = follow.ROOT.parent/"road-history-v1"
DESIGN = "eba3f07d2fb56623c49759c1e4a3bebc27528fa9778e0a8f9067ecea8453270d"
PRIOR = "19222328f3572115b4a9a049c327f0cc674e56f60348724cd9b3cab597e04541"
TABLES = ("reasons","coverage","prediction")
RULES = ("already-comfortable","destination","daytime","general","hours","consistency","worse-day")
METHODS = ("persist","split","previous_direct","previous_road")


def problems(here,away,km):
    require(len(here)==len(away)==5,"Need five dates")
    c = repeat.compare(here,away,km)
    delta = [b[0]-a[0] for a,b in zip(here,away,strict=True)]
    failed = (sum(a[0] for a in here)>=400,sum(b[0] for b in away)<300,
              c["gain"]<15+.05*km,c["general"]<10,c["hours"]<5,
              sum(v>=10 for v in delta)<3,min(delta)<-10)
    reasons = [rule for rule,miss in zip(RULES,failed,strict=True) if miss]
    require(c["wind"]==(not reasons),"Contradictory direct test")
    return reasons,c["gain"]


def coverage(old,current,pair,first):
    if old is None:
        return "missing"
    if stamp(current["init"])-stamp(old["init"])!=12*HOUR:
        return "wrong_issue"
    if stamp(old["fetched"])>=stamp(current["fetched"]):
        return "order"
    for site in pair:
        k = site["id"]
        a,b = old["data"].get(k),current["data"][k]
        if not a or any(a[v]!=b[v] for v in ("lat","lon")):
            return "grid"
        start = datetime.combine(first,datetime.min.time())+offset(site)
        lead,extra = divmod(start-stamp(old["init"]),HOUR)
        if extra or lead<0 or lead+120>old["hours"] or start<=stamp(old["fetched"]):
            return "incomplete"
    return "available"


def inspect(move,r,pool,runs,refs,links):
    i = move["index"]
    pair = [pool[move[k]] for k in ("origin","target")]
    first = datetime.strptime(move["dates"][0],"%b %d, %Y").date()
    old,current,new = runs[i-1] if i else None,runs[i],runs[i+1]
    require(stamp(new["fetched"])>stamp(current["fetched"]) and
            coverage(current,new,pair,first)=="available","Next issue changed")
    def direct(f):
        rows = [repeat.days(f,s,first) for s in pair]
        require(all(rows),"Incomplete comparison")
        return problems(*rows,move["km"])
    status = coverage(old,current,pair,first)
    prior = None
    if status=="available":
        missed,gain = direct(old)
        limit = None if missed else wind.ceiling(gain,move["km"]) or None
        road = r["pair"]
        states = [gaps.state(x,y,limit) for x,y in zip(refs[road],links[road],strict=True)] if limit else None
        status = "direct" if missed else gaps.verdict(states) if states else "no_entry"
        require(status!="missing","Incomplete map on a measured drive")
        prior = dict(miss=missed[0] if missed else None,cap=limit,states=states)
    misses,_ = direct(new)
    require(bool(misses)==(r["result"]=="direct"),"Unexpected reason for a lost fit")
    def daily(f):
        a,b = [repeat.days(f,s,first) for s in pair]
        return [y[0]-x[0] for x,y in zip(a,b,strict=True)]
    days = [dict(date=d,saved=x,gain=y) for d,x,y in
            zip(move["dates"],daily(current),daily(new),strict=True)] if misses else []
    check = dict(prior=prior,misses=misses,days=days)
    return dict(**r,first=first.isoformat(),previous=status,**check),check


def same_day(a,b):
    def category(x):
        return x>=10,x< -10
    return a["date"]==b["date"] and all(isclose(a[k],b[k],abs_tol=1e-8,rel_tol=0) and
        category(a[k])==category(b[k]) for k in ("saved","gain"))


def disjoint(rows):
    # All intervals last exactly five dates, so taking the first available end is optimal.
    free,n = datetime.min,0
    for start in sorted({datetime.fromisoformat(r["first"]) for r in rows}):
        if start>=free:
            free,n = start+timedelta(days=5),n+1
    return n


def flags(r):
    require(r["previous"] in ("direct","no_entry","over",*FIT) and
            r["example"] in ("direct","over",*FIT) and r["result"] in ("direct","no_entry","over",*FIT),
            "Unmatched prediction")
    return dict(persist=False,split=r["example"] not in FIT,
                previous_direct=r["previous"]=="direct",previous_road=r["previous"] not in FIT)


def errors(rows,method):
    matrix = Counter((r["result"] not in FIT,flags(r)[method]) for r in rows)
    return dict(retained=matrix[False,False],false_warning=matrix[False,True],
                missed_loss=matrix[True,False],detected_loss=matrix[True,True],
                errors=matrix[False,True]+matrix[True,False])


def drop(rows,method,key):
    difference = []
    for omit in {r[key] for r in rows}:
        sample = [r for r in rows if r[key]!=omit]
        if sample:
            difference.append(errors(sample,method)["errors"]-errors(sample,"persist")["errors"])
    return (min(difference),max(difference)) if difference else ("","")


def tables(rows):
    reasons,availability,prediction = [],[],[]
    for unit,group in (("cases",rows),("combinations",follow.combine(rows))):
        for rule in RULES:
            selected = [r for r in group if rule in r["misses"]]
            reasons.append(dict(unit=unit,rule=rule,failed=len(selected),
                alone=sum(len(r["misses"])==1 for r in selected)))
        valid = [r for r in group if r["prior"] is not None]
        samples = dict(all=group,direct_failure=[r for r in group if r["misses"]],
                       multiple=[r for r in group if len(r["misses"])>1],
                       road_only=[r for r in group if not r["misses"] and r["result"] not in FIT],
                       matched=valid,unmatched=[r for r in group if r["prior"] is None],
                       added_by_road=[r for r in valid if flags(r)["previous_road"] and
                                      not flags(r)["previous_direct"]])
        for name in sorted({r["previous"] for r in group}):
            samples["prior_"+name] = [r for r in group if r["previous"]==name]
        for name,sample in samples.items():
            availability.append(dict(unit=unit,group=name,total=len(sample),
                losses=sum(r["result"] not in FIT for r in sample),routes=len({r["pair"] for r in sample}),
                issues=len({r["index"] for r in sample}),disjoint_windows=disjoint(sample)))
        for method in METHODS:
            i,j = drop(valid,method,"index")
            a,b = drop(valid,method,"pair")
            prediction.append(dict(unit=unit,method=method,matched=len(valid),**errors(valid,method),
                drop_issue_min=i,drop_issue_max=j,drop_route_min=a,drop_route_max=b))
    return dict(reasons=reasons,coverage=availability,prediction=prediction)


def run():
    require(digest((HERE/"road_history_design.md").read_text(encoding="utf8").encode())==DESIGN,"Design changed")
    frozen = wind.sw.original(follow.ROOT,PRIOR)
    replay = follow.run()
    for k in ("design","prior","calendar","rows",*follow.TABLES):
        require(frozen[k]==replay[k],"Original follow-up changed")
    source,manifest = wind.atlas.inputs()
    require(manifest==wind.sw.original(wind.atlas.ROOT,wind.sw.ATLAS)["files"],"Receipts changed")
    roster = source["sites"]
    pool = {s["id"]:s for s in roster}
    data,refs = gaps.layer.read(gaps.sites.ROOT,roster)
    layers = {}
    gaps.roads.attach(layers,gaps.sites.ROOT,roster)
    gaps.layer.attach(layers,gaps.sites.ROOT,roster)
    moves = wind.sw.original(wind.ROOT,gaps.PRIOR)["moves"]
    jobs,rows,checks = [],[],[]
    for m,r in zip(moves,frozen["rows"],strict=True):
        require(follow.key(r)==(m["index"],m["origin"]+"|"+m["target"],m["wait"],m["scope"]),"Changed trip")
        if r["opening"] not in FIT or r["result"] in follow.SET_ASIDE:
            continue
        require("incomplete" not in (r["result"],r["example"]),"Unresolved road outcome")
        row,check = inspect(m,r,pool,source["runs"],refs,data["links"])
        rows.append(row)
        checks.append(check)
        jobs.append({k:m[k] for k in ("index","origin","target","wait","scope","dates")})
    require(len(rows)==99 and len(follow.combine(rows))==59,"Changed eligible set")
    payload = gaps.encode(dict(**source,layers=layers,jobs=jobs))
    actual = json.loads(subprocess.check_output(["node","road_history.js"],cwd=HERE,input=payload,timeout=120))
    for expected,observed in zip(checks,actual,strict=True):
        require(expected["prior"]==observed["prior"] and expected["misses"]==observed["misses"],
                "Prior preview or next saved check disagrees with hourly reconstruction")
        require(all(same_day(a,b) for a,b in zip(expected["days"],observed["days"],strict=True)),
                "Daily gain or threshold changed")
    code = {**replay["code"],**{k:wind.sw.lh.sha(HERE/k) for k in ("road_history.py","road_history.js")}}
    return dict(design=DESIGN,prior=PRIOR,files=manifest,code=code,rows=rows,**tables(rows))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("road_history_"+k+".csv"):table(report[k]) for k in TABLES}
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
    for text in outputs.values():
        print(text,end="")
