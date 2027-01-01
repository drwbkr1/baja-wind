"""Daily wind ranking across regions. Offline autumn development panel only."""
import argparse
from collections import Counter
from datetime import timedelta
from hashlib import sha256
import json
from math import isfinite
import platform

import daily_order as daily
from daily_order import HERE, lh, mean, require, table, two

ROOT = daily.ROOT.parent/"daily-transfer-v1"
DESIGN = "b2e2644f038924b188f10ab29e246aa51c2138a03ba4d5325de1815baec8aba0"
FROZEN = "a5401a6929c9d18b5e1907804a1e42425aee1332bf46b93621f80130995706b9"
START = {"tuesday":0,"monday":1}
GEO = ("hill","sea")
FEATURES = {
    "speed":("speed",), "clock":lh.TIME, "direction":lh.DIRECTION,
    "hill":(*lh.DIRECTION,"hill"), "sea":(*lh.DIRECTION,"sea"),
    "both":(*lh.DIRECTION,*GEO), "reverse":(*lh.DIRECTION,"reverse_hill","reverse_sea")}
METHODS = ("raw","constant",*FEATURES)
STABILITY = ("direction","both","reverse")


def vector(row,panel):
    x = lh.study.features(row,panel)
    require(x is not None and 0<=row["angle"]<=360 and 0<=row["speed"]<=500/lh.KMH,
            "Incomplete forecast")
    result = {k:x[k] for k in ("speed","east","north","hill","sea","reverse_hill","reverse_sea")}
    result.update(day=row["day"],**{f"local{h}":int(h==row["hour"]) for h in lh.HOURS})
    return result


def october(profiles,receipts):
    # Add the first local day for the shorter Tuesday leads. Reconcile
    # days 1 through 5 with the previous October training projection.
    rows = []
    for init in lh.TRAIN:
        path = lh.study.PILOT/init.strftime("ifs_%Y%m%d_00.json")
        require(lh.sha(path)==receipts[path.name]["sha256"],"October receipt changed")
        grids = lh.validate(json.loads(path.read_bytes()),init,lh.acquire.PILOT+lh.acquire.AIRPORTS)
        for k,sector in lh.SECTORS.items():
            for day in range(6):
                for hour in lh.HOURS:
                    lead = day*24+hour+7
                    grid = grids[k]
                    row = dict(station=k,sector=sector,day=day,hour=hour,init=init,
                               valid=init+lead*daily.HOUR,speed=grid["wind_speed_10m"][lead]/lh.KMH,
                               angle=grid["wind_direction_10m"][lead])
                    row["x"] = vector(row,profiles[k])
                    rows.append(row)
    observed = lh.observed(rows,receipts)
    original = [r for r in observed if r["day"]>0]
    require(two.projection(original,"station valid n passed speed angle x mean")==two.TRAINING,
            "Original October inputs changed")
    require(len({(r["station"],r["valid"]) for r in observed})==len(observed)==1152,
            "Duplicated October hour")
    return observed


def fit(training,target,start,omit=None):
    require(target in lh.CLOCKS and start in START.values() and lh.study.PENALTY==.1,"Unknown fold")
    donors = sorted(k for k,v in lh.SECTORS.items() if v!=target)
    if omit is not None:
        require(omit in donors,"Cannot drop a target")
        donors.remove(omit)
    rows = []
    seen = set()
    for r in training:
        if r["station"] not in donors or r["day"] not in range(start,start+5):
            continue
        t = r["valid"]
        require(r["init"] in lh.TRAIN and t==r["init"]+timedelta(days=r["day"],hours=r["hour"]+7)
                and t<min(two.TEST) and r["sector"]==lh.SECTORS[r["station"]] and r["hour"] in lh.HOURS,
                "Training boundary changed")
        key = r["station"],t
        require(key not in seen,"Duplicate donor hour")
        seen.add(key)
        if r["n"]==6:
            require(isfinite(r["mean"]) and 0<=r["mean"]<=150/lh.KMH,"Invalid donor wind")
            rows.append(dict(station=r["station"],hour=r["hour"],speed=r["speed"],observed=r["mean"],x=r["x"]))
    support = Counter((r["station"],r["hour"]) for r in rows)
    minimum = min(support[k,h] for k in donors for h in lh.HOURS)
    require(len(donors)>=2 and minimum>=10,"Insufficient donor hours")
    models = {m:lh.study.ridge(rows,cols) for m,cols in FEATURES.items()}
    return dict(donors=donors,n=len(rows),minimum=minimum,models=models,
                constant=mean(r["observed"]-r["speed"] for r in rows))


def predict(fold,x):
    values = {m:lh.study.predict(model,x) for m,model in fold["models"].items()}
    values.update(raw=x["speed"],constant=max(0,x["speed"]+fold["constant"]))
    model = fold["models"]["both"]
    outside = [k for k in FEATURES["both"] if not model["minimum"][k]<=x[k]<=model["maximum"][k]]
    return dict(values=values,outside=outside)


def forecasts(rows,issue,profiles,training):
    start = START[issue]
    models = {}
    for sector in lh.CLOCKS:
        whole = fit(training,sector,start)
        models[sector] = [whole]+[fit(training,sector,start,k) for k in whole["donors"]]
    output = []
    for r in rows:
        k,t = r["station"],r["valid"]
        sector = lh.SECTORS[k]
        require(sector==r["sector"] and r["init"] in two.TEST and r["day"] in range(1,6)
                and r["hour"] in lh.HOURS and not {"observed","y","n","passed","mean"}.intersection(r),
                "Target row contains a label or differs from the panel")
        init = r["init"]+timedelta(days=1-start)
        lead_day = r["day"]-1+start
        require(init==r.get("wind_init",r["init"]) and
                t==init+timedelta(days=lead_day,hours=r["hour"]+(8 if sector=="north" else 7)),
                "Mismatched target clock or initialization")
        x = vector(r,profiles[k])
        require(x==r["x"],"Original forecast features changed")
        x["day"] = lead_day
        output.append(dict(station=k,sector=sector,valid=t,calls=[predict(m,x) for m in models[sector]]))
    require(len({(r["station"],r["valid"]) for r in output})==len(output)==1200,"Target grid changed")
    return models,output


def freeze():
    require(sha256((HERE/"daily_transfer_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Transfer design changed")
    prepared = daily.prepare()
    _,sources,profiles,_ = lh.sources()
    require(sources==prepared[3]["pilot"],"Station receipts changed")
    training = october(profiles,sources)
    fits,outputs = {},{}
    for issue,start in START.items():
        fits[issue],outputs[issue] = forecasts(prepared[2-start],issue,profiles,training)
    require(fingerprint(outputs)==FROZEN,"Transfer predictions changed")
    return prepared,training,fits,outputs


def fingerprint(outputs):
    # Use eight decimal places for portability across linear algebra libraries.
    return two.digest([(issue,r["station"],r["valid"],[(c["outside"],
                        [round(c["values"][m],8) for m in METHODS]) for c in r["calls"]])
                       for issue in START for r in outputs[issue]])


def outside_geo(call):
    return any(k in GEO for k in call["outside"])


def unanimous(values):
    signs = {daily.sign(x) for x in values}
    return len(signs)==1 and 0 not in signs


def join(rows,output,issue):
    by = {(r["station"],r["valid"]):r["calls"] for r in output}
    result = []
    for r in rows:
        a,b = ([by[k,t] for t in r["times"]] for k in r["sites"])
        require(len(a)==len(b)==8,"Eight station hours required")
        gaps = [{m:mean(x[j]["values"][m]-y[j]["values"][m] for x,y in zip(a,b,strict=True))
                 for m in METHODS} for j in range(4)]
        require(all(abs(g["raw"]-r["scores"][issue])<daily.EPS for g in gaps),"Raw forecast shifted")
        result.append(dict(**r,gaps=gaps,outside=any(outside_geo(x[0]) for x in a+b)))
    return result


def performance(rows,method,rule="main",fold=0):
    counts = Counter()
    errors,excess = [],[]
    for r in rows:
        actual = r["observations"][rule]["gap"]
        if actual is None:
            continue
        gaps = r["gaps"][fold]
        q = daily.grade(gaps[method],actual)
        errors.append(q["error"])
        excess.append(q["excess"])
        for k in ("hit","wrong","tie","adverse"):
            counts[k]+=q[k]
        for ref in ("raw","direction"):
            change = q["hit"]-daily.grade(gaps[ref],actual)["hit"]
            counts["fix_"+ref]+=int(change>0)
            counts["lose_"+ref]+=int(change<0)
        counts["changed"]+=int(daily.sign(gaps[method])!=daily.sign(r["gaps"][0][method]))
        fixed = daily.grade(r["scores"]["october"],actual)
        counts["reversals"]+=fixed["wrong"]
        counts["found"]+=fixed["wrong"]*q["hit"]
        counts["usual"]+=fixed["hit"]
        counts["false_alarm"]+=fixed["hit"]*q["wrong"]
    keys = ("hit","wrong","tie","adverse","fix_raw","lose_raw","fix_direction","lose_direction",
            "reversals","found","usual","false_alarm","changed")
    n = len(errors)
    return dict(method=method,possible=len(rows),n=n,**{k:counts[k] for k in keys},
                gap_mae=mean(errors) if n>=3 else None,excess=mean(excess) if n>=3 else None)


def groups(rows):
    yield "all",rows
    for key,values in (("sector",lh.CLOCKS),("pair",range(1,5)),("week",range(1,6)),("group",daily.GROUPS)):
        for value in values:
            yield f"{key}_{value}",[r for r in rows if r[key]==value]
    for outside in (True,False):
        yield ("outside" if outside else "inside"),[r for r in rows if r["outside"]==outside]


def hourly(output,observations):
    index = {(r["station"],r["valid"]):r["mean"] for r in observations}
    require(len(index)==1200,"Missing hourly support")
    result = []
    for sector in ("all",*lh.CLOCKS):
        batch = [r for r in output if sector=="all" or r["sector"]==sector]
        for m in METHODS:
            errors = []
            for r in batch:
                observed = index[r["station"],r["valid"]]
                if observed is not None:
                    errors.append(r["calls"][0]["values"][m]-observed)
            result.append(dict(sector=sector,method=m,possible=len(batch),n=len(errors),
                               mae=mean(map(abs,errors)),bias=mean(errors)))
    return result


def coverage(output,models,sector):
    for j,fold in enumerate(models[sector]):
        calls = [r["calls"][j] for r in output if r["sector"]==sector]
        require(len(calls)==600,"Changed target support")
        yield dict(sector=sector,omitted=j,donors=len(fold["donors"]),fit_hours=fold["n"],
                   min_hour=fold["minimum"],hours=len(calls),
                   hill=sum("hill" in r["outside"] for r in calls),
                   sea=sum("sea" in r["outside"] for r in calls),
                   geo=sum(outside_geo(r) for r in calls),any_range=sum(bool(r["outside"]) for r in calls))


def summarize(rows,fits,outputs,observations):
    days,drop,stable,ranges,hours = [],[],[],[],[]
    for issue in START:
        joined = join(rows,outputs[issue],issue)
        for name,batch in groups(joined):
            for rule in (daily.RULES if name=="all" else ("main",)):
                days.extend(dict(issue=issue,view=name,rule=rule,**performance(batch,m,rule)) for m in METHODS)
        for sector in ("all",*lh.CLOCKS):
            subset = [r for r in joined if sector=="all" or r["sector"]==sector]
            if sector!="all":
                ranges.extend(dict(issue=issue,**c) for c in coverage(outputs[issue],fits[issue],sector))
                for j in range(4):
                    drop.extend(dict(issue=issue,sector=sector,omitted=j,**performance(subset,m,fold=j))
                                for m in METHODS)
            for m in STABILITY:
                for same in (True,False):
                    chosen = [r for r in subset if unanimous(g[m] for g in r["gaps"])==same]
                    stable.append(dict(issue=issue,sector=sector,unanimous=int(same),**performance(chosen,m)))
        hours.extend(dict(issue=issue,**r) for r in hourly(outputs[issue],observations))
    return dict(daily_transfer=days,transfer_omissions=drop,transfer_stability=stable,
                transfer_support=ranges,transfer_hours=hours)


def run():
    prepared,training,fits,outputs = freeze()
    rows = daily.outcomes(prepared)
    for name,prior in daily.summarize(rows).items():
        require((HERE/"summary"/(name+".csv")).read_text(encoding="utf8")==table(prior),
                "Daily reference results changed")
    observations = daily.parent.matched_hours(*prepared[1:])
    result = summarize(rows,fits,outputs,observations)
    require(fingerprint(outputs)==FROZEN,"Predictions changed during evaluation")
    return result,dict(training=training,models=fits,predictions=outputs,days=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    tables,details = run()
    outputs = {HERE/"summary"/(key+".csv"):table(items) for key,items in tables.items()}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(text==path.read_text(encoding="utf8"),"Changed "+path.name)
    if args.save:
        import numpy
        ROOT.mkdir(parents=True,exist_ok=True)
        files = ("daily_transfer.py","daily_order.py","exposure_study.py","exposure.py","local_hours.py",
                 "sampling.py","drive_update.py")
        daily.source.save(ROOT,dict(design=DESIGN,frozen=FROZEN,previous=daily.FROZEN,
                                   code={k:lh.sha(HERE/k) for k in files},python=platform.python_version(),
                                   numpy=numpy.__version__,data=json.loads(json.dumps(details,default=two.encode)),**tables))
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as f:
                    f.write(text)
    print(table([r for r in tables["daily_transfer"] if r["view"]=="all" and r["rule"]=="main"]),end="")


if __name__=="__main__":
    main()
