"""Bearing controls for the autumn station study. No live recommendations or winter outcomes."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
from math import atan2, degrees, fsum, isclose
import platform
import sqlite3
from statistics import mean

import exposure
import gain_evidence as evidence
from gain_evidence import HERE, HOME, lh, parent, require, save, table, two

ROOT = evidence.ROOT.parent/"bearing-control-v1"
DESIGN = "3fd10b52275e9f896054f891c6faf159a8791e1764916f6d00de496a2117396a"
PREVIOUS = "21e26d16d9d61396e86c65f2fc99d4ecae55f6d29d88c09fc87ea8f4e011342d"
TABLES = ("scores","groups","drives")
FOCUS = ("speed","direction","geography","reverse","local_rate")
BASE = tuple(k for k in lh.METHODS if k not in ("geography","reverse"))
TURNS = {("geography" if i==0 else "reverse" if i==8 else "turn_"+str(i)): (i,("hill","sea"))
         for i in range(16)}
TURNS.update({k+"_"+str(i):(i,(k,)) for k in ("hill","sea") for i in (0,8)})
METHODS = (*BASE,*TURNS)
ISSUES = ("monday","tuesday")


def compass(angle,step):
    """Nearest sector, clockwise ties. Shift only the lookup on the static profile."""
    require(0<=angle<=360 and type(step) is int and 0<=step<16,"Invalid angle or turn")
    return (int((angle+11.25)//22.5)+step)%16


def geography(rows,profiles):
    result = []
    for r in rows:
        x = r["x"]
        s = r["speed"]
        require(x["speed"]==s and s>=0,"Changed units")
        if s:
            source = degrees(atan2(-x["east"],-x["north"]))
            require(abs((source-r["angle"]+180)%360-180)<1e-9,"Wind vector reversed")
        panel = profiles[r["station"]]
        values = {}
        for key,name in (("hill","horizon"),("sea","ocean")):
            profile = panel[name]
            require(len(profile)==16,"Wrong compass")
            center = mean(profile)
            values[key] = [s*(profile[compass(r["angle"],i)]-center) for i in range(16)]
            require(values[key][0]==x[key] and values[key][8]==x["reverse_"+key],
                    "Geographic lookup inconsistent")
        result.append(values)
    return result


def predictors(train,rows,profiles,models,donors):
    """Use the identical source bearing shift for October and each later issue."""
    require(all(r["init"] in lh.TRAIN for r in train) and
            all(r["init"] in two.TEST and not {"y","passed","mean","n"}.intersection(r) for r in rows),
            "Unexpected model sample")
    points = train+rows
    lookups = geography(points,profiles)
    label = "prob" if donors=="all" else "omit"
    result = [{k:r[label][k] for k in BASE} for r in rows]
    fits = {}
    for name,(step,keys) in TURNS.items():
        features = [dict(r["x"],**{k:g[k][step] for k in keys})
                    for r,g in zip(points,lookups,strict=True)]
        fits[name] = {}
        for sector,fold in models["folds"].items():
            source = [dict(x=x,y=r["y"]) for r,x in zip(train,features[:len(train)],strict=True)
                      if r["station"] in fold["donors"] and r["n"]==6]
            require(len(source)==fold["n"] and all(lh.SECTORS[k]!=sector for k in fold["donors"]),
                    "Wrong geographic split")
            fit = lh.logistic(source,(*lh.DIRECTION,*keys))
            fits[name][sector] = fit
            if name in ("geography","reverse"):
                ref = fold["fits"][name]
                require(fit["intercept"]==ref["intercept"] and
                        list(fit["slope"].values())==list(ref["slope"].values()),"Original fit changed")
        for r,x,p in zip(rows,features[len(train):],result,strict=True):
            p[name] = lh.predict(fits[name][r["sector"]],x)
            if name in ("geography","reverse"):
                require(p[name]==r[label][name],"Original prediction changed")
    return fits,result


def trips(rows,probs,cases,label,issue):
    points = defaultdict(list)
    keys = set()
    for r,p in zip(rows,probs,strict=True):
        points[r["init"],r["station"]].append((r["day"],r["hour"],p))
        keys.add((r["station"],r["valid"]))
    require(len(keys)==len(rows)==1200,"Duplicate forecast")
    calls = []
    for c in cases:
        stay = points[c["init"],c["origin"]]
        move = [t for t in points[c["init"],c["target"]] if t[0]>1 or t[1]>=12]
        require((len(stay),len(move))==(40,37),"Travel calendar")
        choices = {}
        for m in METHODS:
            net = fsum(p[m] for d,h,p in move)-fsum(p[m] for d,h,p in stay)
            if m in lh.METHODS:
                require(net==c[issue][label][m],"Original travel estimate changed")
            choices[m] = net>=5-1e-10
        calls.append(choices)
    return calls


def unique(rows,calendar):
    """Use both orders as a check, then retain only the alphabetical order."""
    ordered = {}
    for r in rows:
        a,b,t = r["origin"],r["target"],r["valid"]
        require((a,b,t) not in ordered and a!=b and calendar[a,t]==calendar[b,t],"Repeated or misaligned pair")
        ordered[a,b,t] = r["counts"]
    result = []
    for (a,b,t),c in ordered.items():
        opposite = ordered.get((b,a,t))
        require(opposite is not None and all(c[k]==opposite[j] for k,j in
                (("gain","loss"),("loss","gain"),("calm","calm"),("windy","windy"))),
                "Mismatched reports in opposite order")
        if a<b:
            w,d,h = calendar[a,t]
            n = sum(c[k] for k in ("gain","loss","calm","windy"))
            require(0<=n<=6 and c.total()==opposite.total()==6,"Report count")
            result.append(dict(pair=(a,b),week=w,slot=(d,h),valid=t,n=n,
                               signed=c["gain"]-c["loss"],unequal=c["gain"]+c["loss"]))
    return result


def group(rows,key):
    out = defaultdict(list)
    for r in rows:
        out[key(r)].append(r)
    return out


def decompose(rows):
    """Weighted nested sums of squares. Empty hours contribute no residual."""
    used = [r for r in rows if r["n"]]
    n = sum(r["n"] for r in used)
    require(n>0,"No matched minutes")

    def part(key):
        return fsum(fsum(r["sum"] for r in g)**2/sum(r["n"] for r in g)
                    for g in group(used,key).values())/n

    pair = part(lambda r:r["pair"])
    slot = part(lambda r:(r["pair"],r["slot"]))
    hour = fsum(r["sum"]**2/r["n"] for r in used)/n
    mse = fsum(r["sse"] for r in used)/n
    require(min(pair,slot-pair,hour-slot,mse-hour)>-1e-12,"Invalid error decomposition")
    return dict(matched=n,mse=mse,pair_bias=pair,slot_variation=slot-pair,
                week_variation=hour-slot,within_hour=mse-hour)


def residual(r,prediction):
    n,y = r["n"],r["signed"]
    require(-1<=prediction<=1 and abs(y)<=r["unequal"]<=n,"Invalid advantage")
    return dict(**r,sum=n*prediction-y,sse=r["unequal"]-2*prediction*y+n*prediction**2)


def score(panel,lookup,m):
    rows = []
    for r in panel:
        a,b = r["pair"]
        t = r["valid"]
        rows.append(residual(r,lookup[b,t][m]-lookup[a,t][m]))
    result = decompose(rows)
    result["empty_hours"] = sum(not r["n"] for r in rows)
    paired = group(rows,lambda r:(r["pair"],r["week"]))
    require(len(paired)==20 and all(len(v)==37 for v in paired.values()),"Unbalanced pair weeks")
    result["equal_mse"] = mean(decompose(g)["mse"] for g in paired.values())
    slots = group(rows,lambda r:(r["pair"],r["slot"]))
    require(len(slots)==148 and all({r["week"] for r in g}==set(two.TEST) and len(g)==5
                                    for g in slots.values()),"Incomplete station calendar")
    balanced = decompose([r for g in slots.values() if all(s["n"]==6 for s in g) for r in g])
    result.update(full_marks=balanced["matched"],full_week_variation=balanced["week_variation"])
    return result,rows


def breakdown(rows):
    for field in ("pair","week"):
        for key,g in sorted(group(rows,lambda r:r[field]).items()):
            name = " / ".join(key) if field=="pair" else str(key.date())
            result = decompose(g)
            result["without_mse"] = decompose([r for r in rows if r[field]!=key])["mse"]
            yield dict(level=field,subset=name,**result)


def decisions(cases,calls,hours,m,reference="geography"):
    wm = parent.wm
    weeks = {r["init"] for r in hours}
    blocks = {(w,k,t):v for w in weeks for (k,t),v in
              wm.intervals(r for r in hours if r["init"]==w).items()}
    action,change = Counter(),Counter()
    results = Counter()
    for c,call in zip(cases,calls,strict=True):
        weights = wm.weights([(c["origin"],c["target"])])
        w = {(c["init"],k,t):v for (k,t),v in weights.items()}
        low,high = wm.bounds(w,blocks)
        if call[m]:
            action.update(w)
            results["calls"] += 1
            results["met" if low>=30 else "short" if high<30 else "unresolved"] += 1
        else:
            results["missed"] += low>=30
        if call[m]!=call[reference]:
            results["changed"] += 1
            if call[m]:
                change.update(w)
            else:
                change.subtract(w)
    scale = 6*len(cases)
    low,high = wm.bounds(action,blocks)
    left,right = wm.bounds(change,blocks)
    return dict(starts=len(cases),**{k:results[k] for k in
                ("calls","met","short","unresolved","missed","changed")},
                low=low/scale,high=high/scale,vs_upwind_low=left/scale,vs_upwind_high=right/scale)


def assemble():
    with closing(sqlite3.connect((HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        original,updated,cases,meta = parent.prepare(db)
    require(two.digest([original,updated,cases])==parent.FROZEN,"Original forecasts changed")
    xy,_,profiles,_ = lh.sources()
    rebuilt,receipts = exposure.geography(lh.study.ROOT/"sources",xy)
    # Old report also includes station metadata and wind histograms.
    fields = ("horizon","ocean","center_m","land")
    require(rebuilt=={k:{f:p[f] for f in fields} for k,p in profiles.items()} and
            all(tuple(p["coordinates"])==xy[k] for k,p in profiles.items()),"Changed geography")
    test,train,fits,*_ = lh.prepare()
    require(test==original and fits==meta["models"],"Changed October or Monday panel")
    require(all((a["station"],a["valid"])==(b["station"],b["valid"])
                for a,b in zip(original,updated,strict=True)),"Changed update order")
    predictions = {}
    for donors,key,label in (("all","six","prob"),("omit","omit","omit")):
        trained,probs = predictors(train,original+updated,profiles,fits[key],donors)
        for issue,rows,values in zip(ISSUES,(original,updated),
                                     (probs[:len(original)],probs[len(original):]),strict=True):
            calls = trips(rows,values,cases,label,issue)
            predictions[donors,issue] = dict(fits=trained,values=values,calls=calls)
    return original,updated,cases,meta,predictions,receipts


def run():
    import numpy
    require(sha256((HERE/"bearing_control_design.md").read_text(encoding="utf8").encode()).hexdigest()
            ==DESIGN,"Changed bearing comparison")
    old = evidence.ROOT/("replay-"+PREVIOUS[:20]+".json")
    require(lh.sha(old)==PREVIOUS,"Changed simultaneous report record")
    original,updated,cases,meta,predictions,receipts = assemble()
    def snapshot():
        return two.digest(list(predictions.values()))
    frozen = snapshot()
    selected = evidence.classify(original,updated,cases)
    hours = parent.matched_hours(original,updated,meta)
    matched = evidence.match(selected,evidence.read_reports(hours,meta["pilot"]))
    prior = json.loads(old.read_bytes())
    require(prior["design"]==evidence.DESIGN and prior["selection"]==two.digest(selected) and
            two.digest(prior["rows"])==two.digest(matched),"Paired evidence changed")
    reference = {(r["donors"],r["method"]):r for r in prior["models"] if r["sample"]=="all"}
    calendar = {(r["station"],r["valid"]):(r["init"],r["day"],r["hour"]) for r in original}
    panel = unique(matched,calendar)
    require(len(panel)==740 and sum(r["n"] for r in panel)==4260,"Wrong panel size")
    scores,groups,drives = [],[],[]
    for (donors,issue),experiment in predictions.items():
        rows = original if issue=="monday" else updated
        lookup = {(r["station"],r["valid"]):v for r,v in zip(rows,experiment["values"],strict=True)}
        for m in METHODS:
            config = dict(donors=donors,issue=issue,method=m,
                          turn_deg=TURNS[m][0]*22.5 if m in TURNS else "")
            metrics,errors = score(panel,lookup,m)
            if m in lh.METHODS:
                require(isclose(metrics["mse"],reference[donors,m][issue],abs_tol=1e-13,rel_tol=0),
                        "Earlier score changed")
            scores.append(dict(**config,**metrics))
            if m in FOCUS and donors=="all":
                groups.extend(dict(**config,**r) for r in breakdown(errors))
            drives.append(dict(**config,**decisions(cases,experiment["calls"],hours,m)))
    require(snapshot()==frozen and two.digest([original,updated,cases])==parent.FROZEN,
            "Predictors changed during scoring")
    files = ("bearing_control.py","gain_evidence.py","exposure.py","exposure_study.py","week_match.py",
             "drive_update.py","local_hours.py","exposure_sources.py","paired_errors.py","sampling.py")
    return dict(design=DESIGN,previous=PREVIOUS,python=platform.python_version(),numpy=numpy.__version__,
                spatial={k:version(k) for k in ("pillow","shapely","pyshp")},terrain=lh.TERRAIN,
                code={k:lh.sha(HERE/k) for k in files},profiles=two.digest(receipts),selection=frozen,
                forecast_keys=[[r["station"],r["valid"].isoformat()] for r in original],
                case_keys=[[c["init"].isoformat(),c["origin"],c["target"]] for c in cases],
                predictions=[dict(donors=d,issue=i,**v) for (d,i),v in predictions.items()],
                scores=scores,groups=groups,drives=drives)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("bearing_"+k+".csv"):table(report[k]) for k in TABLES}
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
    for k in ("scores","drives"):
        print(table([r for r in report[k] if r["donors"]=="all" and r["method"] in FOCUS]),end="")


if __name__=="__main__":
    main()
