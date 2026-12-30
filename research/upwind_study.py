"""Exploratory autumn station transfer and separate, descriptive atlas geometry."""
import argparse
from hashlib import sha256
import json
import platform

from atlas_map import encode
from collect import require
from exposure import sector
import local_hours as base
from paired_errors import table
import repeat_study
from stability import save
import upwind_layer as shore

PLAN = "7fcf160ce009320f530311f4837a2a448fa59aa254db9ee987e43bbf2b32a231"
NEW = ("contrast","opposite_contrast")
MODELS = (*base.METHODS,*NEW)
WEEKS = base.ISSUES+base.EXTENSION
TABLES = ("skill","travel","atlas")


def flags(pin,cell,steps=40):
    a,b = shore.shares(pin,steps),shore.shares(cell,steps)
    return [1 if x>=.75 and y<=.25 else -1 if y>=.75 and x<=.25 else 0
            for x,y in zip(a,b,strict=True)]


def describe(entries):
    marks = {}
    for k,p in entries.items():
        pin,cell = p["pin"],p["cell"]
        signs = flags(pin,cell)
        marks[k] = dict(all_pins=True,off_land=not pin["land"],any_10km=any(signs),
                        adjacent_10km=any(s and s==signs[i-1] for i,s in enumerate(signs)),
                        any_5km=any(flags(pin,cell,20)))
    for name in next(iter(marks.values())):
        selected = [k for k,row in marks.items() if row[name]]
        yield dict(group=name,pins=len(selected),
                   points=len({tuple(entries[k]["cell"]["point"]) for k in selected}))


def contrasts(land):
    xy,_,panels,_ = base.sources()
    init = base.EXTENSION[0]
    name,_ = base.request(xy,init)
    payload = json.loads((base.ROOT/name).read_bytes())
    order = sorted(base.SECTORS)
    base.validate(payload,init,order)
    profiles,diffs = {},{}
    for k,g in zip(order,payload,strict=True):
        station = shore.profile(land,xy[k])
        cell = shore.profile(land,(g["latitude"],g["longitude"]))
        a,b = shore.shares(station),shore.shares(cell)
        require(a==panels[k]["ocean"] and station["land"],"Station sampling changed")
        profiles[k] = dict(station=station,cell=cell)
        diffs[k] = [x-y for x,y in zip(a,b,strict=True)]
    return profiles,diffs


def features(r,diffs):
    i = sector(r["angle"])
    contrast = diffs[r["station"]]
    return dict(contrast=r["speed"]*contrast[i],opposite_contrast=r["speed"]*contrast[(i+8)%16])


def augment(train,test,fits,diffs):
    require(all(r["init"] in base.TRAIN for r in train) and
            all(r["init"] in WEEKS and "y" not in r for r in test),"Check split")
    for r in train+test:
        r["x"].update(features(r,diffs))
    for name,label in (("six","prob"),("omit","omit")):
        for region,fold in fits[name]["folds"].items():
            rows = [r for r in train if r["station"] in fold["donors"] and r["n"]==6]
            require(len(rows)==fold["n"] and all(r["sector"]!=region for r in rows),"Check donor set")
            for method in NEW:
                fit = base.logistic(rows,(*base.DIRECTION,method))
                fold["fits"][method] = fit
                for r in test:
                    if r["sector"]==region:
                        r[label][method] = base.predict(fit,r["x"])
    for r in test:
        require(set(r["prob"])==set(r["omit"])==set(MODELS),"Missing prediction")
        require(r["sector"]=="north" or r["prob"]==r["omit"],"Southern fit changed")


def summarize(rows,cases):
    skill,travel = [],[]
    periods = {"pooled":WEEKS,"first_three":base.ISSUES,"last_two":base.EXTENSION}
    periods.update({week.date().isoformat():(week,) for week in WEEKS})
    for period,issues in periods.items():
        for region in ("all","north","south"):
            def selected(r):
                return r["init"] in issues and (region=="all" or r["sector"]==region)
            hours = [r for r in rows if selected(r)]
            for label in (("prob","omit") if region!="south" else ("prob",)):
                meta = dict(period=period,sector=region,donors="all" if label=="prob" else "omit_cabo_pulmo")
                for method in MODELS:
                    skill.append(dict(**meta,method=method,**base.hourly(hours,label,method)))
                for setup in base.SETUPS:
                    group = [c for c in cases if selected(c) and c["setup"]==setup]
                    called = [c for c in group if c[label]["direction"]>=5-1e-10]
                    for method in ("stay","switch",*MODELS):
                        shared = base.trips(called,label,method)["calls"] if called else 0
                        travel.append(dict(**meta,setup=setup,method=method,also_direction=shared,
                                           **base.trips(group,label,method)))
    return dict(skill=skill,travel=travel)


def run():
    import numpy
    require(sha256((base.HERE/"upwind_design.md").read_text(encoding="utf8").encode()).hexdigest()==PLAN,
            "Check upwind design")
    land,receipt = shore.coastline()
    test,train,fits,pairs,receipts,manifest,version = base.prepare()
    profiles,diffs = contrasts(land)
    augment(train,test,fits,diffs)
    def serial(items):
        return [dict(r,init=r["init"].isoformat(),valid=r["valid"].isoformat()) for r in items]
    prediction_digest = sha256(encode(serial(test))).hexdigest()
    rows = base.observed(test,receipts)
    cases = list(base.travel_cases(rows,pairs,MODELS))
    require(len(cases)==5*4*2*3,"Missing travel scenarios")
    for k,stats in base.summarize(rows,cases).items():
        require((base.HERE/"summary"/f"local_hours_{k}.csv").read_text(encoding="utf8")==table(stats),
                "Baseline results changed")
    source,archive = repeat_study.inputs()
    forecast = source["runs"][-1]
    layer = shore.compile_layer(source["sites"],forecast,land)
    atlas = list(describe(shore.validate(layer)))
    require(atlas[0]["pins"]==len(source["sites"]),"Incomplete atlas")
    code = ("upwind_layer.py","upwind_study.py","local_hours.py","exposure.py","exposure_study.py",
            "sampling.py","repeat_study.py","evaluate.py","acquire.py","collect.py","prospective.py",
            "paired_errors.py","wind.js","move_study.py","exposure_sources.py")
    return dict(plan=PLAN,shore=receipt,inputs=receipts,extension=manifest,terrain=base.TERRAIN,
                penalty=base.PENALTY,models=fits,profiles=profiles,python=platform.python_version(),
                numpy=numpy.__version__,node_tz=version,hashes={k:base.sha(base.HERE/k) for k in code},
                training=serial(train),prediction_digest=prediction_digest,evaluation=serial(rows),
                cases=[dict(c,init=c["init"].isoformat()) for c in cases],atlas=atlas,archive=archive,
                issue=forecast["init"],layer_sha256=sha256(encode(layer)).hexdigest(),**summarize(rows,cases))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--csv",choices=TABLES)
    args = parser.parse_args()
    report = run()
    if args.save:
        shore.ROOT.mkdir(parents=True,exist_ok=True)
        print("Private report",save(shore.ROOT,report).name)
    if args.verify:
        for key in TABLES:
            path = base.HERE/"summary"/f"upwind_{key}.csv"
            require(path.read_text(encoding="utf8")==table(report[key]),"Changed "+key)
    if args.csv:
        print(table(report[args.csv]),end="")
        return
    for key in TABLES:
        print(table([r for r in report[key] if key=="atlas" or
                     (r["period"]=="pooled" and r["sector"]=="all" and r["donors"]=="all"
                      and r.get("setup",12)==12)]),end="")


if __name__=="__main__":
    main()
