"""Five local days of wind. Retrospective station experiment only, never an atlas correction."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from math import exp, fsum, isfinite
from pathlib import Path
import platform
import subprocess
from urllib.parse import urlencode

import acquire
from collect import require
from evaluate import KMH
import exposure_study as study
from exposure_sources import sha
from move_study import TERRAIN, frozen
import prospective
from sampling import TRAIN, ISSUES, read_minutes
import stability
from paired_errors import table

HERE = Path(__file__).resolve().parent
ROOT = study.ROOT.parent/"local-hours-v1"
DESIGN = "9b769ab0cdf79266bbe6bfd9b862c74947e34869badfcef185ddfc604def5f03"
EXTENSION = (datetime(2026,11,30), datetime(2026,12,7))
SECTORS = study.CENTERS
CLOCKS = {"north": "BC", "south": "BCS"}
LIMIT = 9
HOURS = tuple(range(9,17))
SETUPS = (9,12,15)
PENALTY = 0.01
TIME = ("speed","day",*(f"local{h}" for h in HOURS))
DIRECTION = (*TIME,"east","north")
FEATURES = {"speed":("speed",), "clock":TIME, "direction":DIRECTION,
            "geography":(*DIRECTION,"hill","sea"), "reverse":(*DIRECTION,"reverse_hill","reverse_sea")}
METHODS = ("raw","donor_rate",*FEATURES,"local_rate","local_offset")
# The extension manifests are fixed after initial acquisition.
EXTENSION_DIGEST = "f64813fdde349595b7ca0eb92fda10934d234a494b25867c84c0e29324874832"


def timestamp(value):
    t = datetime.fromisoformat(value)
    require(t.tzinfo and t <= datetime.now(timezone.utc),"Missing or future receipt clock")
    return t


def sources():
    design = (HERE/"local_hours_design.md").read_text(encoding="utf-8")
    require(sha256(design.encode()).hexdigest()==DESIGN,"Study design changed")
    xy,_,_,receipts = study.inputs(study.PILOT)
    prior = frozen(study.ROOT/f"transfer-{TERRAIN[:20]}.json",TERRAIN)
    require(prior["pilot"]==receipts and set(prior["panels"])==set(SECTORS),"Panel changed")
    pairs = prospective.pairs(xy)
    require(len(pairs)==4 and all(SECTORS[a]==SECTORS[b] for a,b,_ in pairs),"Pairs changed")
    return xy,receipts,prior["panels"],pairs


def request(xy,init):
    require(init in EXTENSION and prospective.digest(xy)==prospective.STATIONS,"Unexpected data request")
    order = sorted(SECTORS)
    params = dict(latitude=",".join(str(xy[k][0]) for k in order),
                  longitude=",".join(str(xy[k][1]) for k in order),
                  hourly="wind_speed_10m,wind_direction_10m",models="ecmwf_ifs",
                  run=init.strftime("%Y-%m-%dT%H:00"),forecast_hours=168,
                  cell_selection="land",wind_speed_unit="kmh",timezone="GMT")
    return init.strftime("ifs_%Y%m%d_00.json"),acquire.RUNS+"?"+urlencode(params)


def validate(payload,init,order):
    require(isinstance(payload,list) and len(payload)==len(order),"Unexpected IFS response")
    points,grids = {},{}
    times = [(init+timedelta(hours=h)).isoformat(timespec="minutes") for h in range(168)]
    for k in SECTORS:
        i = order.index(k)
        g = payload[i]
        hourly = g["hourly"]
        require(g.get("location_id",0)==i and g["utc_offset_seconds"]==0 and hourly["time"]==times,
                "Location order or forecast clock changed")
        points[k] = g["latitude"],g["longitude"]
        for field,unit,limit in (("wind_speed_10m","km/h",500),("wind_direction_10m","°",360)):
            seq = hourly[field]
            require(g["hourly_units"][field]==unit and len(seq)==168 and
                    all(type(x) in (int,float) and 0<=x<=limit for x in seq),"Incomplete IFS field")
        grids[k] = hourly
    require(prospective.digest(points)==prospective.CELLS and len(set(points.values()))==6,
            "Changed or shared model point")
    return grids


def extension(xy, fetch=False):
    if fetch:
        ROOT.mkdir(exist_ok=True,parents=True)
        lock = ROOT/"design.json"
        if not lock.exists():
            with lock.open("x",encoding="utf8") as out:
                json.dump(dict(design=DESIGN,recorded=datetime.now(timezone.utc).isoformat()),out)
        for issue in EXTENSION:
            name,url = request(xy,issue)
            acquire.capture(ROOT,name,url)
    record = json.loads((ROOT/"design.json").read_bytes())
    require(record["design"]==DESIGN,"Wrong recorded design")
    receipts = [json.loads(line) for line in (ROOT/"manifest.jsonl").read_text().splitlines()]
    require(len(receipts)==2,"Require both historical issues with unique receipts")
    runs = {}
    for init in EXTENSION:
        name,url = request(xy,init)
        matches = [r for r in receipts if r["file"]==name]
        require(len(matches)==1 and matches[0]["url"]==url,"Missing or repeated extension issue")
        receipt = matches[0]
        body = (ROOT/name).read_bytes()
        require(timestamp(record["recorded"])<=timestamp(receipt["fetched_utc"])
                and len(body)==receipt["bytes"] and sha256(body).hexdigest()==receipt["sha256"],
                "Changed historical response or receipt")
        runs[init] = validate(json.loads(body),init,sorted(SECTORS))
    manifest = dict(design=record,receipts=receipts)
    digest = sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    if fetch:
        print("Verified extension receipt digest",digest)
    require(digest==EXTENSION_DIGEST,"Changed extension receipts")
    return runs,manifest


def targets(issue,region):
    """Tuesday through Saturday only. No selected date straddles the clock change."""
    require(issue in TRAIN+ISSUES+EXTENSION and region in CLOCKS,"Outside the frozen calendar")
    offset = 8 if region=="north" and issue not in TRAIN else 7
    for day in range(1,6):
        for hour in HOURS:
            yield day,hour,issue+timedelta(days=day,hours=hour+offset)


def check_atlas_clock():
    cases = [dict(state=CLOCKS[region],utc=t.isoformat()+"Z",hour=hour,
                  date=(init+timedelta(days=day)).date().isoformat())
             for init in TRAIN+ISSUES+EXTENSION for region in CLOCKS
             for day,hour,t in targets(init,region)]
    script = """
    const W=require('./wind.js'), assert=require('node:assert/strict');
    for(const c of JSON.parse(require('node:fs').readFileSync(0,'utf8'))){
      const utc=Date.parse(c.utc), p=W.local(utc,c.state);
      assert.equal(p.hour,c.hour);
      assert.equal(new Date(p.date+' 00:00 UTC').toISOString().slice(0,10),c.date);
      assert.equal(W.local(utc+3599999,c.state).hour,c.hour);
    }
    console.log(process.versions.node,process.versions.tz);
    """
    return subprocess.run(["node","-e",script],cwd=HERE,input=json.dumps(cases).encode(),
                          check=True,stdout=subprocess.PIPE,timeout=30).stdout.decode().strip()


def make_rows(runs,panels):
    rows = []
    for init,grids in sorted(runs.items()):
        for k,sector in SECTORS.items():
            g = grids[k]
            for day,hour,valid in targets(init,sector):
                n = (valid-init)//timedelta(hours=1)
                require(g["time"][n]==valid.isoformat(timespec="minutes"),"Lead mismatch")
                speed,angle = g["wind_speed_10m"][n]/KMH,g["wind_direction_10m"][n]
                row = dict(init=init,valid=valid,station=k,sector=sector,hour=hour,
                           day=day,speed=speed,angle=angle)
                features = study.features(row,panels[k])
                x = {f:features[f] for f in ("speed","east","north","hill","sea","reverse_hill","reverse_sea")}
                x.update({f"local{h}":int(hour==h) for h in HOURS},day=day)
                rows.append(dict(**row,x=x))
    require(len({(r["station"],r["valid"]) for r in rows})==len(rows)==9*6*40,"Repeated or missing hour")
    return rows


def observed(rows,receipts):
    """Read just scheduled minutes. Exclude ambiguous slots instead of treating them as calm."""
    out = []
    for k in SECTORS:
        subset = [r for r in rows if r["station"]==k]
        clocks = {r["valid"]+timedelta(minutes=m) for r in subset for m in range(0,60,10)}
        path = study.PILOT/(k+".csv")
        require(sha(path)==receipts[path.name]["sha256"],"Report changed before matching")
        with path.open(encoding="utf-8-sig",newline="") as handle:
            speeds = read_minutes(handle,clocks)
        for r in subset:
            values = [speeds.get(r["valid"]+timedelta(minutes=m)) for m in range(0,60,10)]
            good = [v for v in values if v is not None]
            passed = sum(v<=LIMIT for v in good)
            out.append(dict(**r,n=len(good),passed=passed,y=passed/6 if len(good)==6 else None,
                            mean=fsum(good)/6 if len(good)==6 else None))
    return out


def logistic(train,columns):
    """Penalized logistic fit to six equally weighted binary readings per complete hour."""
    import numpy as np
    x = np.asarray([[r["x"][f] for f in columns] for r in train],dtype=float)
    y = np.asarray([r["y"] for r in train],dtype=float)
    require(len(y)>0 and np.isfinite(x).all() and np.isfinite(y).all() and
            (y>=0).all() and (y<=1).all() and 0<y.mean()<1,"Invalid fitting data")
    mu,sd = x.mean(axis=0),x.std(axis=0)
    use = sd>1e-12
    z = np.column_stack((np.ones(len(y)),(x[:,use]-mu[use])/sd[use]))
    penalty = np.eye(z.shape[1])*PENALTY
    penalty[0,0] = 0
    w = np.zeros(z.shape[1])
    for step in range(60):
        eta = z@w
        p = np.exp(-np.logaddexp(0.,-eta))
        gradient = z.T@(p-y)/len(y)+penalty@w
        error = float(np.abs(gradient).max())
        if error<1e-10:
            break
        hessian = (z.T*(p*(1-p)))@z/len(y)+penalty
        w -= np.linalg.solve(hessian,gradient)
    else:
        raise ValueError("Logistic fit did not converge")
    slopes = np.zeros(len(columns))
    slopes[use] = w[1:]/sd[use]
    return dict(intercept=float(w[0]-mu@slopes),slope=dict(zip(columns,slopes.tolist())),
                center=mu.tolist(),scale=sd.tolist(),steps=step,gradient=error)


def predict(fit,x):
    v = fit["intercept"]+fsum(x[k]*w for k,w in fit["slope"].items())
    require(isfinite(v),"Non-finite linear predictor")
    if v>=0:
        return 1/(1+exp(-v))
    return exp(v)/(1+exp(v))


def fit_models(train,omit=False):
    require(all(r["init"] in TRAIN for r in train),"Evaluation issue in fit")
    require(all(r["sector"]==SECTORS[r["station"]] for r in train),"Station changed region")
    good = [r for r in train if r["n"]==6]
    def hourly(group,minimum):
        rates = {}
        for h in HOURS:
            obs = [r["y"] for r in group if r["hour"]==h]
            require(len(obs)>=minimum,"Insufficient hourly history")
            rates[h] = fsum(obs)/len(obs)
        return rates
    local,folds = {},{}
    for k in SECTORS:
        group = [r for r in good if r["station"]==k]
        local[k] = dict(rate=hourly(group,10),n=len(group),
                        offset=fsum(r["mean"]-r["speed"] for r in group)/len(group))
    for sector in CLOCKS:
        donors = sorted(k for k in SECTORS if SECTORS[k]!=sector and not (omit and k=="CABOPULMO"))
        group = [r for r in good if r["station"] in donors]
        require(len(donors)>=2 and all(r["sector"]!=sector for r in group),"Geographic leakage")
        folds[sector] = dict(donors=donors,n=len(group),rate=hourly(group,10*len(donors)),
                             fits={m:logistic(group,f) for m,f in FEATURES.items()})
    return dict(local=local,folds=folds)


def forecast(test,models):
    result = []
    for r in test:
        require(r["init"] in ISSUES+EXTENSION and not {"y","n","mean","passed"}.intersection(r),
                "Unexpected issue or labels in prediction")
        target = r["station"]
        require(SECTORS[target]==r["sector"],"Unexpected target region")
        fold = models["folds"][r["sector"]]
        require(target not in fold["donors"],"Target present in training")
        local = models["local"][target]
        h = r["hour"]
        prob = dict(raw=int(r["speed"]<=LIMIT),donor_rate=fold["rate"][h],
                    local_rate=local["rate"][h],local_offset=int(r["speed"]+local["offset"]<=LIMIT))
        prob.update({m:predict(fit,r["x"]) for m,fit in fold["fits"].items()})
        require(set(prob)==set(METHODS) and all(0<=p<=1 for p in prob.values()),"Invalid forecast")
        result.append(prob)
    return result


def forecast_panel():
    """Validate the frozen nine issues and build the local clock without joining targets."""
    xy,receipts,panels,pairs = sources()
    version = check_atlas_clock()
    runs,manifest = extension(xy)
    for init in TRAIN+ISSUES:
        path = study.PILOT/init.strftime("ifs_%Y%m%d_00.json")
        body = path.read_bytes()
        require(sha256(body).hexdigest()==receipts[path.name]["sha256"],"Pilot forecast changed")
        runs[init] = validate(json.loads(body),init,acquire.PILOT+acquire.AIRPORTS)
    rows = make_rows(runs,panels)
    return rows,receipts,panels,pairs,manifest,version


def prepare():
    rows,receipts,panels,pairs,manifest,version = forecast_panel()
    train = observed([r for r in rows if r["init"] in TRAIN],receipts)
    test = [r for r in rows if r["init"] not in TRAIN]
    fits = {name:fit_models(train,omit=name=="omit") for name in ("six","omit")}
    scores = {name:forecast(test,model) for name,model in fits.items()}
    for r,normal,sensitive in zip(test,scores["six"],scores["omit"],strict=True):
        if r["sector"]=="south":
            require(normal==sensitive,"Southern evaluation changed despite identical donors")
        r.update(prob=normal,omit=sensitive)
    return test,train,fits,pairs,receipts,manifest,version


def brier(r,p):
    """Mean error against six binary reports, not error against the fraction."""
    require(r["n"]==6 and 0<=p<=1 and 0<=r["passed"]<=6,"Invalid scoring hour")
    y = r["passed"]/6
    return y*(1-p)**2+(1-y)*p**2


def travel_cases(rows,pairs,methods=METHODS):
    # The two local clocks are compared by date and local hour, never by row index.
    points = defaultdict(dict)
    for r in rows:
        key = r["day"],r["hour"]
        group = points[r["init"],r["station"]]
        require(key not in group,"Duplicate local slot")
        group[key] = r
    for issue in ISSUES+EXTENSION:
        for a,b,_ in pairs:
            for start,end in ((a,b),(b,a)):
                for setup in SETUPS:
                    here,there = points[issue,start],points[issue,end]
                    require(set(here)==set(there) and len(here)==40,"Incomplete pair calendar")
                    stay = list(here.values())
                    move = [r for (d,h),r in there.items() if d>1 or h>=setup]
                    require(len(move)==40-(setup-9),"Wrong setup loss")
                    low,high = bounds(stay,move)
                    estimates = {}
                    for label in ("prob","omit"):
                        estimates[label] = {m:fsum(r[label][m] for r in move)-
                                            fsum(r[label][m] for r in stay) for m in methods}
                    yield dict(init=issue,sector=SECTORS[start],origin=start,target=end,setup=setup,
                               low=low,high=high,**estimates)


def bounds(stay,move):
    """Exact bounds in counts of passing scheduled reports. One equivalent hour is six."""
    def interval(rows):
        require(all(0<=r["passed"]<=r["n"]<=6 for r in rows),"Invalid report count")
        passed = sum(r["passed"] for r in rows)
        return passed,passed+sum(6-r["n"] for r in rows)
    a,b = interval(stay)
    c,d = interval(move)
    return c-b,d-a


def trips(group,label,method):
    called = [c for c in group if method=="switch" or
              (method!="stay" and c[label][method]>=5-1e-10)]
    yes = sum(c["low"]>=30 for c in called)
    no = sum(c["high"]<30 for c in called)
    available = sum(c["low"]>=30 for c in group)
    return dict(starts=len(group),bounded=sum(c["low"]!=c["high"] for c in group),
                opportunities=available,calls=len(called),met=yes,short=no,unresolved=len(called)-yes-no,
                missed=available-yes,net_low=sum(c["low"] for c in called)/(6*len(group)),
                net_high=sum(c["high"] for c in called)/(6*len(group)))


def hourly(rows,label,method):
    kept = [r for r in rows if r["n"]==6]
    count = len(kept)
    return dict(scheduled=len(rows),complete=count,missing_reports=sum(6-r["n"] for r in rows),
                forecast=fsum(r[label][method] for r in kept)/count if count else None,
                observed=fsum(r["y"] for r in kept)/count if count else None,
                brier=fsum(brier(r,r[label][method]) for r in kept)/count if count else None)


def summarize(rows,cases):
    skill,travel = [],[]
    for period,weeks in (("extension",EXTENSION),("development",ISSUES)):
        for week in (None,*weeks):
            issues = weeks if week is None else (week,)
            for region in ("all","north","south"):
                def selected(r):
                    return r["init"] in issues and (region=="all" or r["sector"]==region)
                hours = [r for r in rows if selected(r)]
                for label in (("prob","omit") if region=="north" else ("prob",)):
                    meta = dict(period=period,issue=week.date().isoformat() if week else "all",sector=region,
                                donors="omit_cabo_pulmo" if label=="omit" else "all")
                    subsets = {"day":hours}
                    if region=="north":
                        subsets.update(overlap=[r for r in hours if r["valid"].hour in range(16,24)],
                                       added=[r for r in hours if r["valid"].hour==0])
                        require(len(subsets["overlap"])==7*len(subsets["added"]) and
                                len(hours)==8*len(subsets["added"]),"Clock partition failed")
                    for window,subset in subsets.items():
                        for m in METHODS:
                            skill.append(dict(**meta,window=window,method=m,**hourly(subset,label,m)))
                    for setup in SETUPS:
                        group = [c for c in cases if selected(c) and c["setup"]==setup]
                        for m in ("stay","switch",*METHODS):
                            travel.append(dict(**meta,setup=setup,method=m,**trips(group,label,m)))
    return dict(skill=skill,travel=travel)


def run():
    import numpy
    test,train,models,pairs,receipts,manifest,version = prepare()
    # No test outcomes are provided to model building. Bind every prediction first.
    serial = lambda rows: [dict(r,init=r["init"].isoformat(),valid=r["valid"].isoformat()) for r in rows]
    fingerprint = sha256(json.dumps(serial(test),sort_keys=True,allow_nan=False).encode()).hexdigest()
    rows = observed(test,receipts)
    cases = list(travel_cases(rows,pairs))
    require(len(cases)==5*4*2*len(SETUPS),"Missing drive scenarios")
    code = ("local_hours.py","exposure.py","exposure_study.py","sampling.py","evaluate.py","acquire.py",
            "collect.py","prospective.py","paired_errors.py","wind.js","move_study.py","exposure_sources.py")
    return dict(design=DESIGN,extension=manifest,inputs=receipts,terrain=TERRAIN,penalty=PENALTY,
                python=platform.python_version(),numpy=numpy.__version__,node_tz=version,
                hashes={k:sha(HERE/k) for k in code},prediction_digest=fingerprint,models=models,
                training=serial(train),evaluation=serial(rows),
                cases=[dict(c,init=c["init"].isoformat()) for c in cases],**summarize(rows,cases))


def demo():
    """Small invented sample. Run the actual speed model without any private files."""
    train = [dict(x={"speed":s},y=count/6) for s,count in
             [(3,6),(5,5),(7,4),(9,3),(11,2),(13,1),(15,0)]]
    fit = logistic(train,("speed",))
    print("Synthetic example. Every hour repeats the same forecast at each location.")
    for speed in (8,7,6):
        home = predict(fit,{"speed":9})
        away = predict(fit,{"speed":speed})
        print(f"Here at 9 mph: {home:.1%} chance of passing. Away at {speed} mph: {away:.1%}.")
        for setup in SETUPS:
            gain = (40-(setup-9))*away-40*home
            print(f"  Setup {setup:02d}:00   gain {gain:5.2f} hours   clears five? {gain>=5}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--demo",action="store_true",help="Fit a toy example without private data")
    action.add_argument("--fetch",action="store_true",help="Only missing historical forecasts at public stations")
    action.add_argument("--save",action="store_true")
    action.add_argument("--verify",action="store_true")
    action.add_argument("--csv",choices=("skill","travel"))
    args = parser.parse_args()
    if args.demo:
        demo()
        return
    if args.fetch:
        extension(sources()[0],True)
        return
    report = run()
    if args.save:
        print("Private report",stability.save(ROOT,report).name)
    if args.verify:
        for key in ("skill","travel"):
            target = HERE/"summary"/("local_hours_"+key+".csv")
            require(target.read_text(encoding="utf8")==table(report[key]),"Changed "+key+" scores")
    if args.csv:
        print(table(report[args.csv]),end="")
        return
    for key in ("skill","travel"):
        print(table([r for r in report[key] if r["period"]=="extension" and r["issue"]=="all"
                     and r["sector"]=="all" and r.get("setup",12)==12]),end="")


if __name__=="__main__":
    main()
