"""Two days of one-sided wind measurements before a newer forecast. Retrospective only."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from math import fsum, isfinite
from pathlib import Path
import platform
from statistics import mean
from urllib.parse import urlencode

import acquire
from collect import require
from evaluate import KMH
import local_hours as lh
from paired_errors import table
import prospective
import stability

HERE = Path(__file__).resolve().parent
ROOT = lh.ROOT.parent/"sensor-v1"
DESIGN = "88fb1b00c3794ffa319d24f0edb68402c3e5f5f0a616d0014e204c98d3f34f30"
FOLLOWUP = "504103358b5debb3fd9b0b5ee0b743fea40f37457bedfe2d9ae7cf1f6e73f6b2"
SNAPSHOT = "e016df70a1530e0c867e34b92005f719d2ba2686a8d3867db488444d0afed60e"
TEST = lh.ISSUES + lh.EXTENSION
ALL = lh.TRAIN + TEST
THURSDAY = timedelta(days=3)
HOUR = timedelta(hours=1)
MEASURE = (1, 2)
FUTURE = (3, 4, 5)


def digest(body):
    return sha256(body).hexdigest()


def request(xy, monday):
    require(monday in ALL and monday.weekday()==0 and prospective.digest(xy)==prospective.STATIONS,
            "Outside the frozen station weeks")
    order = sorted(lh.SECTORS)
    issue = monday+THURSDAY
    params = dict(latitude=",".join(str(xy[k][0]) for k in order),
                  longitude=",".join(str(xy[k][1]) for k in order),
                  hourly="wind_speed_10m,wind_direction_10m", models="ecmwf_ifs",
                  run=issue.strftime("%Y-%m-%dT%H:00"), forecast_hours=168,
                  cell_selection="land", wind_speed_unit="kmh", timezone="GMT")
    return issue.strftime("ifs_%Y%m%d_00.json"), acquire.RUNS+"?"+urlencode(params)


def latest(xy, fetch=False):
    require(digest((HERE/"sensor_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed sensor design")
    lock = ROOT/"design.json"
    if fetch:
        ROOT.mkdir(exist_ok=True, parents=True)
        if not lock.exists():
            with lock.open("x", encoding="utf8") as f:
                json.dump(dict(design=DESIGN, recorded=datetime.now(timezone.utc).isoformat()), f)
    record = json.loads(lock.read_bytes())
    require(record["design"]==DESIGN, "Wrong saved design")
    if fetch:
        for monday in ALL:
            name,url = request(xy, monday)
            body = acquire.capture(ROOT, name, url)
            lh.validate(json.loads(body), monday+THURSDAY, sorted(lh.SECTORS))
    receipts = [json.loads(s) for s in (ROOT/"manifest.jsonl").read_text().splitlines()]
    require(len(receipts)==len(ALL)==9, "Missing or extra Thursday issue")
    runs = {}
    for monday in ALL:
        name,url = request(xy, monday)
        matches = [v for v in receipts if v["file"]==name]
        require(len(matches)==1 and matches[0]["url"]==url, "Receipt mismatch")
        r = matches[0]
        body = (ROOT/name).read_bytes()
        require(lh.timestamp(record["recorded"])<=lh.timestamp(r["fetched_utc"]) and
                digest(body)==r["sha256"] and len(body)==r["bytes"], "Changed response")
        runs[monday] = lh.validate(json.loads(body), monday+THURSDAY, sorted(lh.SECTORS))
    manifest = dict(design=record, receipts=receipts)
    actual = digest(json.dumps(manifest, sort_keys=True).encode())
    if fetch:
        print("Thursday manifest", actual)
    require(actual==SNAPSHOT, "Thursday receipt digest mismatch")
    return runs,manifest


# For each strategy name, the prediction used at the origin and destination.
ROLES = {"monday": ("monday","monday"), "thursday": ("thursday","thursday"),
         "recent": ("recent","thursday"), "old_recent": ("old_recent","monday"),
         "scaled": ("scaled","thursday"), "both_recent": ("recent","recent"),
         "both_history": ("history","history")}
METHODS = ("stay","switch",*ROLES)
CLOCK = THURSDAY + 10*HOUR


def schedule(old, new):
    """Match the two issuances to the same UTC targets for Thursday to Saturday."""
    rows = []
    for monday in ALL:
        for k,sector in lh.SECTORS.items():
            for day,hour,t in lh.targets(monday, sector):
                lead = (t-monday)//HOUR
                early = old[monday][k]
                require(early["time"][lead]==t.isoformat(timespec="minutes"), "Monday lead mismatch")
                row = dict(init=monday, station=k, sector=sector, day=day, hour=hour, valid=t,
                           monday=early["wind_speed_10m"][lead]/KMH)
                if day in MEASURE:
                    require(t+HOUR<=monday+CLOCK, "Reading after simulated opening")
                else:
                    later = new[monday][k]
                    require(day in FUTURE and t>monday+CLOCK and
                            later["time"][lead-72]==early["time"][lead], "Thursday lead mismatch")
                    row["thursday"] = later["wind_speed_10m"][lead-72]/KMH
                rows.append(row)
    require(len(rows)==len({(r["station"], r["valid"]) for r in rows})==2160, "Incomplete panel")
    return rows


def grouped(rows):
    result = defaultdict(list)
    for r in rows:
        require(r["sector"]==lh.SECTORS[r["station"]], "Station sector changed")
        result[r["init"],r["station"]].append(r)
    return result


def offset(rows, days):
    """Average the two or three daily errors equally. Require six hours per date."""
    field = "monday" if days==MEASURE else "thursday"
    require(days in (MEASURE,FUTURE) and len(rows)==len(days)*8 and
            {(r["day"],r["hour"]) for r in rows}=={(d,h) for d in days for h in lh.HOURS},
            "Unexpected offset calendar")
    errors = []
    for day in days:
        values = [r["mean"]-r[field] for r in rows if r["day"]==day and r["n"]==6]
        if len(values)<6:
            return None
        errors.append(mean(values))
    return mean(errors)


def fit(rows):
    require(all(r["init"] in lh.TRAIN for r in rows), "Evaluation in training")
    points = []
    for (init,k),group in sorted(grouped(rows).items()):
        before = offset([r for r in group if r["day"] in MEASURE], MEASURE)
        after = offset([r for r in group if r["day"] in FUTURE], FUTURE)
        points.append(dict(week=init.date().isoformat(), station=k, before=before, after=after))
    require(len(points)==24, "Missing training week")
    folds,history = {},{}
    for k in lh.SECTORS:
        support = [p["after"] for p in points if p["station"]==k and p["after"] is not None]
        require(len(support)>=3, "Insufficient station history")
        history[k] = mean(support)
    for region in lh.CLOCKS:
        support = [p for p in points if lh.SECTORS[p["station"]]!=region
                   and p["before"] is not None and p["after"] is not None]
        donors = sorted({p["station"] for p in support})
        denom = fsum(p["before"]**2 for p in support)
        require(len(donors)>=2 and len(support)>=8 and denom>0, "Insufficient slope support")
        slope = fsum(p["before"]*p["after"] for p in support)/denom
        folds[region] = dict(donors=donors, n=len(support), slope=slope)
    return dict(points=points, folds=folds, history=history)


def predict(history, future, model):
    require(all(r["init"] in TEST and r["day"] in MEASURE and r["valid"]+HOUR<=r["init"]+CLOCK
                for r in history), "Unavailable measurement")
    corrections = {key:offset(g, MEASURE) for key,g in grouped(history).items()}
    result = []
    for r in future:
        init,k = r["init"],r["station"]
        require(init in TEST and r["day"] in FUTURE and r["valid"]>init+CLOCK and
                r["sector"]==lh.SECTORS[k] and not {"mean","y","passed","n"}.intersection(r),
                "Wrong target or labels in prediction")
        fold = model["folds"][r["sector"]]
        require(all(lh.SECTORS[s]!=r["sector"] for s in fold["donors"]), "Geographic leakage")
        delta = corrections[init,k]
        x = delta if delta is not None else 0
        old,new = r["monday"],r["thursday"]
        speeds = dict(monday=old, thursday=new, recent=max(0,new+x), old_recent=max(0,old+x),
                      scaled=max(0,new+fold["slope"]*x), history=max(0,new+model["history"][k]))
        require(all(isfinite(v) and v>=0 for v in speeds.values()), "Invalid speed")
        result.append(dict(**r, delta=delta, speeds=speeds))
    return result


def count(rows, field):
    return sum(r["speeds"][field]<=lh.LIMIT for r in rows)


def scenarios(rows, pairs):
    groups = grouped(rows)
    for init in TEST:
        for a,b,_ in pairs:
            for origin,target in ((a,b),(b,a)):
                stay,away = groups[init,origin],groups[init,target]
                for g in (stay,away):
                    require(len(g)==24 and {(r["day"],r["hour"]) for r in g}==
                            {(d,h) for d in FUTURE for h in lh.HOURS}, "Incomplete travel period")
                for setup in lh.SETUPS:
                    move = [r for r in away if r["day"]>3 or r["hour"]>=setup]
                    gains = {m:count(move,y)-count(stay,x) for m,(x,y) in ROLES.items()}
                    calls = {m:g>=3 for m,g in gains.items()}
                    yield dict(init=init, origin=origin, target=target, sector=lh.SECTORS[origin],
                               setup=setup, gains=gains, calls=dict(stay=False, switch=True, **calls),
                               support=stay[0]["delta"] is not None)


def attach(decisions, observations):
    groups = grouped(observations)
    for c in decisions:
        stay = groups[c["init"],c["origin"]]
        move = [r for r in groups[c["init"],c["target"]] if r["day"]>3 or r["hour"]>=c["setup"]]
        require(len(stay)==24 and len(move)==33-c["setup"], "Wrong number of observed slots")
        lo,hi = lh.bounds(stay,move)
        yield dict(**c, low=lo, high=hi,
                   outcome="met" if lo>=18 else "short" if hi<18 else "unclear")


def outcomes(cases, method):
    called = [c for c in cases if c["calls"][method]]
    added = [c for c in called if not c["calls"]["thursday"]]
    removed = [c for c in cases if c["calls"]["thursday"] and not c["calls"][method]]
    def counts(group, prefix=""):
        return {prefix+k:sum(c["outcome"]==k for c in group) for k in ("met","short","unclear")}
    called_keys = {(c["init"],c["origin"],c["target"]) for c in called}
    opposing = sum((t,b,a) in called_keys for t,a,b in called_keys)//2
    scale = 6*len(cases)
    return dict(starts=len(cases), measured=sum(c["support"] for c in cases),
                chances=sum(c["outcome"]=="met" for c in cases), calls=len(called), **counts(called),
                missed=sum(c["outcome"]=="met" and not c["calls"][method] for c in cases),
                opposing_pairs=opposing, **counts(added,"add_"), **counts(removed,"drop_"),
                gain_low=sum(c["low"] for c in called)/scale,
                gain_high=sum(c["high"] for c in called)/scale,
                delta_low=(sum(c["low"] for c in added)-sum(c["high"] for c in removed))/scale,
                delta_high=(sum(c["high"] for c in added)-sum(c["low"] for c in removed))/scale)


def skill(rows, method):
    kept = [r for r in rows if r["n"]==6]
    errors = [r["speeds"][method]-r["mean"] for r in kept]
    weeks = {(r["init"],r["station"]) for r in rows}
    measured = {(r["init"],r["station"]) for r in rows if r["delta"] is not None}
    return dict(station_weeks=len(weeks), measured=len(measured), hours=len(rows), complete=len(kept),
                mae=mean(map(abs,errors)) if errors else None, bias=mean(errors) if errors else None)


def sensitivity(cases):
    """Post hoc exclusions. Never refit a model on one of these slices."""
    noon = [c for c in cases if c["setup"]==12]
    groups = [("all","all",noon)]
    for k in sorted({c["origin"] for c in noon}):
        groups.append(("origin",k,[c for c in noon if c["origin"]==k]))
        groups.append(("omit_origin",k,[c for c in noon if c["origin"]!=k]))
        groups.append(("omit_station",k,[c for c in noon if k not in (c["origin"],c["target"])]))
    for t in TEST:
        groups.append(("omit_week",(t+THURSDAY).date().isoformat(),[c for c in noon if c["init"]!=t]))
    for kind,key,rows in groups:
        for m in ("thursday","recent","scaled"):
            short = [c for c in rows if c["calls"][m] and c["outcome"]=="short"]
            yield dict(group=kind, key=key, method=m, **outcomes(rows,m),
                       loss=sum(c["high"]<0 for c in short), modest=sum(c["low"]>=0 for c in short),
                       sign_unknown=sum(c["low"]<0<=c["high"] for c in short))


def summarize(rows, cases):
    scores,travel = [],[]
    paired = {c["origin"] for c in cases}
    for init in (None,*TEST):
        for region in ("all",*lh.CLOCKS):
            def keep(r):
                return (init is None or r["init"]==init) and (region=="all" or r["sector"]==region)
            meta = dict(thursday=(init+THURSDAY).date().isoformat() if init else "all", sector=region)
            panel = [r for r in rows if r["station"] in paired and keep(r)]
            for method in ("monday","thursday","recent","old_recent","scaled","history"):
                scores.append(dict(**meta, method=method, **skill(panel,method)))
            for setup in lh.SETUPS:
                group = [c for c in cases if keep(c) and c["setup"]==setup]
                for method in METHODS:
                    travel.append(dict(**meta, setup=setup, method=method, **outcomes(group,method)))
    return dict(skill=scores, travel=travel, sensitivity=list(sensitivity(cases)))


def serial(rows):
    return [{k:v.isoformat() if isinstance(v,datetime) else v for k,v in r.items()} for r in rows]


def prepare():
    """Recreate forecasts and calls without joining any evaluation outcomes."""
    require(digest((HERE/"sensor_sensitivity.md").read_text(encoding="utf8").encode())==FOLLOWUP,
            "Changed sensitivity design")
    xy,receipts,_,pairs = lh.sources()
    tz = lh.check_atlas_clock()
    new,manifest = latest(xy)
    old,extension = lh.extension(xy)
    for init in lh.TRAIN+lh.ISSUES:
        path = lh.study.PILOT/init.strftime("ifs_%Y%m%d_00.json")
        body = path.read_bytes()
        require(digest(body)==receipts[path.name]["sha256"], "Changed pilot forecast")
        old[init] = lh.validate(json.loads(body),init,acquire.PILOT+acquire.AIRPORTS)
    calendar = schedule(old,new)
    train = lh.observed([r for r in calendar if r["init"] in lh.TRAIN],receipts)
    model = fit(train)
    evaluation = [r for r in calendar if r["init"] in TEST]
    history = lh.observed([r for r in evaluation if r["day"] in MEASURE],receipts)
    future = [r for r in evaluation if r["day"] in FUTURE]
    predictions = predict(history,future,model)
    decisions = list(scenarios(predictions,pairs))
    require(len(decisions)==120 and len(predictions)==720, "Missing forecasts or decisions")
    bound = digest(json.dumps([serial(predictions),serial(decisions)],sort_keys=True,allow_nan=False).encode())
    files = ("sensor.py","local_hours.py","sampling.py","exposure_study.py","exposure_sources.py",
             "evaluate.py","collect.py","acquire.py","prospective.py","paired_errors.py",
             "move_study.py","wind.js","stability.py")
    metadata = dict(design=DESIGN, followup=FOLLOWUP, inputs=receipts, extension=extension, thursday=manifest,
                hashes={f:digest((HERE/f).read_bytes()) for f in files}, node_tz=tz,
                python=platform.python_version(), model=model, training=serial(train),
                readings=serial(history), prediction_digest=bound)
    return metadata,predictions,decisions


def run():
    metadata,predictions,decisions = prepare()
    observed = lh.observed(predictions,metadata["inputs"])
    cases = list(attach(decisions,observed))
    return dict(**metadata, evaluation=serial(observed), cases=serial(cases), **summarize(observed,cases))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fetch",action="store_true",help="Fetch missing historical Thursday issues only")
    group.add_argument("--verify",action="store_true")
    group.add_argument("--save",action="store_true")
    group.add_argument("--csv",choices=("travel","skill","sensitivity"))
    args = parser.parse_args()
    if args.fetch:
        latest(lh.sources()[0],True)
        return
    result = run()
    if args.save:
        print("Private report",stability.save(ROOT,result).name)
    for key in ("skill","travel","sensitivity"):
        if args.verify:
            path = HERE/"summary"/("sensor_"+key+".csv")
            require(path.read_text(encoding="utf8")==table(result[key]),"Changed "+key+" table")
        if args.csv==key:
            print(table(result[key]),end="")
        elif not args.csv and key!="sensitivity":
            print(table([r for r in result[key] if r["thursday"]==r["sector"]=="all"
                         and r.get("setup",12)==12]),end="")


if __name__=="__main__":
    main()
