"""Autumn development replay of simultaneous three-day station errors. Offline."""
import argparse
from collections import defaultdict
import csv
from datetime import timedelta
import hashlib
import io
from itertools import permutations
import json
from pathlib import Path
import platform
from statistics import mean, pstdev

import benchmark as base
from collect import require
from exposure_study import FIRST, WEEK, PILOT, inputs
import prospective as protocol

ROOT = PILOT.parent/"experiments"/"pair-errors-v1"
DESIGN = "2a75da8c8a7f06503ddb261045a2fb866708cad6690860151f9c34003d4ef312"
FOLLOWUP = "4929a150f90b6b3585f1135e4b1444824cabdc87ac6d8d5a01757203cd6dccae"
METHODS = ("raw","offset","station_hour","history","center","paired","crossed")
SUPPORT = (("complete",8),("six_per_day",6))
EPS = 1e-9


def windows(issues, pairs):
    for init in issues:
        for day, lead in [(0,"1-3"), (3,"4-6")]:
            times = [init+timedelta(days=day+d,hours=h) for d in range(3) for h in base.HOURS]
            for a,b,km in pairs:
                yield dict(issue=init.date().isoformat(),lead=lead,a=a,b=b,km=km,
                           sector=protocol.SECTORS[a]), times


def stations(row):
    return row["a"],row["b"]


def key(row):
    return *stations(row),row["lead"]


def observed(row, times, obs):
    """Average within day on common UTC hours, then give each day one vote."""
    pair = stations(row)
    days = [[t for t in times[d:d+8] if all(obs.get((k,t)) is not None for k in pair)]
            for d in (0,8,16)]
    counts = list(map(len,days))
    if min(counts) < 6:
        return counts,None
    return counts,[mean(mean(obs[k,t] for t in day) for day in days) for k in pair]


def raw_means(row, times, speeds):
    pair = [[speeds.get((k,t)) for t in times] for k in stations(row)]
    return None if any(None in values for values in pair) else list(map(mean,pair))


def calibrate(training, pairs):
    """Retain signed corrections (observed minus forecast) for complete pairs only."""
    issues,speeds,obs = base._index(training,protocol.SECTORS)
    records = []
    for row,times in windows(issues,pairs):
        raw = raw_means(row,times,speeds)
        counts,actual = observed(row,times,obs)
        reason = ("forecast" if raw is None else "observations" if min(counts)<8 else None)
        error = None if reason else [y-f for y,f in zip(actual,raw)]
        records.append(dict(row,raw=raw,observed=actual,common=counts,error=error,loss=reason))
    return records


def distributions(gap, matched):
    """Empirical gap forecasts. Crossing includes the diagonal and preserves each marginal."""
    require(len(matched)>=2,"Need two complete weeks at this lead")
    errors = [r["error"] for r in matched]
    paired = [gap+x-y for x,y in errors]
    crossed = [gap+x-y for x,_ in errors for _,y in errors]
    center = mean(paired)
    require(abs(center-mean(crossed))<EPS,"Unbalanced error samples")
    return dict(history=[r["observed"][0]-r["observed"][1] for r in matched],
                center=[center],paired=paired,crossed=crossed)


def freeze(training, issues, speeds, xy, pairs):
    """Future observations are deliberately absent from this interface."""
    require(training and issues and max(r["init"] for r in training)+2*WEEK<=min(issues),
            "Need a week of separation")
    fit = calibrate(training,pairs)
    by_pair = defaultdict(list)
    for row in fit:
        if not row["loss"]:
            by_pair[key(row)].append(row)
    _,eligible,predict = base._fit(training,protocol.SECTORS,xy,())
    forecasts = []
    for row,times in windows(issues,pairs):
        a,b,lead = key(row)
        matched = by_pair[a,b,lead]
        raw = raw_means(row,times,speeds)
        reason = ("forecast" if raw is None else "training" if len(matched)<2
                  else "baseline" if a not in eligible or b not in eligible else None)
        values = {}
        if not reason:
            gap = raw[0]-raw[1]
            values = dict(raw=[gap],**distributions(gap,matched))
            excluded = frozenset([row["sector"]])
            for name in ("offset","station_hour"):
                values[name] = [mean(predict(a,t,speeds[a,t],excluded)[name] -
                                     predict(b,t,speeds[b,t],excluded)[name] for t in times)]
        forecasts.append((dict(row,raw=raw,fit_weeks=len(matched),predicted=values,loss=reason),times))
    return fit,forecasts


def verify_gap(xs,y):
    """Score the finite distribution itself, with equal mass for every element."""
    center = mean(xs)
    crps = mean(abs(x-y) for x in xs) - mean(abs(x-z) for x in xs for z in xs)/2
    p = mean(.5 if abs(x)<EPS else float(x<0) for x in xs)
    result = base._outcome(center,y)
    loss = abs(y) if result=="reversed" else abs(y)/2 if result=="forecast_tie" else 0.
    return dict(crps=crps,prob_a=p,brier=None if abs(y)<EPS else (p-int(y<0))**2,
                mean_gap=center,mae=abs(center-y),outcome=result,missed=loss)


def verify(forecasts,obs):
    results = []
    for forecast,times in forecasts:
        common,actual = observed(forecast,times,obs)
        loss = forecast["loss"] or ("observations" if actual is None else None)
        scores = {}
        if not loss:
            scores = {m:verify_gap(xs,actual[0]-actual[1]) for m,xs in forecast["predicted"].items()}
        results.append(dict(forecast,observed=actual,common=common,loss=loss,scores=scores))
    return results


def rearrange(fit,checks):
    """Post hoc control for equal sample size. Score each permutation before averaging."""
    by_pair = defaultdict(list)
    for r in fit:
        if not r["loss"]:
            by_pair[key(r)].append(r["error"])
    rows = []
    for row in checks:
        if row["loss"]:
            rows.append(None)
            continue
        pairs = by_pair[key(row)]
        require(2<=len(pairs)<=4,"Expected two to four error vectors")
        a,b = zip(*pairs)
        gap, = row["predicted"]["raw"]
        y = row["observed"][0]-row["observed"][1]
        variants = []
        for order in permutations(b):
            xs = [gap+u-v for u,v in zip(a,order)]
            variants.append(verify_gap(xs,y))
        require(variants[0]==row["scores"]["paired"],"Original pairing missing")
        require(all(abs(v["mean_gap"]-variants[0]["mean_gap"])<EPS for v in variants),
                "A rearrangement changed the mean gap")
        rows.append(variants)
    return rows


def experiment(rows,xy):
    issues,speeds,obs = base._index(rows,protocol.SECTORS)
    require(issues==[FIRST+w*WEEK for w in (0,1,2,3,5,6,7)] and
            len(rows)==56*len(issues)*len(protocol.SECTORS),"Incomplete or unexpected autumn panel")
    pairs = protocol.pairs(xy)
    require(len(pairs)==4 and all(protocol.SECTORS[a]==protocol.SECTORS[b] for a,b,_ in pairs),
            "Unexpected station pairs")
    training = [r for r in rows if r["init"] in issues[:4]]
    fit,forecasts = freeze(training,issues[4:],speeds,xy,pairs)
    return dict(fit=fit,checks=verify(forecasts,obs))


def run():
    xy,_,rows,receipts = inputs(PILOT)
    sources = ("paired_errors","exposure_study","benchmark","prospective","acquire",
               "evaluate","collect","quality","exposure_sources","exposure")
    hashes = {k:hashlib.sha256(Path(__file__).with_name(k+".py").read_bytes()).hexdigest() for k in sources}
    result = experiment(rows,xy)
    return dict(scope="Autumn 2026 retrospective development only",python=platform.python_version(),
                design_sha256=DESIGN,followup_sha256=FOLLOWUP,code_sha256=hashes,receipts=receipts,
                **result,rearrangements=rearrange(result["fit"],result["checks"]))


def save(report,folder=ROOT):
    raw = json.dumps(report,sort_keys=True,allow_nan=False).encode()
    folder.mkdir(exist_ok=True,parents=True)
    path = folder/("errors-"+hashlib.sha256(raw).hexdigest()[:20]+".json")
    if path.exists():
        require(path.read_bytes()==raw,"Report changed")
    else:
        with path.open("xb") as f:
            f.write(raw)
    return path


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out,fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:f"{v:.6f}" if isinstance(v,float) else v for k,v in row.items()})
    return out.getvalue()


def average(values):
    xs = list(values)
    return float(mean(xs)) if xs else None


def diagnostics(report):
    """Only complete simultaneous windows enter the endpoint error comparison."""
    output = []
    for phase in ("fit","checks"):
        rows = report[phase]
        for a,b,lead in sorted({key(r) for r in rows}):
            group = [r for r in rows if key(r)==(a,b,lead)]
            clean = [r for r in group if min(r["common"])==8 and r["raw"] is not None]
            errors = [(r["observed"][0]-r["raw"][0],r["observed"][1]-r["raw"][1]) for r in clean]
            same = sum(abs(x)>=EPS and abs(y)>=EPS and x*y>0 for x,y in errors)
            zero = sum(abs(x)<EPS or abs(y)<EPS for x,y in errors)
            training = [r for r in report["fit"] if key(r)==(a,b,lead) and not r["loss"]]
            dist = distributions(0,training) if len(training)>=2 else None
            output.append(dict(phase=phase,a=a,b=b,lead=lead,possible=len(group),complete=len(clean),
                same_sign=same,opposite_sign=len(clean)-same-zero,zero=zero,
                endpoint_mae_mph=average(abs(z) for e in errors for z in e),
                gap_mae_mph=average(abs(x-y) for x,y in errors),
                beyond_2=sum(abs(x-y)>2+EPS for x,y in errors),
                paired_sd_mph=pstdev(dist["paired"]) if phase=="fit" and dist else None,
                crossed_sd_mph=pstdev(dist["crossed"]) if phase=="fit" and dist else None))
    return table(output)


def groups(rows):
    yield "all",rows
    for sector in ("north","south"):
        yield sector,[r for r in rows if r["sector"]==sector]
    yield "within_100km",[r for r in rows if r["km"]<=100]
    yield "omit_cabo_pulmo",[r for r in rows if "CABOPULMO" not in stations(r)]
    for field in ("issue","lead"):
        for name in sorted({r[field] for r in rows}):
            yield field+"_"+name,[r for r in rows if r[field]==name]
    for a,b in sorted({stations(r) for r in rows}):
        yield a+"_"+b,[r for r in rows if stations(r)==(a,b)]


def summary(report):
    output = []
    for support,minimum in SUPPORT:
        for label,rows in groups(report["checks"]):
            losses = [r["loss"] or ("observations" if min(r["common"])<minimum else None) for r in rows]
            for method in METHODS:
                scores = [r["scores"][method] for r,loss in zip(rows,losses) if not loss]
                events = [s["brier"] for s in scores if s["brier"] is not None]
                output.append(dict(support=support,group=label,method=method,possible=len(rows),
                    missing_forecast=losses.count("forecast"),short_fit=losses.count("training"),
                    missing_baseline=losses.count("baseline"),missing_obs=losses.count("observations"),
                    n=len(scores),crps_mph=average(s["crps"] for s in scores),
                    events=len(events),brier=average(events),gap_mae_mph=average(s["mae"] for s in scores),
                    correct=sum(s["outcome"]=="correct" for s in scores),
                    reversed=sum(s["outcome"]=="reversed" for s in scores),
                    ties=sum(s["outcome"].endswith("tie") for s in scores),
                    missed_mph=average(s["missed"] for s in scores)))
    return output


def followup(report):
    """Each comparison gets one vote regardless of the number of rearrangements."""
    rows = [dict(r,variants=v) for r,v in zip(report["checks"],report["rearrangements"],strict=True)]
    output = []
    for support,minimum in SUPPORT:
        for label,subset in groups(rows):
            cases = [r for r in subset if not r["loss"] and min(r["common"])>=minimum]
            counts = dict(support=support,group=label,n=len(cases),
                          events=sum(r["scores"]["paired"]["brier"] is not None for r in cases))
            for field in ("crps","brier"):
                eligible = [r for r in cases if r["scores"]["paired"][field] is not None]
                for method in ("paired","crossed"):
                    counts[method+"_"+field] = average(r["scores"][method][field] for r in eligible)
                counts["permuted_"+field] = average(mean(v[field] for v in r["variants"]) for r in eligible)
            output.append(counts)
    return table(output)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true",help="Store the private report locally")
    mode.add_argument("--errors",action="store_true",help="Print aggregate error diagnostics as CSV")
    mode.add_argument("--scores",action="store_true",help="Print aggregate method comparisons as CSV")
    mode.add_argument("--followup",action="store_true",help="Print the post hoc equal-size check as CSV")
    args = parser.parse_args()
    result = run()
    if args.errors:
        print(diagnostics(result),end="")
    elif args.scores:
        print(table(summary(result)),end="")
    elif args.followup:
        print(followup(result),end="")
    else:
        print(result["scope"])
        print(table([r for r in summary(result) if r["group"]=="all"]),end="")
        if args.save:
            print("Private report",save(result).name)
