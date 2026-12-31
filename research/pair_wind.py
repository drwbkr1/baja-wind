"""Local speed differences from an existing La Paz development panel. Offline only."""
import argparse
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from math import fsum, isclose, isfinite
from pathlib import Path
import platform
import sqlite3
from statistics import mean

from collect import require
from paired_errors import table
import reporting
import shared_cell as base
from stability import save

HERE = Path(__file__).resolve().parent
ROOT = base.ROOT.parent/"pair-wind-v1"
DESIGN = "8517b82549bef85fbb76add4e790d37548fb8a24f43e62f2c7a9d4c1fd37272e"
SUMMARY = HERE/"summary"/"pair_wind.csv"
SIDES = HERE/"summary"/"pair_sides.csv"
CLOCK = ("speed","lead","east","north",*(f"utc{h}" for h in range(16,24)))
FEATURES = {"wind":CLOCK,"ocean":(*CLOCK,"sea"),"terrain_ocean":(*CLOCK,"sea","hill"),
            "three":(*CLOCK,"mean_sea","mean_hill"),"opposite":(*CLOCK,"reverse_sea","reverse_hill")}
METHODS = ("shared","constant","hour","transfer",*FEATURES)


def check_design():
    require(sha256((HERE/"pair_wind_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Pair study design changed")


def features(w,panels):
    """Use the same wind for both sites. Only the geographic predictors differ."""
    require(all(panels[k]["land"] is True for k in (base.A,base.B)),"Need two land stations")
    a,b = [base.model.features(w,panels[k]) for k in (base.A,base.B)]
    require(all(a[k]==b[k] for k in CLOCK),"Base feature mismatch")
    x = {k:a[k] for k in CLOCK}
    for key in ("sea","hill","reverse_sea","reverse_hill"):
        x[key] = a[key]-b[key]
    for j,key in enumerate(("hill","sea")):
        def value(station):
            return mean(base.exposure.anomalies(panels[station],(w["angle"]+d)%360)[j]
                        for d in (-22.5,0,22.5))
        x["mean_"+key] = w["speed"]*(value(base.A)-value(base.B))
    return x


def signed_gap(fit,x):
    # A speed difference can be negative. No clipping or addition of the common speed.
    value = fit["intercept"]+fsum(w*x[k] for k,w in fit["coef"].items())
    require(isfinite(value),"Invalid wind difference")
    return value


def fit(training,weather,panels):
    require(len(training)==224 and all(weather[t]["init"] in base.TRAIN and t<base.TEST[0]
                                         for t in training),"Training calendar changed")
    require(base.model.PENALTY==.1,"Different ridge penalty")
    # ridge() regresses observed minus reference speed. Here the shared forecast gap is zero.
    train = [dict(x=features(weather[t],panels),speed=0.,observed=r["a"]-r["b"])
             for t,r in sorted(training.items()) if r["reason"]=="matched"]
    models = {k:base.model.ridge(train,cols) for k,cols in FEATURES.items()}
    return models,base.history(training),len(train)


def prepare():
    original = base.checked_report(base.ROOT,"replay",reporting.PREVIOUS)
    uri = (base.collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.execute("BEGIN")
        panel,held,past = base.coast.inputs(db)
        require(sorted(held)==original["holds"],"Changed station holds")
        _,cells = base.coast.positions(db,panel,held,past)
        require(list(cells[base.A])==list(cells[base.B])==original["cell"],"Changed common point")
        airports,files = base.air.read_airports(db)
        station = base.station_index(db,past,panel[base.B])
        require([list(r) for r in past+files]==original["receipts"],"Changed receipts")
    xy = {k:(panel[k]["lat"],panel[k]["lon"]) for k in (base.A,base.B)}
    weather,issues = base.forecasts(xy,cells[base.A])
    require(issues==original["issues"],"Changed IFS issues")
    train = base.match([t for t,w in weather.items() if w["init"] in base.TRAIN],
                       base.air.index_reports(airports[base.A]),station)
    require({t.isoformat():r for t,r in train.items()}==original["training"],"Changed October matches")
    panels = original["profiles"]
    models,local,n = fit(train,weather,panels)
    predictions = {}
    for t,w in sorted(weather.items()):
        if w["init"] not in base.TEST:
            continue
        x = features(w,panels)
        old = original["test"][t.isoformat()]["gap"]
        require(local["constant"]==old["constant"] and local["hour"][t.hour]==old["hour"]
                and old["shared"]==0,"Changed baselines")
        preds = dict(shared=0.,constant=local["constant"],hour=local["hour"][t.hour],transfer=old["both"])
        preds.update({k:signed_gap(model,x) for k,model in models.items()})
        predictions[t] = dict(init=w["init"].date().isoformat(),x=x,pred=preds)
    require(len(predictions)==168,"Wrong evaluation window")
    return predictions,models,n


def persistent(record):
    if not all(m in record["marks"] for m in (-10,0,10)):
        return None
    gaps = [reporting.reading(record,"both_steps",m)[0] for m in (-10,0,10)]
    if min(g.low for g in gaps)>=2:
        return 1
    if max(g.high for g in gaps)<=-2:
        return -1
    return 0


def score(rows,key):
    calls = [base.large(r["pred"][key]) for r in rows]
    observed = [base.large(r["actual"]) for r in rows]
    complete = [i for i,r in enumerate(rows) if r["kept"] is not None]
    return dict(method=key,n=len(rows),mae=mean(abs(r["actual"]-r["pred"][key]) for r in rows),
                large=sum(bool(y) for y in observed),called=sum(bool(x) for x in calls),
                hit=sum(x!=0 and x==y for x,y in zip(calls,observed,strict=True)),
                opposite=sum(x*y<0 for x,y in zip(calls,observed,strict=True)),
                common=len(complete),persistent=sum(bool(rows[i]["kept"]) for i in complete),
                captured=sum(calls[i]!=0 and calls[i]==rows[i]["kept"] for i in complete))


def by_side(rows):
    """Post hoc diagnostic. Distinguish detecting a large gap from predicting a reversal."""
    for key in METHODS:
        for label,s in (("airport",1),("smn",-1)):
            positives = [r for r in rows if base.large(r["pred"][key])==s]
            yield dict(method=key,higher=label,large=sum(base.large(r["actual"])==s for r in rows),
                       called=len(positives),hit=sum(base.large(r["actual"])==s for r in positives),
                       persistent=sum(r["kept"]==s for r in rows),
                       captured=sum(r["kept"]==s for r in positives))


def run():
    import numpy
    check_design()
    predicted,models,n = prepare()
    body,meta = reporting.source(False)
    records,old,losses,audit = reporting.inputs(body)
    require(not losses and records.keys()<=predicted.keys() and len(records)==151 and
            all(isclose(predicted[t]["pred"]["transfer"],old[t]["both"]) for t in predicted),
            "Different matched reports")
    rows = []
    for t,record in sorted(records.items()):
        gap = reporting.reading(record,"reported",0)[0]
        rows.append(dict(utc=t.isoformat(),actual=gap.center,kept=persistent(record),
                         exact=record["minutes"]==0,**predicted[t]))
    groups = {"all":rows,"exact":[r for r in rows if r["exact"]],
              "both_sides":[r for r in rows if r["kept"] is not None]}
    for w in base.TEST:
        label = w.date().isoformat()
        groups[label] = [r for r in rows if r["init"]==label]
    counts = [dict(group=label,**score(subset,key)) for label,subset in groups.items() for key in METHODS]
    require(counts[0]["large"]==79 and counts[0]["persistent"]==34 and counts[0]["common"]==149,
            "Reporting comparison changed")
    files = ["pair_wind.py","reporting.py","exposure.py","exposure_study.py","shared_cell.py"]
    return dict(design=DESIGN,original=reporting.PREVIOUS,airport=meta,training=n,models=models,
                audit=audit,rows=rows,counts=counts,sides=list(by_side(rows)),
                python=platform.python_version(),numpy=numpy.__version__,
                code={f:base.source.sha(HERE/f) for f in files})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {SUMMARY:table(report["counts"]),SIDES:table(report["sides"])}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(text==path.read_text(encoding="utf8"),"Changed pair results")
    if args.save:
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
    print(outputs[SUMMARY],end="")
