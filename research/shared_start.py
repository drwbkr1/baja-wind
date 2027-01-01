"""Three-hour station decisions with two historical IFS runs. Autumn development data only."""
import argparse
from datetime import timedelta
from hashlib import sha256
import json
from math import isfinite
import platform

from collect import require
import local_hours as lh
import start_update as prior
import two_hours as two

HERE = lh.HERE
OUTPUT = HERE/"summary"/"shared_start.csv"
ROOT = lh.ROOT.parent/"shared-start-v1"
DESIGN = "4a4a6405396e38e8daa7d25760b24a7e56141aeca5e1ebd2b2caace52b5d440e"
METHODS = ("fixed","monday","latest","both")
SETUPS = (9,12)
SELECTIONS = "87ac9483f8c335e592ffae70a9e37eaac18a0e6b1ec2b60ee383e46b85bbb992"


def starts(values,ready):
    require(ready in SETUPS and len(values)==8 and all(isfinite(v) and 0<=v<=500 for v in values),
            "Invalid station day")
    return [h for h in range(ready,15) if max(values[h-9:h-6])<=9]


def choices(old,new,ready):
    a,b = starts(old,ready),starts(new,ready)
    both = sorted(set(a)&set(b))
    return dict(fixed=ready,monday=min(a,default=None),latest=min(b,default=None),
                both=min(both,default=None),shared=both)


def prepare():
    require(sha256((HERE/"shared_start_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Changed study design")
    prior.check_design()
    rows,receipts,_,_,manifest,clock = lh.forecast_panel()
    test = [r for r in rows if r["init"] in two.TEST]
    require(two.projection(test,"station init day hour valid speed angle sector x")==two.PREDICTORS
            and lh.LIMIT==9 and lh.SECTORS==prior.SECTORS,"Changed original forecasts")
    updates,history = prior.load_updates(lh.sources()[0])
    plans = []
    for day in two.days(test,two.TEST):
        row = day[0]
        t,k = row["init"],row["station"]
        d = t+timedelta(days=row["day"])
        first = prior.dates(d,k)[2]
        require(t<d<first and first==row["valid"] and first+8*prior.HOUR<prior.LOCK,
                "Changed date or UTC offset")
        old = [r["speed"] for r in day]
        new = prior.speeds(updates[d][k],d,first)
        for ready in SETUPS:
            plans.append(dict(period="extension" if t in lh.EXTENSION else "development",
                              issue=t.date().isoformat(),date=d.date().isoformat(),station=k,
                              first=first,setup=ready,**choices(old,new,ready)))
    require(len(plans)==len({(r["station"],r["date"],r["setup"]) for r in plans})==300,
            "Expected 150 distinct station days at each setup")
    return plans,test,dict(receipts=receipts,extension=manifest,history=history,node_tz=clock)


def score(plan,samples):
    require(len(samples)==48 and all(v in (1,0,None) for v in samples),"Incomplete schedule")
    windows = {h:samples[6*(h-9):6*(h-6)] for h in range(plan["setup"],15)}
    labels = {h:two.event(values) for h,values in windows.items()}
    outcomes = {}
    for method in METHODS:
        h = plan[method]
        truth = labels.get(h)
        require(h is None or h in labels,"Start outside local hours")
        outcomes[method] = dict(met=truth,partial=h is not None and None in windows[h],
                                other=truth==0 and 1 in labels.values(),
                                other_shared=truth==0 and any(labels[x]==1 for x in plan["shared"]))
    return dict(**plan,outcomes=outcomes)


def summarize(group,method):
    c = dict.fromkeys(("offered","success","failure","unknown","abstained","incomplete_failure",
                       "other_success","other_shared_success","unchanged","shifted","added","withdrawn",
                       "helped","hurt","tied","unresolved","low","high"),0)
    for row in group:
        out = row["outcomes"][method]
        first,after = row["latest"],row[method]
        if after is None:
            c["abstained"] += 1
        else:
            c["offered"] += 1
            c[{1:"success",0:"failure",None:"unknown"}[out["met"]]] += 1
            c["incomplete_failure"] += out["partial"] and out["met"]==0
            c["other_success"] += out["other"]
            c["other_shared_success"] += out["other_shared"]
        if first==after:
            c["unchanged"] += 1
            continue
        c["added" if first is None else "withdrawn" if after is None else "shifted"] += 1
        a = row["outcomes"]["latest"]["met"] if first is not None else 0
        b = out["met"] if after is not None else 0
        c["low"] += int(b==1)-int(a!=0)
        c["high"] += int(b!=0)-int(a==1)
        c["unresolved" if None in (a,b) else "tied" if a==b else "helped" if b else "hurt"] += 1
    require(len(group)==c["offered"]+c["abstained"]==c["success"]+c["failure"]+c["unknown"]+c["abstained"]
            ==c["unchanged"]+c["shifted"]+c["added"]+c["withdrawn"]
            ==c["unchanged"]+c["helped"]+c["hurt"]+c["tied"]+c["unresolved"],
            "Incomplete outcome counts")
    return dict(method=method,days=len(group),**c)


def results(scored):
    output = []
    for period in ("extension","development"):
        for setup in SETUPS:
            rows = [r for r in scored if r["period"]==period and r["setup"]==setup]
            groups = [("all","all",rows)]
            for issue in sorted({r["issue"] for r in rows}):
                groups.append((issue,"all",[r for r in rows if r["issue"]==issue]))
            for station in sorted(lh.SECTORS):
                groups.append(("all",station,[r for r in rows if r["station"]==station]))
            for issue,station,g in groups:
                for method in METHODS:
                    output.append(dict(period=period,issue=issue,station=station,setup=setup,**summarize(g,method)))
    require(len(output)==152,"Expected pooled, week and station summaries")
    return output


def run():
    plans,test,sources = prepare()
    require(two.digest(plans)==SELECTIONS,"Changed starts before joining readings")
    readings = two.readings(test,sources["receipts"])
    scored = []
    for plan in plans:
        samples = [v for i in range(8) for v in readings[plan["station"],plan["first"]+i*prior.HOUR]]
        scored.append(score(plan,samples))
    require(two.digest(plans)==SELECTIONS,"Choices changed during scoring")
    files = ("shared_start.py","start_update.py","two_hours.py","local_hours.py","sampling.py",
             "acquire.py","prospective.py","evaluate.py","wind.js","paired_errors.py")
    return dict(design=DESIGN,predictions=SELECTIONS,inputs=sources,python=platform.python_version(),
                hashes={n:lh.sha(HERE/n) for n in files},
                decisions=json.loads(json.dumps(scored,default=two.encode)),results=results(scored))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    content = lh.table(report["results"])
    if args.verify or args.save and OUTPUT.exists():
        require(OUTPUT.read_text(encoding="utf8")==content,"Changed shared start results")
    if args.save:
        if not OUTPUT.exists():
            with OUTPUT.open("x",encoding="utf8",newline="") as f:
                f.write(content)
        ROOT.mkdir(parents=True,exist_ok=True)
        lh.stability.save(ROOT,report)
    print(lh.table([r for r in report["results"] if r["station"]==r["issue"]=="all"]),end="")
