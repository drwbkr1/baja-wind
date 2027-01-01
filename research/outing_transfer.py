"""Hold out each autumn station and test borrowed rates for fixed three-hour starts."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite
import platform
from statistics import mean

from collect import require
from evaluate import distance
import exposure
import shared_margin as study
from shared_margin import HERE, SETUPS, lh, prior, two

ROOT = lh.ROOT.parent/"outing-transfer-v1"
PREDICTIONS = "f1df946b541cfa4f73784ff79a9a90c7bb30f314e7934e5f0a1f0e3a68dadd0d"
DESIGN = "797ba22990bdb7a662f506433200043cfd8900e35d53cf7427aa88e357e3a3f7"
METHODS = ("region","nearest","farther","all_five","opposite","local","region_clock",
           "nearest_clock","local_clock","upwind","reverse","no_flag")
PAIRED = {"nearest_clock":"region_clock","local_clock":"region_clock","upwind":"reverse"}
EARLIER = dict(all_five="station_base",opposite="sector_base",local="history")


def neighbors(xy,key):
    require(set(xy)==set(lh.SECTORS) and key in xy,"Invalid station panel")
    order = sorted((distance(xy[key],point),k) for k,point in xy.items() if k!=key)
    pair = [(d,k) for d,k in order if lh.SECTORS[k]==lh.SECTORS[key]]
    require(len(pair)==2 and order[0]==pair[0] and all(d>0 for d,_ in order),"Check nearest station")
    return pair


def profile_source(profiles,key,pair,directions,rotation):
    """Always use the target bearing. Only donors determine the scale of each feature."""
    require(len(directions)==3 and all(0<=d<=360 for d in directions) and rotation in (0,180),
            "Invalid source bearings")
    bins = [exposure.sector((angle+rotation)%360) for angle in directions]
    candidates = [k for _,k in pair]
    require(len(set(candidates))==len(pair)==2 and key not in candidates,"Invalid candidates")
    totals = dict.fromkeys(candidates,0.)
    for feature,limit in (("horizon",90),("ocean",1)):
        values = {k:profiles[k][feature] for k in [key,*candidates]}
        require(all(len(v)==16 and all(isfinite(x) and 0<=x<=limit for x in v) for v in values.values()),
                "Damaged directional profile")
        scale = [x for k in candidates for x in values[k]]
        span = max(scale)-min(scale)
        if span>0:
            for k in candidates:
                totals[k] += mean(abs(values[key][i]-values[k][i]) for i in bins)/span
    return min((totals[k],km,k) for km,k in pair)[2]


def estimate(rows,hour,clock):
    eligible = [r for r in rows if r["hours"]["first"] is not None and r["outcomes"]["first"] is not None]
    base = study.rate(eligible)
    if not clock:
        return base,len(eligible)
    matched = [r for r in eligible if r["hours"]["first"]==hour]
    failures = sum(r["outcomes"]["first"]==0 for r in matched)
    return (failures+5*base)/(len(matched)+5) if matched else base,len(matched)


def predict(train,p,pair,profiles,directions):
    k,h = p["station"],p["hours"]["first"]
    require("outcomes" not in p and p["period"]=="extension" and p["setup"] in SETUPS and
            all(r["period"]=="development" and r["date"]<p["date"] for r in train),"Overlapping dates")
    if h is None:
        return dict(**p,rates={},chosen={})
    near,far = (x[1] for x in pair)
    require({near,far}=={s for s in lh.SECTORS if s!=k and lh.SECTORS[s]==lh.SECTORS[k]},
            "Unexpected regional candidates")
    selected = {name:profile_source(profiles,k,pair,directions,rotation)
                for name,rotation in (("upwind",0),("reverse",180))}
    donors = dict(region=[near,far],nearest=[near],farther=[far],local=[k],
                  all_five=sorted(set(lh.SECTORS)-{k}),
                  opposite=sorted(set(lh.SECTORS)-{near,far,k}),
                  upwind=[selected["upwind"]],reverse=[selected["reverse"]])
    rates = {"no_flag":(0.,0)}
    for method in METHODS[:-1]:
        base = method.removesuffix("_clock")
        keys = donors[base]
        require((k in keys)==(base=="local"),"Target leaked into transfer")
        source = [r for r in train if r["station"] in keys and r["setup"]==p["setup"]]
        require(len(source)==15*len(keys) and
                len({(r["station"],r["date"]) for r in source})==len(source),"Changed donor days")
        rates[method] = estimate(source,h,method!=base)
    for method,old in EARLIER.items():
        require(list(rates[method])==p["estimates"][old],"Different reference estimate")
    return dict(**p,rates=rates,chosen=selected)


def prepare():
    require(sha256((HERE/"outing_transfer_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Changed design")
    plans,test,sources = study.prepare()
    require(two.digest(plans)==study.CHOICES,"Changed starts")
    train,before = study.predict(plans,test,sources)
    require(two.digest(before)==study.ESTIMATES,"Changed prior fits")
    xy,_,profiles,_ = lh.sources()
    require(all(tuple(profiles[k]["coordinates"])==xy[k] for k in xy),"Profile not at station")
    pairs = {k:neighbors(xy,k) for k in sorted(xy)}
    order = sorted(xy)
    bearings = {}
    for d in sorted({datetime.fromisoformat(r["date"]) for r in before}):
        name,url = prior.request(xy,d)
        receipt, = [x for x in sources["history"][1] if x["file"]==name]
        raw = (prior.ROOT/name).read_bytes()
        require(receipt["url"]==url and receipt["sha256"]==sha256(raw).hexdigest(),
                "Changed direction source")
        bearings[d] = lh.validate(json.loads(raw),d,order)
    result = []
    for p in before:
        k,d,h = p["station"],datetime.fromisoformat(p["date"]),p["hours"]["first"]
        angles = []
        if h is not None:
            grid = bearings[d][k]
            begin = p["first"]+(h-9)*prior.HOUR
            i = (begin-d)//prior.HOUR
            require(grid["time"][i:i+3]==[(begin+j*prior.HOUR).isoformat(timespec="minutes") for j in range(3)],
                    "Mismatched UTC targets")
            angles = grid["wind_direction_10m"][i:i+3]
        result.append(predict(train,p,pairs[k],profiles,angles))
    return result,test,sources,pairs


def bounds(rows,method,ref):
    """Use the same possible outcome for both forecasts on a missing date."""
    intervals = []
    for r in rows:
        p,b = (r["rates"][m][0] for m in (method,ref))
        y = r["outcomes"]["first"]
        changes = [(p-z)**2-(b-z)**2 for z in ((0,1) if y is None else (1-y,))]
        intervals.append((min(changes),max(changes)))
    return tuple(mean(v) for v in zip(*intervals,strict=True)) if intervals else (None,None)


def score(group,method):
    rows = [r for r in group if r["rates"]]
    flags = caught = false = missed = unclear = empty = 0
    errors = []
    for row in rows:
        p,n = row["rates"][method]
        require(0<=p<=1 and n>=0,"Invalid probability")
        empty += method.endswith("_clock") and n==0
        alert = p>.5
        flags += alert
        met = row["outcomes"]["first"]
        if met is None:
            unclear += alert
        else:
            errors.append((p-(1-met))**2)
            caught += alert and met==0
            false += alert and met==1
            missed += not alert and met==0
    ref = PAIRED.get(method,"region")
    low,high = bounds(rows,method,"region")
    secondary_low,secondary_high = bounds(rows,method,ref)
    require(caught+false+unclear==flags,"Review outcomes do not add up")
    return dict(method=method,days=len(group),offers=len(rows),resolved=len(errors),
                brier=mean(errors) if errors else None,low=low,high=high,
                paired=ref,paired_low=secondary_low,paired_high=secondary_high,
                flags=flags,caught=caught,false_flags=false,missed=missed,flag_unknown=unclear,empty=empty)


def output(scored,pairs):
    rows,geography = [],[]
    for setup in SETUPS:
        all_days = [r for r in scored if r["setup"]==setup]
        groups = [("all","all",all_days)]
        for issue in sorted({r["issue"] for r in all_days}):
            groups.append(("week",issue,[r for r in all_days if r["issue"]==issue]))
        for k,((km,near),(far_km,far)) in pairs.items():
            subset = [r for r in all_days if r["station"]==k]
            groups.append(("station",k,subset))
            groups.append(("omit",k,[r for r in all_days if r["station"]!=k]))
            offers = [r["chosen"] for r in subset if r["rates"]]
            geography.append(dict(setup=setup,station=k,near=near,km=f"{km:.1f}",far=far,
                                  far_km=f"{far_km:.1f}",offers=len(offers),
                                  over_200=len(offers) if km>200 else 0,
                                  upwind_far=sum(r["upwind"]==far for r in offers),
                                  reverse_far=sum(r["reverse"]==far for r in offers),
                                  flipped=sum(r["reverse"]!=r["upwind"] for r in offers)))
        for kind,key,group in groups:
            require(len(group)==dict(all=60,week=30,station=10,omit=50)[kind],"Incomplete comparison")
            for method in METHODS:
                rows.append(dict(setup=setup,group=kind,member=key,**score(group,method)))
    require(len(rows)==360 and len(geography)==12,"Missing transfer comparisons")
    return dict(outing_transfer=rows,outing_neighbors=geography)


def run():
    forecasts,test,sources,pairs = prepare()
    require(two.digest(forecasts)==PREDICTIONS,"Changed transfer forecasts before evaluation")
    values = two.readings(test,sources["receipts"])
    scored = [study.match(r,values) for r in forecasts]
    require(two.digest(forecasts)==PREDICTIONS,"Changed estimates after joining")
    previous = study.run()
    for name,rows in previous["results"].items():
        path = HERE/"summary"/("shared_margin_"+name+".csv")
        require(lh.table(rows)==path.read_text(encoding="utf8"),"Original study changed")
    earlier = [r for r in previous["decisions"] if r["period"]=="extension"]
    for r,old in zip(scored,earlier,strict=True):
        require(all(r[k]==old[k] for k in ("station","date","setup","hours","estimates","outcomes")),
                "Original case or hours changed")
    hashes = {**previous["hashes"],**{n:lh.sha(HERE/n) for n in
                                     ("outing_transfer.py","exposure.py","exposure_study.py")}}
    return dict(design=DESIGN,predictions=PREDICTIONS,python=platform.python_version(),
                hashes=hashes,inputs=sources,results=output(scored,pairs),
                decisions=json.loads(json.dumps(scored,default=two.encode)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    for name,rows in report["results"].items():
        path = HERE/"summary"/(name+".csv")
        text = lh.table(rows)
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(text)
        print(lh.table([r for r in rows if r.get("group","all")=="all"]),end="")
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        lh.stability.save(ROOT,report)
