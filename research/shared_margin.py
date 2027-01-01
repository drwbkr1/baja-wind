"""Three-hour start choices and forecast margins at the six autumn stations. Offline only."""
import argparse
from collections import Counter
from datetime import timedelta
from hashlib import sha256
import json
import platform
from statistics import mean

from collect import require
import shared_start as original
from shared_start import HERE, SETUPS, lh, prior, two

DESIGN = "35bd2b5bd307eaf2532e3f2be291ec533c00fe254b589d4b88167656b135e438"
ROOT = lh.ROOT.parent/"shared-margin-v1"
METHODS = ("first","widest","latest","last")
FOLDS = ("sector","station")
BINS = ("both","latest")
CHOICES = "6a698e796d5dccbf5071f8da224c90beee3a58101f3d5665cf43cb2f7315e77f"
ESTIMATES = "d4b03e4694e157fadb58b25b05d7fd540546f9925ca75262ddd264f99ce703e4"


def options(a,b,ready):
    """Use only starts the original comparison offered in both issues."""
    shared = sorted(set(original.starts(a,ready)) & set(original.starts(b,ready)))
    def peak(v,h):
        return max(v[h-9:h-6])
    latest = {h:peak(b,h) for h in shared}
    both = {h:max(peak(a,h),latest[h]) for h in shared}
    first = min(shared,default=None)
    def lowest(wind):
        return min(shared,key=lambda h:(wind[h],h),default=None)
    return dict(hours=dict(first=first,widest=lowest(both),latest=lowest(latest),last=max(shared,default=None)),
                margin={name:9-values[first] if shared else None
                        for name,values in (("both",both),("latest",latest))})


def prepare():
    require(sha256((HERE/"shared_margin_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Changed margin design")
    plans,test,sources = original.prepare()
    require(two.digest(plans)==original.SELECTIONS,"Original choices changed")
    daily = {(d[0]["station"],d[0]["valid"]):[r["speed"] for r in d] for d in two.days(test,two.TEST)}
    updates,history = prior.load_updates(lh.sources()[0])
    require(history==sources["history"],"Update receipts changed")
    choices = []
    for p in plans:
        k,t = p["station"],p["first"]
        init = t.replace(hour=0)
        require(t.date().isoformat()==p["date"] and t==prior.dates(init,k)[2],"Clock mismatch")
        latest = prior.speeds(updates[init][k],init,t)
        opts = options(daily[k,t],latest,p["setup"])
        require(opts["hours"]["first"]==p["both"] and
                all(h in p["shared"] if p["shared"] else h is None for h in opts["hours"].values()),
                "Start outside the original offers")
        choices.append(dict(**p,sector=lh.SECTORS[k],**opts))
    return choices,test,sources


def training_data(test,sources):
    """Select only the earlier minutes. Do not use the December outcomes for any fit."""
    values = {}
    for k in lh.SECTORS:
        hours = [r["valid"] for r in test if r["station"]==k and r["init"] in lh.ISSUES]
        minutes = {h+timedelta(minutes=10*i) for h in hours for i in range(6)}
        require(len(minutes)==15*48 and max(minutes)<min(lh.EXTENSION),"Training dates changed")
        path = lh.study.PILOT/(k+".csv")
        require(lh.sha(path)==sources["receipts"][path.name]["sha256"],"Changed training reports")
        with path.open(encoding="utf-8-sig",newline="") as f:
            speeds = lh.read_minutes(f,minutes)
        for h in hours:
            seq = [speeds.get(h+timedelta(minutes=10*i)) for i in range(6)]
            values[k,h] = [None if x is None else int(x<=9) for x in seq]
    return values


def match(p,values):
    samples = [v for i in range(8) for v in values[p["station"],p["first"]+i*prior.HOUR]]
    require(len(samples)==48 and all(v in (None,0,1) for v in samples),"Invalid station schedule")
    outcomes = {}
    excess = []
    for method,h in p["hours"].items():
        if h is None:
            outcomes[method] = None
            continue
        i = 6*(h-9)
        window = samples[i:i+18]
        require(len(window)==18,"Incomplete window")
        outcomes[method] = two.event(window)
        if method=="first":
            excess = [p["first"]+timedelta(minutes=10*(i+j)) for j,v in enumerate(window) if v==0]
    return dict(**p,outcomes=outcomes,excess=excess)


def rate(rows):
    require(rows,"No donors")
    return (1+sum(r["outcomes"]["first"]==0 for r in rows))/(2+len(rows))


def fit(train,p):
    require("outcomes" not in p and p["period"]=="extension" and
            all(r["period"]=="development" and r["date"]<p["date"] for r in train),
            "Mixed fit and evaluation")
    if p["hours"]["first"] is None:
        return {}
    rows = [r for r in train if r["setup"]==p["setup"] and r["hours"]["first"] is not None
            and r["outcomes"]["first"] is not None]
    result = {}
    for field in FOLDS:
        donors = [r for r in rows if r[field]!=p[field]]
        require(all(r["station"]!=p["station"] for r in donors),"Spatial overlap")
        base = rate(donors)
        result[field+"_base"] = [base,len(donors)]
        for name in BINS:
            group = [r for r in donors if (r["margin"][name]>=1)==(p["margin"][name]>=1)]
            count = sum(r["outcomes"]["first"]==0 for r in group)
            result[field+"_"+name] = [(count+5*base)/(len(group)+5),len(group)]
    local = [r for r in rows if r["station"]==p["station"]]
    result["history"] = [rate(local),len(local)]
    return result


def predict(rows,test,sources):
    observed = training_data(test,sources)
    training = [match(p,observed) for p in rows if p["period"]=="development"]
    require(len(training)==180,"Incomplete training weeks")
    predictions = [dict(**p,estimates=fit(training,p)) for p in rows if p["period"]=="extension"]
    require(len(predictions)==120,"Incomplete later weeks")
    return training,predictions


def paired(group,method):
    c = dict.fromkeys(("offers","success","failure","unknown","abstain","delayed","hours_later",
                       "helped","hurt","tie","unresolved","low","high"),0)
    for row in group:
        a,b = row["hours"]["first"],row["hours"][method]
        if a is None:
            require(b is None,"Changed offer set")
            c["abstain"] += 1
            continue
        c["offers"] += 1
        first,now = row["outcomes"]["first"],row["outcomes"][method]
        c[{1:"success",0:"failure",None:"unknown"}[now]] += 1
        if a==b:
            require(first==now,"Same window has different outcomes")
            continue
        require(b>a,"Earlier than first offer")
        c["delayed"] += 1
        c["hours_later"] += b-a
        c["unresolved" if None in (first,now) else "helped" if now>first else "hurt" if now<first else "tie"] += 1
        c["low"] += int(now==1)-int(first!=0)
        c["high"] += int(now!=0)-int(first==1)
    require(c["delayed"]==sum(c[k] for k in ("helped","hurt","tie","unresolved")) and
            len(group)==c["offers"]+c["abstain"]==c["success"]+c["failure"]+c["unknown"]+c["abstain"],
            "Inconsistent choices")
    return dict(method=method,days=len(group),**c)


def recurrence(group):
    """Count recorded co-occurrences. Lack of a match is not evidence of a local cause."""
    dates = {r["date"] for r in group}
    failed = [r for r in group if r["outcomes"]["first"]==0]
    by_date = Counter(r["date"] for r in failed)
    unresolved = {r["date"] for r in group if r["hours"]["first"] is not None and
                  r["outcomes"]["first"] is None}
    recurring = {r["station"] for r in failed if any(s["station"]==r["station"] and
                 s["issue"]!=r["issue"] and s["date"]!=r["date"] for s in failed)}
    same = [r for r in failed if by_date[r["date"]]>1]
    together = [r for r in same if any(r["station"]!=s["station"] and r["date"]==s["date"]
                and set(r["excess"]).intersection(s["excess"]) for s in failed)]
    def repeated(rows):
        return sum(r["station"] in recurring for r in rows)
    return dict(dates=len(dates),one=sum(n==1 for n in by_date.values()),
                multiple=sum(n>1 for n in by_date.values()),uncertain_dates=len(unresolved),
                failed=len(failed),stations=len({r["station"] for r in failed}),
                repeat_stations=len(recurring),repeat_failures=repeated(failed),
                same_date=len(same),same_minute=len(together),
                repeat_and_date=repeated(same),repeat_and_minute=repeated(together))


def risk(group,method):
    ref = "station_base" if method.startswith("station_") else "sector_base"
    losses,reference,low,high = [],[],[],[]
    unsupported = 0
    for r in group:
        if r["hours"]["first"] is None:
            continue
        p,n = r["estimates"][method]
        base = r["estimates"][ref][0]
        require(0<=p<=1 and 0<=base<=1 and n>=0,"Invalid probability")
        unsupported += n==0
        met = r["outcomes"]["first"]
        choices = [0,1] if met is None else [1-met]
        differences = [(y-p)**2-(y-base)**2 for y in choices]
        low.append(min(differences))
        high.append(max(differences))
        if met is not None:
            losses.append((1-met-p)**2)
            reference.append((1-met-base)**2)
    avg = lambda xs: mean(xs) if xs else None
    return dict(method=method,reference=ref,offers=len(low),resolved=len(losses),empty=unsupported,
                brier=avg(losses),baseline=avg(reference),low=avg(low),high=avg(high))


def outputs(rows):
    tables = {k:[] for k in ("choices","events","risk","bands")}
    for period in ("extension","development"):
        for setup in SETUPS:
            part = [r for r in rows if r["period"]==period and r["setup"]==setup]
            fields = dict(period=period,setup=setup)
            tables["events"].append(dict(**fields,**recurrence(part)))
            groups = [("all","all",part)]
            for issue in sorted({r["issue"] for r in part}):
                groups.append((issue,"all",[r for r in part if r["issue"]==issue]))
            for k in sorted(lh.SECTORS):
                groups.append(("all",k,[r for r in part if r["station"]==k]))
            for issue,k,group in groups:
                keys = dict(**fields,issue=issue,station=k)
                for method in METHODS:
                    tables["choices"].append(dict(**keys,**paired(group,method)))
                for field in BINS:
                    for wide in (False,True):
                        counts = Counter(r["outcomes"]["first"] for r in group if r["both"] is not None
                                         and (r["margin"][field]>=1)==wide)
                        tables["bands"].append(dict(**keys,wind=field,at_least_one=int(wide),
                            offers=sum(counts.values()),success=counts[1],failure=counts[0],unknown=counts[None]))
                if period=="extension":
                    for name in [f+"_"+m for f in FOLDS for m in ("base",*BINS)]+["history"]:
                        tables["risk"].append(dict(**keys,**risk(group,name)))
    require([len(t) for t in tables.values()]==[152,4,126,152],"Missing summary")
    return tables


def run():
    plans,test,sources = prepare()
    require(two.digest(plans)==CHOICES,"Changed starts before fitting")
    train,predictions = predict(plans,test,sources)
    require(two.digest(predictions)==ESTIMATES,"Changed predictions before scoring")
    values = two.readings(test,sources["receipts"])
    require(train==[match(p,values) for p in plans if p["period"]=="development"],
            "Different training observations")
    later = [match(p,values) for p in predictions]
    require(two.digest(predictions)==ESTIMATES and two.digest(plans)==CHOICES,"Forecast changed during scoring")
    reference = original.run()
    require(lh.table(reference["results"])==original.OUTPUT.read_text(encoding="utf8"),"Previous counts changed")
    rows = train+later
    order = lambda r:(r["station"],r["date"],r["setup"])
    for row,old in zip(sorted(rows,key=order),sorted(reference["decisions"],key=order),strict=True):
        require(order(row)==order(old) and row["hours"]["first"]==old["both"] and
                row["outcomes"]["first"]==old["outcomes"]["both"]["met"],"Different original date or outcome")
    hashes = {**reference["hashes"],"shared_margin.py":lh.sha(HERE/"shared_margin.py")}
    return dict(design=DESIGN,choices=CHOICES,estimates=ESTIMATES,python=platform.python_version(),
                sources=sources,hashes=hashes,results=outputs(rows),
                decisions=json.loads(json.dumps(rows,default=two.encode)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    for name,rows in report["results"].items():
        path = HERE/"summary"/("shared_margin_"+name+".csv")
        content = lh.table(rows)
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==content,"Changed "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(content)
        print(lh.table([r for r in rows if r.get("station","all")==r.get("issue","all")=="all"]),end="")
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        lh.stability.save(ROOT,report)
