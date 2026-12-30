"""Two-hour wind events, scheduled outings and flexible day gains. Offline autumn data only."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from math import fsum, isfinite
import platform
from statistics import mean

from collect import require
import local_hours as lh
from local_hours import HERE, table, stability

ROOT = lh.ROOT.parent/"two-hours-v1"
DESIGN = "295e7fd421fd8e4c191d01744ceccd7865eb86c55cd464321ae1f2c6c228984f"
FOLLOWUP = "5ebb9ba0563869ca86e7722d2f951f3a3217eae1376fa65b26fe579fcc2d5385"
# Projections of both archived local-hours reports, in station and valid-time order.
TRAINING = "83988c185d019eefbfd20d4ab4b95fcc84692b20ae3810fc0ffc2b45631e8d19"
PREDICTORS = "5a9f9db0f4498b31e0fa717fb1361d609bed3769c6067fc4e45bf32326cddf15"
REPORTS = "7250efd97d91d156dee2189bf9862a69f0000a66bb2e0f40df648df34de05e3d"
TEST = lh.ISSUES+lh.EXTENSION
HOURS = lh.HOURS[:-1]
CLOCK = ("peak","day",*(f"local{h}" for h in HOURS))
DIRECTION = (*CLOCK,"east","north")
FEATURES = {"speed":("peak",),"clock":CLOCK,"direction":DIRECTION,
            "geography":(*DIRECTION,"hill","sea"),
            "reverse":(*DIRECTION,"reverse_hill","reverse_sea")}
METHODS = ("raw","quietest","donor_rate",*FEATURES,"local_rate","local_offset")
DRIVES = ("stay","switch",*(m for m in METHODS if m!="quietest"))
DONORS = ("all","omit_cabo_pulmo")


def encode(value):
    if isinstance(value,datetime):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def digest(data):
    return sha256(json.dumps(data,sort_keys=True,allow_nan=False,default=encode).encode()).hexdigest()


def projection(rows,keys):
    ordered = sorted(rows,key=lambda r:(r["station"],r["valid"]))
    return digest([{k:r[k] for k in keys.split()} for r in ordered])


def days(rows,weeks):
    """No windows across stations, dates or missing leads."""
    groups = defaultdict(list)
    for r in rows:
        k,t = r["station"],r["init"]
        require(t in weeks and k in lh.SECTORS and r["sector"]==lh.SECTORS[k],"Outside panel")
        groups[t,k,r["day"]].append(r)
    for t in weeks:
        for k,sector in lh.SECTORS.items():
            clock = {(d,h):v for d,h,v in lh.targets(t,sector)}
            for d in range(1,6):
                group = sorted(groups.pop((t,k,d),[]),key=lambda r:r["hour"])
                require(tuple(r["hour"] for r in group)==lh.HOURS and
                        all(r["valid"]==clock[d,r["hour"]] for r in group),"Incomplete local calendar")
                yield group
    require(not groups,"Unexpected dates")


def features(a,b):
    require(a["station"]==b["station"] and a["day"]==b["day"] and a["init"]==b["init"]
            and b["hour"]==a["hour"]+1 and b["valid"]==a["valid"]+timedelta(hours=1),
            "Nonadjacent forecasts")
    x = {k:(a["x"][k]+b["x"][k])/2 for k in
         ("east","north","hill","sea","reverse_hill","reverse_sea")}
    x.update(day=a["day"],peak=max(a["speed"],b["speed"]),
             **{f"local{h}":int(a["hour"]==h) for h in HOURS})
    require(all(isfinite(v) for v in x.values()),"Invalid predictor")
    return x


def frequency(train,minimum):
    rates = []
    for h in HOURS:
        group = [r["y"] for r in train if r["hour"]==h]
        require(len(group)>=minimum,"Insufficient start-hour history")
        rates.append(mean(group))
    return rates


def fit(train):
    complete = []
    for day in days(train,lh.TRAIN):
        for a,b in zip(day,day[1:]):
            if a["n"]==b["n"]==6:
                complete.append(dict(station=a["station"],hour=a["hour"],x=features(a,b),
                                     y=int(a["passed"]+b["passed"]==12)))
    local,folds = {},{}
    for k in lh.SECTORS:
        group = [r for r in complete if r["station"]==k]
        errors = [r["mean"]-r["speed"] for r in train if r["station"]==k and r["n"]==6]
        offset = fsum(errors)/len(errors)
        local[k] = dict(n=len(group),rate=frequency(group,10),offset=offset)
    for sector in lh.CLOCKS:
        folds[sector] = {}
        for variant in DONORS:
            donors = sorted(k for k,s in lh.SECTORS.items() if s!=sector and
                            (variant=="all" or k!="CABOPULMO"))
            group = [r for r in complete if r["station"] in donors]
            require(len(donors)>=2 and {r["station"] for r in group}==set(donors),"Missing donors")
            folds[sector][variant] = dict(donors=donors,n=len(group),rate=frequency(group,len(donors)*10),
                  fits={m:lh.logistic(group,columns) for m,columns in FEATURES.items()})
    return dict(folds=folds,local=local)


def choose(scores,peaks,method):
    """Return the offset and length in hours. A run of k passing pairs spans k+1 hours."""
    require(method in METHODS and len(scores)==len(peaks)==7 and
            all(0<=p<=1 for p in scores),"Invalid candidate windows")
    candidates = [i for i,p in enumerate(scores) if p>=.5]
    if not candidates:
        return None
    if method in ("raw","local_offset"):
        def length(i):
            end = i+1
            while end in candidates:
                end += 1
            return end-i+1
        i = max(candidates,key=length)
        return [i,length(i)]
    if method=="quietest":
        return [min(candidates,key=lambda i:peaks[i]),2]
    return [max(candidates,key=scores.__getitem__),2]


def predict(day,model):
    require(len(day)==8 and all(r["init"] in TEST and
            not {"n","passed","y","mean","readings"}.intersection(r) for r in day),
            "Unexpected prediction data")
    top = day[0]
    k,sector = top["station"],top["sector"]
    require(lh.SECTORS[k]==sector,"Changed target sector")
    xs = [features(a,b) for a,b in zip(day,day[1:])]
    peaks = [x["peak"] for x in xs]
    local = model["local"][k]
    results = {}
    for variant,fold in model["folds"][sector].items():
        require(all(lh.SECTORS[s]!=sector for s in fold["donors"]),"Geographic leakage")
        raw = [int(v<=lh.LIMIT) for v in peaks]
        scores = dict(raw=raw,quietest=raw,donor_rate=fold["rate"],local_rate=local["rate"],
                      local_offset=[int(v+local["offset"]<=lh.LIMIT) for v in peaks])
        scores.update({m:[lh.predict(f,x) for x in xs] for m,f in fold["fits"].items()})
        require(set(scores)==set(METHODS),"Changed method list")
        results[variant] = dict(scores=scores,
                                picks={m:choose(scores[m],peaks,m) for m in METHODS})
    if sector=="south":
        require(results["all"]==results["omit_cabo_pulmo"],"Unexpected change in southern forecast")
    return dict(station=k,sector=sector,init=top["init"],day=top["day"],
                valid=top["valid"],x=xs,results=results)


def count_days(group,setup,variant,method):
    return sum(any(p>=.5 for p in r["results"][variant]["scores"][method][setup-9 if i==0 else 0:])
               for i,r in enumerate(group))


def trips(predicted,pairs):
    """Bind the destination and the five-day call before attaching evaluation labels."""
    groups = defaultdict(list)
    for r in predicted:
        require("readings" not in r,"Observation in travel inputs")
        groups[r["init"],r["station"]].append(r)
    for t in TEST:
        for a,b,_ in pairs:
            require(lh.SECTORS[a]==lh.SECTORS[b] and a!=b,"Unmatched station pair")
            for origin,target in ((a,b),(b,a)):
                stay,away = groups[t,origin],groups[t,target]
                for group in (stay,away):
                    require([r["day"] for r in group]==list(range(1,6)),"Incomplete trip")
                original = {}
                for setup in lh.SETUPS:
                    result = {}
                    for v in DONORS:
                        gains = {m:count_days(away,setup,v,m)-count_days(stay,9,v,m)
                                 for m in DRIVES[2:]}
                        calls = dict(stay=False,switch=True,**{m:g>=1 for m,g in gains.items()})
                        if setup==9:
                            original[v] = calls
                        require(all(not on or original[v][m] for m,on in calls.items()),
                                "Later setup created an opportunity")
                        result[v] = dict(gains=gains,calls=calls,
                                         withdrawn=[m for m,on in calls.items() if original[v][m] and not on])
                    yield dict(init=t,origin=origin,target=target,sector=lh.SECTORS[origin],
                               setup=setup,results=result)

def readings(test,receipts):
    """Preserve the scheduled positions, including absent or ambiguous minutes."""
    values = {}
    counts = []
    for k in lh.SECTORS:
        rows = [r for r in test if r["station"]==k]
        targets = {r["valid"]+timedelta(minutes=i*10) for r in rows for i in range(6)}
        path = lh.study.PILOT/(k+".csv")
        require(lh.sha(path)==receipts[path.name]["sha256"],"Changed station reports")
        with path.open(encoding="utf-8-sig",newline="") as stream:
            speeds = lh.read_minutes(stream,targets)
        for r in rows:
            t = r["valid"]
            samples = [speeds.get(t+timedelta(minutes=i*10)) for i in range(6)]
            flags = [None if v is None else int(v<=lh.LIMIT) for v in samples]
            counts.append(dict(station=k,valid=t,n=6-flags.count(None),passed=flags.count(1)))
            values[k,t] = flags
    require(projection(counts,"station valid n passed")==REPORTS,"Different observation matches")
    return values


def event(samples):
    """One excess is decisive, including when other readings are missing."""
    require(len(samples)>=12 and len(samples)%6==0 and all(v in (0,1,None) for v in samples),
            "Invalid station readings")
    return 0 if 0 in samples else None if None in samples else 1


def opportunity(labels):
    require(len(labels)>0,"No eligible start")
    return 1 if 1 in labels else None if None in labels else 0


def observed(predicted,values):
    for r in predicted:
        samples = [v for i in range(8) for v in values[r["station"],r["valid"]+timedelta(hours=i)]]
        require(len(samples)==48,"Wrong daily coverage")
        labels = [event(samples[i:i+12]) for i in range(0,42,6)]
        yield dict(**r,readings=samples,labels=labels)


def bounds(group,setup):
    eligible = [opportunity(r["labels"][setup-9 if i==0 else 0:]) for i,r in enumerate(group)]
    return eligible.count(1),len(eligible)-eligible.count(0)


def outcomes(decisions,panel):
    groups = defaultdict(list)
    for r in panel:
        groups[r["init"],r["station"]].append(r)
    for c in decisions:
        home = groups[c["init"],c["origin"]]
        away = groups[c["init"],c["target"]]
        a,b = bounds(home,9)
        x,y = bounds(away,c["setup"])
        first = away[0]["labels"]
        lost = opportunity(first)==1 and opportunity(first[c["setup"]-9:])==0
        yield dict(**c,low=x-b,high=y-a,setup_loss=lost,
                   opportunity_lost=bounds(away,9)[0]-b>=1 and y-a<1)


def skill(rows,variant,method):
    losses,probs,truth,chosen,spans = [],[],[],[],[]
    rescued = interrupted = complete_fail = 0
    for r in rows:
        data = r["results"][variant]
        values = r["readings"]
        for i,(pred,y) in enumerate(zip(data["scores"][method],r["labels"],strict=True)):
            if None not in values[6*i:6*i+12]:
                losses.append((pred-y)**2)
                probs.append(pred)
                truth.append(y)
        pick = data["picks"][method]
        if pick is None:
            continue
        i,length = pick
        y = r["labels"][i]
        chosen.append(y)
        spans.append(event(values[6*i:6*(i+length)]))
        if y==0:
            rescued += 1 in r["labels"]
            block = values[6*i:6*i+12]
            if None not in block:
                complete_fail += 1
                interrupted += block[0]==block[6]==1
    require(losses,"No complete windows")
    return dict(days=len(rows),scheduled=7*len(rows),complete=len(losses),
                forecast=mean(probs),observed=mean(truth),brier=mean(losses),
                offered=len(chosen),met=chosen.count(1),failed=chosen.count(0),
                unknown=chosen.count(None),other_time=rescued,complete_fail=complete_fail,
                hourly_miss=interrupted,whole_met=spans.count(1),whole_failed=spans.count(0),
                whole_unknown=spans.count(None))


def travel(group,variant,method):
    called = [r for r in group if r["results"][variant]["calls"][method]]
    hits = sum(c["low"]>=1 for c in called)
    short = sum(c["high"]<1 for c in called)
    available = sum(c["low"]>=1 for c in group)
    return dict(starts=len(group),opportunities=available,uncertain=sum(c["low"]<1<=c["high"] for c in group),
                lost_first_day=sum(c["setup_loss"] for c in group),
                lost_to_setup=sum(c["opportunity_lost"] for c in group),
                withdrawn=sum(method in c["results"][variant]["withdrawn"] for c in group),
                changed_vs_raw=sum(c["results"][variant]["calls"][method]!=c["results"][variant]["calls"]["raw"]
                                   for c in group),
                calls=len(called),met=hits,short=short,
                unknown=len(called)-hits-short,loss=sum(c["high"]<0 for c in called),missed=available-hits,
                gain_low=sum(c["low"] for c in called)/len(group),
                gain_high=sum(c["high"] for c in called)/len(group))


def timing(days):
    """Post hoc check. Runs of consecutive qualifying pair starts can overlap internally."""
    totals = dict.fromkeys(("offered","first_failed","other_time","separate","same_stretch",
                            "outside","uncertain","multiple","second_met","second_failed","second_unknown"),0)
    for r in days:
        data = r["results"]["all"]
        starts = [i for i,x in enumerate(data["scores"]["raw"]) if x]
        if not starts:
            continue
        groups = []
        for i in starts:
            if not groups or i>groups[-1][-1]+1:
                groups.append([])
            groups[-1].append(i)
        groups.sort(key=len,reverse=True)
        first = groups[0][0]
        require(data["picks"]["raw"]==[first,len(groups[0])+1],"Primary choice disagrees")
        totals["offered"] += 1
        labels = r["labels"]
        if len(groups)>1:
            totals["multiple"] += 1
            second = labels[groups[1][0]]
            totals[{1:"second_met",0:"second_failed",None:"second_unknown"}[second]] += 1
        if labels[first]!=0:
            continue
        totals["first_failed"] += 1
        if 1 not in labels:
            continue
        totals["other_time"] += 1
        if any(labels[i]==1 for g in groups[1:] for i in g):
            totals["separate"] += 1
        elif any(labels[i]==1 for i in groups[0]):
            totals["same_stretch"] += 1
        elif any(labels[i] is None for i in starts):
            totals["uncertain"] += 1
        else:
            totals["outside"] += 1
    return totals


def summarize(panel,cases):
    blocks,drives,times = [],[],[]
    for period,weeks in (("extension",lh.EXTENSION),("development",lh.ISSUES)):
        for issue in (None,*weeks):
            for sector in ("all",*lh.CLOCKS):
                def keep(r):
                    return (r["init"] in weeks and (issue is None or r["init"]==issue)
                            and (sector=="all" or r["sector"]==sector))
                days_ = [r for r in panel if keep(r)]
                trips_ = [c for c in cases if keep(c)]
                date = issue.date().isoformat() if issue else "all"
                times.append(dict(period=period,issue=date,sector=sector,**timing(days_)))
                for variant in DONORS:
                    meta = dict(period=period,issue=date,sector=sector,donors=variant)
                    for method in METHODS:
                        blocks.append(dict(**meta,method=method,**skill(days_,variant,method)))
                    for setup in lh.SETUPS:
                        group = [c for c in trips_ if c["setup"]==setup]
                        for method in DRIVES:
                            drives.append(dict(**meta,setup=setup,method=method,**travel(group,variant,method)))
    return dict(blocks=blocks,drives=drives,timing=times)


def run():
    import numpy
    require(sha256((HERE/"two_hours_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Changed comparison plan")
    require(sha256((HERE/"two_hours_followup.md").read_text(encoding="utf8").encode()).hexdigest()==FOLLOWUP,
            "Changed timing check")
    test,train,original,pairs,receipts,manifest,clock = lh.prepare()
    require(projection(train,"station valid n passed speed angle x mean")==TRAINING and
            projection(test,"station init day hour valid speed angle sector x")==PREDICTORS,
            "Local-hours panel changed")
    model = fit(train)
    require(all(model["local"][k]["offset"]==original["six"]["local"][k]["offset"]
                for k in lh.SECTORS),"Local correction changed")
    predicted = [predict(group,model) for group in days(test,TEST)]
    decisions = list(trips(predicted,pairs))
    require(len(predicted)==150 and len(decisions)==120,"Missing station days or drives")
    binding = digest([predicted,decisions])
    panel = list(observed(predicted,readings(test,receipts)))
    cases = list(outcomes(decisions,panel))
    require(digest([predicted,decisions])==binding,"Predictions changed after matching")
    files = ("two_hours.py","local_hours.py","exposure_study.py","exposure.py","exposure_sources.py",
             "sampling.py","wind.js","collect.py","acquire.py","evaluate.py","prospective.py",
             "move_study.py","paired_errors.py","stability.py")
    return dict(design=DESIGN,followup=FOLLOWUP,terrain=lh.TERRAIN,receipts=receipts,extension=manifest,
                hashes={k:lh.sha(HERE/k) for k in files},python=platform.python_version(),
                numpy=numpy.__version__,node_tz=clock,penalty=lh.PENALTY,prediction_digest=binding,
                model=model,training=json.loads(json.dumps(train,default=encode)),
                evaluation=json.loads(json.dumps(panel,default=encode)),
                cases=json.loads(json.dumps(cases,default=encode)),**summarize(panel,cases))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    for key in ("blocks","drives","timing"):
        target = HERE/"summary"/("two_hours_"+key+".csv")
        data = table(report[key])
        if args.verify or (args.save and target.exists()):
            require(target.read_text(encoding="utf8")==data,"Changed "+key+" results")
        if args.save and not target.exists():
            with target.open("x",encoding="utf8",newline="") as out:
                out.write(data)
        print(table([r for r in report[key] if r["period"]=="extension" and
                     r["issue"]==r["sector"]==r.get("donors","all")=="all" and r.get("setup",12)==12]),end="")
    if args.save:
        ROOT.mkdir(exist_ok=True,parents=True)
        print("Private report",stability.save(ROOT,report).name)


if __name__=="__main__":
    main()
