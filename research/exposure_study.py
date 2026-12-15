"""Retrospective directional transfer test. No live forecasts or winter labels."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
import io
import json
from math import cos, isfinite, radians, sin
from pathlib import Path
import platform
import sqlite3
from statistics import mean
from urllib.parse import parse_qs, urlsplit

import acquire
import benchmark as base
import collect
from collect import require
import evaluate as pilot
import exposure
from exposure_sources import ROOT, sha
import prospective as protocol

PILOT = ROOT.parents[1]/"pilot"
WEEK = timedelta(weeks=1)
FIRST = datetime(2026,10,5)
CENTERS = protocol.SECTORS
PENALTY = .1
RECEIPT_DIGEST = "407b5c921707745e1e3b94721b0fca0ec95ad4872fafc0e8d92fcc2ade2185df"
COMMON = ("speed","lead",*(f"utc{h}" for h in base.HOURS))
VECTOR = (*COMMON,"east","north")
FEATURES = {"weather":COMMON,"direction":VECTOR,"horizon":(*VECTOR,"hill"),
            "ocean":(*VECTOR,"sea"),"both":(*VECTOR,"hill","sea"),
            "opposite":(*VECTOR,"reverse_hill","reverse_sea")}
TRANSFER = ("raw","sector_hour",*FEATURES)
LOCAL = ("raw","offset","station_hour")


def inputs(folder):
    # Keep operational holds authoritative. Never select cases using live recency or performance.
    archive = collect.HOME/"wind.sqlite3"
    with closing(sqlite3.connect(archive.as_uri()+"?mode=ro",uri=True)) as db:
        held = collect.holds(db)
        require(not set(held).intersection(CENTERS),"Study station on location hold")
    manifest = [json.loads(s) for s in (folder/"manifest.jsonl").read_text().splitlines()]
    used = {}

    def checked(name):
        receipts = [m for m in manifest if m["file"]==name]
        require(len(receipts)==1,"Missing or repeated receipt")
        r = receipts[0]
        path = folder/name
        stamp = datetime.fromisoformat(r["fetched_utc"])
        require(stamp.tzinfo and stamp<=datetime.now(timezone.utc),"Invalid acquisition time")
        require(path.stat().st_size==r["bytes"] and sha(path)==r["sha256"],"Changed pilot input")
        used[name] = r
        return path

    catalog = json.loads(checked("network.json").read_bytes())
    stations = [s for s in catalog if s["estacion_m"].strip() in CENTERS]
    meta = {s["estacion_m"].strip():s for s in stations}
    xy = {k:(float(s["latitud"]),float(s["longitud"])) for k,s in meta.items()}
    require(len(stations)==len(CENTERS) and protocol.digest(xy)==protocol.STATIONS,"Station panel changed")
    obs = {}
    for k in CENTERS:
        path = checked(k+".csv")
        require(used[path.name]["url"].startswith(acquire.SIVEA),"Unexpected station source")
        obs[k] = pilot.station(path,meta[k])[1]
    rows = []
    for week in (0,1,2,3,5,6,7):
        init = FIRST+week*WEEK
        path = checked(init.strftime("ifs_%Y%m%d_00.json"))
        url = used[path.name]["url"]
        query = parse_qs(urlsplit(url).query)
        require(url.split("?")[0]==acquire.RUNS and query["models"]==["ecmwf_ifs"]
                and query["run"]==[init.isoformat(timespec="minutes")] and query["cell_selection"]==["land"]
                and query["timezone"]==["GMT"] and query["forecast_hours"]==["168"],"Forecast issue mismatch")
        coords = list(zip(*(map(float,query[key][0].split(",")) for key in ("latitude","longitude")),strict=True))
        data = json.loads(path.read_bytes())
        cells = {}
        require(len(coords)==len(data)==len(acquire.PILOT+acquire.AIRPORTS),"Forecast roster size changed")
        for k in CENTERS:
            i = acquire.PILOT.index(k)
            run = data[i]
            require(coords[i]==xy[k] and run.get("location_id",0)==i and run["utc_offset_seconds"]==0,
                    "Forecast station mismatch")
            cells[k] = (run["latitude"],run["longitude"])
            fields = ("wind_speed_10m","wind_direction_10m")
            h = run["hourly"]
            require([run["hourly_units"][name] for name in fields]==["km/h","°"] and
                    all(len(h[name])==168 for name in fields),"Forecast units or shape changed")
            times = [init+timedelta(hours=n) for n in range(168)]
            require(h["time"]==[t.isoformat(timespec="minutes") for t in times],"Forecast clock mismatch")
            for n,t in enumerate(times):
                if t.hour not in base.HOURS:
                    continue
                v,d = [h[name][n] for name in fields]
                require(all(x is None or type(x) in (float,int) and 0<=x<=limit
                            for x,limit in ((v,500),(d,360))),"Invalid forecast value")
                rows.append(dict(station=k,init=init,valid=t,speed=v/pilot.KMH if v is not None else None,
                                 angle=d,observed=obs[k].get(t)))
        require(protocol.digest(cells)==protocol.CELLS and len(set(cells.values()))==len(cells),
                "Forecast cells changed or overlap")
    require(protocol.digest(used)==RECEIPT_DIGEST,"Pilot receipt, source or snapshot differs")
    return xy,meta,rows,used


def features(r,panel):
    speed,angle = r["speed"],r["angle"]
    if speed is None or angle is None:
        return None
    hill,sea = exposure.anomalies(panel,angle)
    reverse_hill,reverse_sea = exposure.anomalies(panel,(angle+180)%360)
    return dict(speed=speed,lead=(r["valid"]-r["init"]).total_seconds()/3600,
                **{f"utc{h}":int(r["valid"].hour==h) for h in base.HOURS},
                east=-speed*sin(radians(angle)),north=-speed*cos(radians(angle)),
                hill=speed*hill,sea=speed*sea,reverse_hill=speed*reverse_hill,reverse_sea=speed*reverse_sea)


def ridge(train,columns):
    """Fit only donor rows. Return coefficients in raw units and the training transform."""
    import numpy as np
    x = np.array([[r["x"][k] for k in columns] for r in train],dtype=float)
    y = np.array([r["observed"]-r["speed"] for r in train])
    require(len(y)>0 and np.isfinite(x).all() and np.isfinite(y).all(),"Invalid training rows")
    mu,sd = x.mean(axis=0),x.std(axis=0)
    live = (x.max(axis=0)>x.min(axis=0)) & (sd>1e-12)
    z = (x[:,live]-mu[live])/sd[live]
    w = np.zeros(x.shape[1])
    w[live] = np.linalg.solve(z.T@z/len(y)+PENALTY*np.eye(z.shape[1]),z.T@(y-y.mean())/len(y))/sd[live]
    def record(a):
        return dict(zip(columns,a.tolist()))
    return dict(intercept=float(y.mean()-mu@w),coef=record(w),mean=record(mu),sd=record(sd),
                minimum=record(x.min(axis=0)),maximum=record(x.max(axis=0)))


def predict(fit,x):
    if x is None or fit is None:
        return None
    value = x["speed"]+fit["intercept"]+sum(w*x[k] for k,w in fit["coef"].items())
    require(isfinite(value),"Nonfinite prediction")
    return max(0.,value)


def fit_folds(training,sectors):
    folds = {}
    for target in sorted(set(sectors.values())):
        candidates = [r for r in training if sectors[r["station"]]!=target and
                      r["x"] is not None and r["observed"] is not None]
        counts = Counter((r["station"],r["valid"].hour) for r in candidates)
        donors = sorted(k for k,s in sectors.items() if s!=target and min(counts[k,h] for h in base.HOURS)>=20)
        data = [r for r in candidates if r["station"] in donors]
        fits = {k:ridge(data,v) if len(donors)>=2 else None for k,v in FEATURES.items()}
        folds[target] = dict(donors=donors,hours=len(data),models=fits)
    return folds


def freeze_predictions(rows,xy,sectors):
    training = [r for r in rows if r["init"]<FIRST+4*WEEK]
    test = [r for r in rows if r["init"]>=FIRST+5*WEEK]
    for group,weeks in ((training,range(4)),(test,range(5,8))):
        dates = base._index(group,sectors)[0]
        require(dates==[FIRST+i*WEEK for i in weeks] and len(group)==len(weeks)*56*len(sectors),
                "Unexpected study support")
    require(len(training)+len(test)==len(rows),"Embargoed or extra data")
    folds = fit_folds(training,sectors)
    counts,eligible,baseline = base._fit(training,sectors,xy,())
    # No target-period observation is passed into either predictor.
    predictions = {}
    for row in test:
        station,valid = row["station"],row["valid"]
        sector = sectors[station]
        values = baseline(station,valid,row["speed"],frozenset([sector]))
        values.update({name:predict(fit,row["x"]) for name,fit in folds[sector]["models"].items()})
        predictions[station,valid] = values
    return training,test,folds,counts,eligible,predictions


def reversal_counts(pairs,methods):
    """Secondary diagnostic on common comparisons where the local order is known."""
    outcomes = [r["outcome"] for r in pairs if r["km"]<=200 and all(r["outcome"][k] for k in methods)]
    changed = [o for o in outcomes if o["station_hour"]=="reversed"]
    usual = [o for o in outcomes if o["station_hour"]=="correct"]
    return {m:dict(reversals=len(changed),detected=sum(o[m]=="correct" for o in changed),
                   usual=len(usual),false_reversals=sum(o[m]=="reversed" for o in usual))
            for m in methods}


def report_group(hours,pairs):
    metrics = base._metrics(hours,pairs,TRANSFER)
    support = [r for r in pairs if all(r["outcome"][m] for m in TRANSFER)]
    changes = Counter()
    for r in support:
        a,b = (r["outcome"][k] for k in ("direction","both"))
        if a!=b:
            changes[a+"_to_"+b] += 1
    hour_loss = Counter()
    pair_loss = Counter()
    for row in hours:
        if any(row["predicted"][m] is None for m in TRANSFER):
            hour_loss["prediction"] += 1
        elif row["observed"] is None:
            hour_loss["observation"] += 1
    for row in pairs:
        if any(row["predicted_gap"][m] is None for m in TRANSFER):
            pair_loss["prediction"] += 1
        elif row["observed_gap"] is None:
            pair_loss["observation"] += 1
    local = base._metrics(hours,pairs,LOCAL)
    local["reversals"] = reversal_counts(pairs,LOCAL)
    return dict(**metrics,possible_hours=len(hours),possible_pairs=len(pairs),
                losses=dict(hours=dict(hour_loss),pairs=dict(pair_loss)),changes=dict(changes),
                reversals=reversal_counts(pairs,TRANSFER),local=local)


def experiment(rows,xy,exclude=()):
    sectors = {k:s for k,s in CENTERS.items() if k not in exclude}
    rows = [r for r in rows if r["station"] in sectors]
    train,test,folds,counts,eligible,forecasts = freeze_predictions(rows,xy,sectors)
    pairs = [(a,b,d) for a,b,d in protocol.pairs(xy) if a in sectors and b in sectors]
    require(all(sectors[a]==sectors[b] for a,b,_ in pairs),"Pair crosses training boundary")
    # Use the existing benchmark for equal-day verification, ties and comparison baselines.
    baseline = base.evaluate(train,test,pairs,sectors,xy)
    hours,decisions = baseline["hours"],baseline["decisions"]
    index = {(r["station"],r["valid"]):r for r in test}
    for r in hours:
        key = r["station"],datetime.fromisoformat(r["valid"])
        values = forecasts[key]
        require(all(r["predicted"][k]==values[k] for k in base.METHODS),"Baseline mismatch")
        r.update(predicted=values,angle=index[key]["angle"],x=index[key]["x"])
        r["baseline_reason"] = r.pop("reason")
    for r in decisions:
        start = datetime.fromisoformat(r["start"])
        times = [start+timedelta(days=d,hours=h) for d in range(3) for h in base.HOURS]
        for m in TRANSFER:
            a,b = [[forecasts[k,t][m] for t in times] for k in (r["a"],r["b"])]
            gap = None if None in a+b else mean(u-v for u,v in zip(a,b))
            if m in base.METHODS:
                require(r["predicted_gap"][m]==gap,"Pair baseline mismatch")
            r["predicted_gap"][m] = gap
            r["outcome"][m] = base._outcome(gap,r["observed_gap"])
        r["baseline_reason"] = r.pop("reason")

    groups = {"all":report_group(hours,decisions)}
    support = {}
    for target in folds:
        h = [r for r in hours if sectors[r["station"]]==target]
        d = [r for r in decisions if sectors[r["a"]]==target]
        groups[target] = report_group(h,d)
        for week in sorted({r["init"] for r in h}):
            groups[target+"_"+week[:10]] = report_group([r for r in h if r["init"]==week],
                                                        [r for r in d if r["init"]==week])
        fit = folds[target]["models"]["both"]
        if fit:
            support[target] = {k:sum(not fit["minimum"][k]<=r["x"][k]<=fit["maximum"][k]
                                     for r in h if r["x"] is not None) for k in ("hill","sea")}
            support[target]["forecast_hours"] = sum(r["x"] is not None for r in h)
    for k in sectors:
        groups[k] = report_group([r for r in hours if r["station"]==k],[])
    return dict(groups=groups,folds=folds,outside_range=support,training_counts=counts,
                baseline_eligible=eligible,hours=hours,decisions=decisions)


def run():
    xy,meta,rows,receipts = inputs(PILOT)
    panels,geo = exposure.geography(ROOT/"sources",xy)
    for k,panel in panels.items():
        panel.update(catalog_m=float(meta[k]["altitud"]),coordinates=xy[k])
        panel["direction_counts"] = {}
        for phase,end in (("fit",True),("evaluation",False)):
            counts = Counter(exposure.sector(r["angle"]) for r in rows if r["station"]==k and
                             (r["init"]<FIRST+4*WEEK)==end and r["angle"] is not None)
            panel["direction_counts"][phase] = [counts[i] for i in range(16)]
    for r in rows:
        r["x"] = features(r,panels[r["station"]])
    code = ["exposure_study","exposure","exposure_sources","benchmark","prospective","evaluate","acquire","collect"]
    return dict(scope="Autumn 2026 development only",penalty=PENALTY,geography=geo,pilot=receipts,
                software={k:version(k) for k in ("pillow","numpy","shapely","pyshp")},
                python=platform.python_version(),code_sha256={k:sha(Path(__file__).with_name(k+".py")) for k in code},
                panels=panels,inputs=[dict(r,init=r["init"].isoformat(),valid=r["valid"].isoformat()) for r in rows],
                studies={"six":experiment(rows,xy),"omit_cabo_pulmo":experiment(rows,xy,["CABOPULMO"])})


def table(report):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(["panel","group","method","scope","hours","mae_mph","bias_mph","pairs_200km",
                     "correct_200km","reversed_200km","ties_200km","pairs_100km","correct_100km",
                     "observed_reversals","detected","usual_order","false_reversals"])
    def fmt(x):
        return "" if x is None else f"{x:.4f}"
    for study in sorted(report["studies"]):
        results = report["studies"][study]
        for label in sorted(results["groups"]):
            group = results["groups"][label]
            for scope,metrics,methods in [("transfer",group,TRANSFER),("known",group["local"],LOCAL)]:
                for method in methods:
                    speed = metrics["speed"][method]
                    p = metrics["ranking"]["200"][method]
                    near = metrics["ranking"]["100"][method]
                    ties = p["n"]-p["correct"]-p["reversed"]
                    swaps = metrics["reversals"][method]
                    writer.writerow([study,label,method,scope,speed["n"],fmt(speed["mae_mph"]),fmt(speed["bias_mph"]),
                                     p["n"],p["correct"],p["reversed"],ties,near["n"],near["correct"],
                                     swaps["reversals"],swaps["detected"],swaps["usual"],swaps["false_reversals"]])
    return out.getvalue()


def save(report):
    from hashlib import sha256
    raw = json.dumps(report,sort_keys=True,allow_nan=False).encode()
    path = ROOT/("transfer-"+sha256(raw).hexdigest()[:20]+".json")
    if path.exists():
        require(path.read_bytes()==raw,"Report changed")
    else:
        with path.open("xb") as f:
            f.write(raw)
    return path


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true",help="Save private features, coefficients and predictions")
    mode.add_argument("--csv",action="store_true",help="Print aggregate scores only")
    args = parser.parse_args()
    report = run()
    if args.csv:
        print(table(report),end="")
    else:
        print(report["scope"])
        for study,result in report["studies"].items():
            print(study,"        method       hours   MAE mph   correct/compared within 200 km")
            for method in TRANSFER:
                group = result["groups"]["all"]
                s = group["speed"][method]
                p = group["ranking"]["200"][method]
                print(f'{method:>25} {s["n"]:6} {str(round(s["mae_mph"],3)) if s["n"] else "-":>9}   {p["correct"]}/{p["n"]}')
        if args.save:
            print("Private report",save(report).name)
