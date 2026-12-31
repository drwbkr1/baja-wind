"""A station-day check of the speed part of the atlas flag. Offline, pre-winter weeks only."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json
from math import fsum, isfinite
import platform
import sqlite3

import collect
from collect import require
import local_hours as lh
from local_hours import HERE, table
import two_hours as two
import week_match as wm

ROOT = lh.ROOT.parent / "day-flag-v1"
DESIGN = "8192fca9e287033de423e58611fd8b30db704f9e12516e1d7ff9ec0c73193865"
FROZEN = "99f9cd925129707723920918f2de8a14e6060340597699773580ac72a64872b4"
INITIAL = "8cbdd010e996d79797725142ac9c337e38b92c0c2780461314eab2fc9c66a7c0"
FOLLOWUP = "3227920717dad412cef8d3940dfe2d6505b670d981c7f33a576596b4f214cb20"
DIRECTION = ("minimum","east","north")
FEATURES = {"speed":("minimum",), "direction":DIRECTION,
            "geography":(*DIRECTION,"hill","sea"), "reverse":(*DIRECTION,"reverse_hill","reverse_sea")}
METHODS = ("never","raw","rate",*FEATURES,"local_rate","local_offset")
ALL = "all"
OMIT = "omit_cabo_pulmo"


def outcome(hours, needed=1):
    """Every hour has at least 'needed' high reports. Bound invalid minutes both ways."""
    require(len(hours)==8 and needed in (1,4,6), "Wrong day or threshold")
    counts = [(h["n"],h["passed"]) for h in hours]
    require(all(type(n) is type(p) is int and 0<=p<=n<=6 for n,p in counts), "Invalid reports")
    if any(6-p < needed for n,p in counts):
        return 0
    if all(n-p >= needed for n,p in counts):
        return 1
    return None


def calendar(rows, weeks):
    """The two regions use different UTC hours in November and December."""
    groups = defaultdict(dict)
    expected = {(w,k,d) for w in weeks for k in lh.SECTORS for d in range(1,6)}
    for r in rows:
        w,k,d,h = (r[key] for key in ("init","station","day","hour"))
        require((w,k,d) in expected and r["sector"]==lh.SECTORS[k] and h in lh.HOURS, "Outside panel")
        shift = 8 if r["sector"]=="north" and w not in lh.TRAIN else 7
        require(r["valid"] == w+timedelta(days=d,hours=shift+h) and r["valid"]<wm.archive.LOCK,
                "Wrong local forecast time")
        group = groups[w,k,d]
        require(h not in group, "Duplicate target")
        group[h] = r
    require(set(groups)==expected and all(len(group)==8 for group in groups.values()), "Incomplete calendar")
    return {key:[group[h] for h in lh.HOURS] for key,group in sorted(groups.items())}


def predictors(day):
    require(len(day)==8 and all(isfinite(h["speed"]) and h["speed"]>=0 for h in day),
            "Invalid daily speed")
    x = {f:fsum(h["x"][f] for h in day)/8 for f in
         ("east","north","hill","sea","reverse_hill","reverse_sea")}
    require(all(isfinite(v) for v in x.values()),"Invalid daily feature")
    return dict(minimum=min(h["speed"] for h in day), **x)


def complete(day):
    return all(h["n"]==6 for h in day)


def estimate(rows):
    require(rows and all(r["y"] in (0,1) for r in rows), "Missing training class label")
    events = sum(r["y"] for r in rows)
    return dict(n=len(rows),events=events,rate=events/len(rows))


def fit(train, previous):
    rows = [dict(station=k,x=predictors(day),y=outcome(day))
            for (_,k,_),day in calendar(train,lh.TRAIN).items() if complete(day)]
    local = {k:dict(**estimate([r for r in rows if r["station"]==k]),
                    offset=previous["local"][k]["offset"]) for k in lh.SECTORS}
    folds = {}
    for sector in lh.CLOCKS:
        folds[sector] = {}
        for variant in ([ALL,OMIT] if sector=="north" else [ALL]):
            donors = sorted(k for k,s in lh.SECTORS.items() if s!=sector and
                            (variant==ALL or k!="CABOPULMO"))
            group = [r for r in rows if r["station"] in donors]
            require(len(donors)>=2 and {r["station"] for r in group}==set(donors),"Missing donor")
            stats = estimate(group)
            models = {m:lh.logistic(group,features) for m,features in FEATURES.items()} if 0<stats["rate"]<1 else {}
            folds[sector][variant] = dict(donors=donors,**stats,fits=models)
    return dict(local=local,folds=folds)


def predict(day, model):
    require(all(not {"n","passed","mean","y","observed"}.intersection(r) for r in day),
            "Observation in prediction data")
    x = predictors(day)
    first = day[0]
    k,sector = first["station"],first["sector"]
    local = model["local"][k]
    scores = {}
    for variant,fold in model["folds"][sector].items():
        require(all(lh.SECTORS[s]!=sector for s in fold["donors"]), "Target leakage")
        p = dict(never=0,raw=int(x["minimum"]>lh.LIMIT),rate=fold["rate"],
                 local_rate=local["rate"],local_offset=int(x["minimum"]+local["offset"]>lh.LIMIT))
        for method in FEATURES:
            p[method] = lh.predict(fold["fits"][method],x) if fold["fits"] else None
        require(all(v is None or 0<=v<=1 for v in p.values()), "Invalid probability")
        for name in ("raw","local_offset"):
            require(p[name] == int(all(h["prob"][name]==0 for h in day)), "Hourly threshold mismatch")
        scores[variant] = p
    return dict(station=k, sector=sector, init=first["init"], day=first["day"],
                start=first["valid"], x=x, scores=scores)


def prepare(db):
    plan = (HERE/"day_flag_design.md").read_text(encoding="utf8")
    require(sha256(plan.encode()).hexdigest()==DESIGN,"Study design changed")
    forecasts, trips, meta = wm.prepare(db)
    require(two.digest([forecasts,trips])==meta["prediction_digest"]==wm.FROZEN, "Original forecasts changed")
    _,train,fits,_,receipts,_,_ = lh.prepare()
    require(two.projection(train,"station valid n passed speed angle x mean")==two.TRAINING and
            receipts==meta["pilot"] and fits==meta["models"], "Training inputs changed")
    model = fit(train,fits["six"])
    predicted = {key:predict(day, model) for key,day in calendar(forecasts,wm.WEEKS).items()}
    frozen = two.digest([model,list(predicted.values())])
    return forecasts,predicted,model,meta,frozen


def join(predicted, hours):
    observed = calendar(hours,wm.WEEKS)
    require(set(predicted)==set(observed),"Missing station day")
    rows = []
    for key,day in observed.items():
        prior = predicted[key]
        require((prior["init"],prior["station"],prior["day"])==key and prior["start"]==day[0]["valid"]
                and predictors(day)==prior["x"],"Forecast changed at verification")
        rows.append(dict(**prior, y=outcome(day), readings=sum(h["n"] for h in day),
                         four=outcome(day,4), six=outcome(day,6),
                         high=[h["n"]-h["passed"] for h in day], n=[h["n"] for h in day]))
    return rows


def counts(pairs):
    """Each tuple is (probability of the event, reported event or None)."""
    n = len(pairs)
    events = sum(y==1 for _,y in pairs)
    unknown = sum(y is None for _,y in pairs)
    used = [(p,y) for p,y in pairs if p is not None]
    labels = [(p,y) for p,y in used if y is not None]
    voted = Counter((p>=.5,y) for p,y in used)
    return dict(days=n,events=events,unknown=unknown,withheld=n-len(used),
                flags=sum(p>=.5 for p,_ in used),hit=voted[True,1],false_flag=voted[True,0],
                missed=voted[False,1],correct_clear=voted[False,0],
                unknown_flag=voted[True,None],unknown_clear=voted[False,None],
                scored=len(labels),brier=fsum((p-y)**2 for p,y in labels)/len(labels) if labels else None)


def compare(triples):
    """Difference in loss, new minus old. A missing day has ONE label in both methods."""
    deltas,low,high = [],[],[]
    added = removed = 0
    for a,b,y in triples:
        if a is None or b is None:
            continue
        added += a<.5<=b
        removed += b<.5<=a
        values = [(b-v)**2-(a-v)**2 for v in ((0,1) if y is None else (y,))]
        if y is not None:
            deltas.append(values[0])
        low.append(min(values))
        high.append(max(values))
    def mean(xs):
        return fsum(xs)/len(xs) if xs else None
    return dict(days=len(triples),paired=len(low),known=len(deltas),added=added,removed=removed,
                change=mean(deltas),low=mean(low),high=mean(high))


def stay(days):
    """One station in one forecast. Resolve only what the five dates can prove."""
    require(len(days)==5,"Need five dates")
    flagged = [y for call,y in days if call]
    if 1 in flagged:
        return "same"
    if None in flagged:
        return "flag_unknown"
    if any(y==1 for _,y in days):
        return "other" if flagged else "missed"
    if any(y is None for _,y in days):
        return "event_unknown" if flagged else "clear_unknown"
    return "false_flag" if flagged else "correct_clear"


def correction(group):
    """Count one error per wrong flag, using the same missing label on each side."""
    totals = Counter()
    for r in group:
        y = r["y"]
        p = r["scores"][ALL]
        a,b = p["raw"],p["local_offset"]
        require(a in (0,1) and b in (0,1) and y in (0,1,None), "Non-binary correction")
        if y is None:
            totals["unknown"] += 1
            totals["changed_unknown"] += a!=b
        else:
            totals["old"] += a!=y
            totals["new"] += b!=y
            totals["fixed"] += a!=y and b==y
            totals["broke"] += a==y and b!=y
    change = totals["new"]-totals["old"]
    return dict(days=len(group),unknown=totals["unknown"],raw_errors=totals["old"],
                adjusted_errors=totals["new"],fixed=totals["fixed"],added_errors=totals["broke"],
                changed_unknown=totals["changed_unknown"],change=change,
                low=change-totals["changed_unknown"],high=change+totals["changed_unknown"])


def leave_out(rows):
    followup = (HERE/"day_flag_followup.md").read_text(encoding="utf8")
    require(sha256(followup.encode()).hexdigest()==FOLLOWUP,"Follow-up changed")
    out = [dict(sample=ALL,station=ALL,**correction(rows))]
    for k in sorted(lh.SECTORS):
        for name in ("only","without"):
            group = [r for r in rows if (r["station"]==k)==(name=="only")]
            out.append(dict(sample=name,station=k,**correction(group)))
    return out


def views(rows):
    for issue in (ALL,*wm.WEEKS):
        for sector in wm.SECTORS:
            selected = [r for r in rows if (issue==ALL or r["init"]==issue)
                        and (sector==ALL or r["sector"]==sector)]
            for donors in ([ALL,OMIT] if sector=="north" else [ALL]):
                yield dict(issue=ALL if issue==ALL else str(issue.date()),sector=sector,donors=donors),selected


def summarize(rows):
    methods,changes,sampling,stays = [],[],[],[]
    for tags,group in views(rows):
        variant = tags["donors"]
        for m in METHODS:
            pairs = [(r["scores"][variant][m],r["y"]) for r in group]
            methods.append(dict(**tags,method=m,**counts(pairs)))
        for a,b in [("direction","geography"),("speed","direction"),("direction","reverse")]:
            triples = [(r["scores"][variant][a],r["scores"][variant][b],r["y"]) for r in group]
            changes.append(dict(**tags,old=a,new=b,**compare(triples)))
    for k in (ALL,*sorted(lh.SECTORS)):
        group = [r for r in rows if k==ALL or r["station"]==k]
        for needed,field in [(1,"y"),(4,"four"),(6,"six")]:
            for full in ([False,True] if needed==1 else [True]):
                subset = [r for r in group if not full or r["readings"]==48]
                pairs = [(r["scores"][ALL]["raw"],r[field]) for r in subset]
                sampling.append(dict(station=k,complete_only=int(full),needed=needed,
                                     readings=sum(r["readings"] for r in subset),**counts(pairs)))
        windows = defaultdict(list)
        for r in group:
            windows[r["station"],r["init"]].append((r["scores"][ALL]["raw"],r["y"]))
        categories = ("same","other","flag_unknown","event_unknown","false_flag","missed",
                      "correct_clear","clear_unknown")
        c = Counter(stay(days) for days in windows.values())
        require(sum(c[t] for t in categories)==len(windows),"Uncounted stay")
        stays.append(dict(station=k,stays=len(windows),**{t:c[t] for t in categories}))
    return dict(methods=methods,changes=changes,sampling=sampling,stays=stays)


def run():
    import numpy
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        source,predicted,model,meta,frozen = prepare(db)
        require(frozen==FROZEN,"Predictions changed before joining reports")
        hours = wm.outcomes(db,source,meta)
        rows = join(predicted,hours)
        require(two.digest([model,list(predicted.values())])==FROZEN,"Predictions changed during verification")
    sources = ("day_flag.py","week_match.py","two_hours.py","start_update.py","local_hours.py",
               "exposure_study.py","exposure.py","acquire.py","sampling.py","collect.py","prospective.py",
               "exposure_sources.py","wind.js","evaluate.py","paired_errors.py","move_study.py","stability.py")
    tables = summarize(rows)
    require(two.digest(tables)==INITIAL, "Original tables changed")
    tables["local"] = leave_out(rows)
    details = dict(design=DESIGN,frozen=frozen,previous=meta,model=model,rows=rows,
                   initial=INITIAL,followup=FOLLOWUP,
                   observations=two.projection(hours,"station valid n passed"),
                   files={k:lh.sha(HERE/k) for k in sources},python=platform.python_version(),
                   numpy=numpy.__version__,tables=tables)
    return json.loads(json.dumps(details,default=two.encode,allow_nan=False))


def artifacts(report):
    return {"day_flag_"+k+".csv":table(rows) for k,rows in report["tables"].items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    for name,data in artifacts(report).items():
        path = HERE/"summary"/name
        if args.verify or (args.save and path.exists()):
            require(path.read_text(encoding="utf8")==data, "Changed table "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as out:
                out.write(data)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        lh.stability.save(ROOT,report)
    for rows in report["tables"].values():
        print(table([r for r in rows if all(r.get(k,ALL)==ALL for k in ("station","sector","issue"))]),end="")


if __name__=="__main__":
    main()
