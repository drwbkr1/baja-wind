"""Would choosing a drive for a fixed two-hour outing help? Offline development panel."""
import argparse
from hashlib import sha256
from collections import Counter, defaultdict
import csv
import json
import platform

from collect import require
import local_hours as lh
from local_hours import HERE, table
import two_hours as two

PLAN = "bcb8e26ec6414d9fc5090880cb3c1921c63197d5884229fb4ee214e9a6555b1d"
PRIOR = "d7f788c205eb99794027c08ab85b16e798e5026f820efb53fd32323e51e8411f"
FROZEN = "4a59efbd142343adf3d819234d5018146eb594be1fe20441970b4ee7fb7cf1e3"
ROOT = lh.ROOT.parent/"outing-v1"
METHODS = two.DRIVES


def dates_available(group, start, moving):
    """Each five-day prediction names one local hour, even across a clock change."""
    require(start in two.HOURS and [r["day"] for r in group] == [1,2,3,4,5],
            "Invalid start or missing outing date")
    counts = Counter()
    for r in group:
        require(not {"readings","labels"}.intersection(r), "Outcomes in choices")
        if moving and start < 12 and r["day"] == 1:
            continue
        for m in METHODS[2:]:
            values = r["results"]["all"]["scores"][m]
            require(len(values) == 7 and all(0 <= p <= 1 for p in values), "Invalid probabilities")
            counts[m] += values[start-9] >= .5
    return counts


def choose(predicted, trips):
    groups = defaultdict(list)
    for r in predicted:
        groups[r["init"],r["station"]].append(r)
    result = []
    for trip in trips:
        if trip["setup"] != 12:
            continue
        t,a,b = (trip[k] for k in ("init","origin","target"))
        flexible = trip["results"]["all"]["calls"]
        for start in two.HOURS:
            home = dates_available(groups[t,a], start, False)
            away = dates_available(groups[t,b], start, True)
            fixed = dict(stay=False,switch=True,**{m:away[m]>home[m] for m in METHODS[2:]})
            require(set(flexible)==set(fixed)==set(METHODS), "Changed methods")
            result.append(dict(init=t,origin=a,target=b,sector=trip["sector"],start=start,
                               flexible=flexible,fixed=fixed,home=dict(home),away=dict(away)))
    keys = {(r["init"],r["origin"],r["target"],r["start"]) for r in result}
    require(len(result)==len(keys)==5*8*7, "Changed pair or date coverage")
    return result


def prepare():
    require(sha256((HERE/"outing_design.md").read_text(encoding="utf8").encode()).hexdigest()==PLAN,
            "Design changed")
    require(sha256((HERE/"two_hours_design.md").read_text(encoding="utf8").encode()).hexdigest()==two.DESIGN,
            "Changed earlier comparison")
    test,train,_,pairs,receipts,manifest,clock = lh.prepare()
    require(two.projection(train,"station valid n passed speed angle x mean")==two.TRAINING and
            two.projection(test,"station init day hour valid speed angle sector x")==two.PREDICTORS,
            "Forecast panel changed")
    model = two.fit(train)
    predictions = [two.predict(group,model) for group in two.days(test,two.TEST)]
    original = list(two.trips(predictions,pairs))
    require(two.digest([predictions,original])==PRIOR, "Earlier predictions or trips changed")
    cases = choose(predictions,original)
    return cases, test, predictions, dict(receipts=receipts,extension=manifest,terrain=lh.TERRAIN,
                                        model=model,node_tz=clock,penalty=lh.PENALTY)


def weights(case):
    """Signed contribution of each observed date to moving instead of staying."""
    start = case["start"]
    terms = Counter()
    for day in range(1,6):
        terms[case["init"],case["origin"],day,start] -= 1
        if day>1 or start>=12:
            terms[case["init"],case["target"],day,start] += 1
    return terms


def bounds(coefficients, observed):
    low = high = 0
    for key,w in coefficients.items():
        label = observed[key]
        if label is None:
            low += min(w,0)
            high += max(w,0)
        else:
            require(label in (0,1), "Invalid observation flag")
            low += w*label
            high += w*label
    return low,high


def effect(group, observed, method, rule, reference="stay", baseline="fixed"):
    """Combine contributions before bounding gaps. Every group has one start hour."""
    require(len({c["start"] for c in group})==1, "Mixed start hours")
    net = Counter()
    for c in group:
        difference = int(c[rule][method])-int(c[baseline][reference])
        if difference:
            for key,w in weights(c).items():
                net[key] += difference*w
    return bounds(net,observed)


def summarize(group, observed, method):
    observations = [bounds(weights(c),observed) for c in group]
    row = dict(method=method,starts=len(group),possible=sum(lo>=1 for lo,_ in observations),
               unresolved=sum(lo<1<=hi for lo,hi in observations))
    for rule in ("flexible","fixed"):
        calls = [v for v,c in zip(observations,group,strict=True) if c[rule][method]]
        hits = sum(lo>=1 for lo,_ in calls)
        losses = sum(hi<0 for _,hi in calls)
        ties = sum(lo==hi==0 for lo,hi in calls)
        unknown = sum(lo<1<=hi for lo,hi in calls)
        low,high = effect(group,observed,method,rule)
        result = dict(calls=len(calls),met=hits,lost=losses,tied=ties,unknown=unknown,
                      tie_or_loss=len(calls)-hits-losses-ties-unknown,missed=row["possible"]-hits,
                      low=low,high=high)
        row.update({rule+"_"+k:v for k,v in result.items()})
    row["added"] = sum(c["fixed"][method] and not c["flexible"][method] for c in group)
    row["removed"] = sum(c["flexible"][method] and not c["fixed"][method] for c in group)
    row["change_low"],row["change_high"] = effect(group,observed,method,"fixed",method,"flexible")
    row["vs_direction_low"],row["vs_direction_high"] = effect(group,observed,method,"fixed","direction")
    require(row["fixed_calls"]-row["flexible_calls"]==row["added"]-row["removed"], "Unbalanced calls")
    return row


def results(cases, observed):
    rows = []
    with (HERE/"summary/two_hours_drives.csv").open(encoding="utf8") as stream:
        previous = {(r["period"],r["issue"],r["sector"],r["method"]):int(r["calls"])
                    for r in csv.DictReader(stream) if r["setup"]=="12" and r["donors"]=="all"}
    for period,weeks in (("extension",lh.EXTENSION),("development",lh.ISSUES)):
        for issue in (None,*weeks):
            date = str(issue.date()) if issue else "all"
            for sector in ("all",*lh.CLOCKS):
                hours = two.HOURS if issue is None and sector=="all" else (12,)
                for start in hours:
                    group = [c for c in cases if c["init"] in weeks and (not issue or c["init"]==issue)
                             and (sector=="all" or c["sector"]==sector) and c["start"]==start]
                    for m in METHODS:
                        r = summarize(group,observed,m)
                        require(r["flexible_calls"]==previous[period,date,sector,m],
                                "Mismatch with original flexible choice")
                        rows.append(dict(period=period,issue=date,sector=sector,start=start,**r))
    return rows


def run():
    import numpy
    cases,test,predictions,meta = prepare()
    require(two.digest(cases)==FROZEN, "Different decisions before verification")
    panel = list(two.observed(predictions,two.readings(test,meta["receipts"])))
    observed = {(r["init"],r["station"],r["day"],h):r["labels"][h-9]
                for r in panel for h in two.HOURS}
    require(len(observed)==150*7, "Incomplete verification")
    rows = results(cases,observed)
    require(two.digest(cases)==FROZEN, "Changed calls during verification")
    files = ("outing.py","two_hours.py","local_hours.py","exposure_study.py","exposure.py",
             "exposure_sources.py","sampling.py","wind.js","collect.py","acquire.py","evaluate.py",
             "prospective.py","move_study.py","paired_errors.py","stability.py")
    evidence = json.loads(json.dumps(dict(cases=cases,panel=panel),default=two.encode))
    return dict(**meta,**evidence,rows=rows,plan=PLAN,original=PRIOR,binding=FROZEN,
                python=platform.python_version(),numpy=numpy.__version__,
                hashes={f:lh.sha(HERE/f) for f in files})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--csv",action="store_true")
    args = parser.parse_args()
    report = run()
    rows = report["rows"]
    if args.verify:
        require((HERE/"summary/outing.csv").read_text(encoding="utf8")==table(rows),
                "Published counts changed")
    if args.save:
        ROOT.mkdir(exist_ok=True,parents=True)
        lh.stability.save(ROOT,report)
    main = [r for r in rows if r["period"]=="extension" and r["issue"]==r["sector"]=="all"
            and r["start"]==12]
    print(table(rows if args.csv else main),end="")
