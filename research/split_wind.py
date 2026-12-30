"""Same hypothetical wind changes, two separate autumn checks. Offline only."""
import argparse
from itertools import product
import json
from math import isfinite

from collect import require
from paired_errors import table
import sensor
from sensor import HERE, digest, lh, serial
import stability

ROOT = sensor.ROOT.parent/"split-wind-v1"
DESIGN = "49f23a3cdf8479811a4fcc8f72661e2f73596fbeb37bf5beae43b840e0c4108f"
# Both original sensor reports agree on these two ordered records.
FORECASTS = "6f7f455d2a6755334f3da19524051c2575a01209a3ce3a9cdbb8d69d576bf556"
CASES = "f50993b88e5c48bba82012b12de8ebde1ad3680e5d3226ef4d0e33c0dce45126"
SHIFTS = {"base": (0,0), "calmer": (-2,0), "windier": (0,2), "split": (-1,1)}
RULES = (*SHIFTS,"singles","all","stay")
METHODS = ("thursday","scaled")


def fingerprint(data):
    return digest(json.dumps(data,sort_keys=True,allow_nan=False).encode())


def decide(here,there):
    """Compare qualifying hours after discarding pre-setup slots at the destination."""
    require(all(isfinite(x) and x>=0 for x in here+there),"Invalid predicted speed")
    def count(xs,shift):
        return sum(max(0,x+shift)<=lh.LIMIT for x in xs)
    gains = {k:count(there,b)-count(here,a) for k,(a,b) in SHIFTS.items()}
    require(max(gains.values())==gains["base"],"Adverse change improved gain")
    calls = {k:v>=3 for k,v in gains.items()}
    singles = calls["calmer"] and calls["windier"]
    calls.update(singles=singles,all=singles and calls["split"],stay=False)
    return dict(gains=gains,calls=calls)


def predict(rows,decisions):
    require(all(not {"passed","mean","n","y"}.intersection(r) for r in rows),"Outcomes in predictions")
    groups = sensor.grouped(rows)
    output = []
    for c in decisions:
        require(c["init"] in sensor.TEST and c["setup"] in lh.SETUPS and
                not {"low","high","outcome"}.intersection(c),"Invalid decision inputs")
        def speeds(site,field,setup):
            window = groups[c["init"],site]
            require(len(window)==24 and {(r["day"],r["hour"]) for r in window}==
                    set(product(sensor.FUTURE,lh.HOURS)),"Incomplete comparison")
            return [r["speeds"][field] for r in window if r["day"]>3 or r["hour"]>=setup]
        away = speeds(c["target"],"thursday",c["setup"])
        forecasts = {}
        for method in METHODS:
            case = decide(speeds(c["origin"],method,9),away)
            require(case["gains"]["base"]==c["gains"][method] and
                    case["calls"]["base"]==c["calls"][method],"Changed initial call")
            forecasts[method] = case
        output.append(forecasts)
    return output


def score(rows,method,rule):
    """All counts use scheduled reports. Unchanged decisions cancel in paired comparisons."""
    def takes(r,key):
        return r["examples"][method]["calls"][key]
    chosen = [r for r in rows if takes(r,rule)]
    dropped = [r for r in rows if takes(r,"base") and not takes(r,rule)]
    require(rows and all(takes(r,"base") for r in chosen),"Not a subset of first calls")
    unit = 6*len(rows)
    met = sum(r["low"]>=18 for r in chosen)
    short = sum(r["high"]<18 for r in chosen)
    return dict(starts=len(rows),calls=len(chosen),met=met,short=short,
                unclear=len(chosen)-met-short,loss=sum(r["high"]<0 for r in chosen),
                missed=sum(r["low"]>=18 for r in rows)-met,
                dropped_met=sum(r["low"]>=18 for r in dropped),
                dropped_loss=sum(r["high"]<0 for r in dropped),
                gain_low=sum(r["low"] for r in chosen)/unit,
                gain_high=sum(r["high"] for r in chosen)/unit,
                delta_low=-sum(r["high"] for r in dropped)/unit,
                delta_high=-sum(r["low"] for r in dropped)/unit)


def station_table(cases):
    for issue,sector,setup in product((None,*sensor.TEST),("all",*lh.CLOCKS),lh.SETUPS):
        rows = [r for r in cases if (not issue or r["init"]==issue) and r["setup"]==setup
                and (sector=="all" or r["sector"]==sector)]
        for method,rule in product(METHODS,RULES):
            yield dict(thursday=(issue+sensor.THURSDAY).date().isoformat() if issue else "all",
                       sector=sector,setup=setup,method=method,rule=rule,**score(rows,method,rule))


def atlas_table(autumn):
    for week,pairs,rows in stability.move_weeks(autumn):
        counts = dict.fromkeys(("neither","singles_only","split_only","both"),0)
        later = {"next_"+k:0 for k in counts}
        for row in rows:
            def short(key):
                return row["windTest"][key]["result"] not in ("passes","conditional")
            singles = short("calmer") or short("windier")
            key = ("neither","singles_only","split_only","both")[int(singles)+2*short("split")]
            counts[key] += 1
            later["next_"+key] += bool(row["first"]["originalMoveMisses"])
        yield dict(week_utc=week,moves=len(rows),cell_pairs=pairs,**counts,**later)


def run():
    require(digest((HERE/"split_wind_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed plan")
    meta,rows,decisions = sensor.prepare()
    require(meta["prediction_digest"]==FORECASTS,"Previous station predictions changed")
    forecasts = predict(rows,decisions)
    bound = fingerprint([FORECASTS,forecasts])
    observed = lh.observed(rows,meta["inputs"])
    cases = list(sensor.attach(decisions,observed))
    require(fingerprint(serial(cases))==CASES,"Previous station outcomes changed")
    for case,examples in zip(cases,forecasts,strict=True):
        case["examples"] = examples
    autumn = stability.replay(stability.ROOT)
    require(stability.wind_test_csv(autumn)==(HERE/"summary"/"wind_test.csv").read_text(encoding="utf8"),
            "Original move comparison changed")
    files = ("split_wind.py","stability.js","planner.js","outlook.py","sites.py")
    return dict(design=DESIGN,hashes={f:digest((HERE/f).read_bytes()) for f in files},
                inputs=meta,prediction_digest=bound,previous_cases=CASES,
                observed=serial(observed),cases=serial(cases),autumn=autumn,
                stations=list(station_table(cases)),atlas=list(atlas_table(autumn)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    for key in ("stations","atlas"):
        path = HERE/"summary"/("split_"+key+".csv")
        data = table(report[key])
        if args.verify:
            require(path.read_text(encoding="utf8")==data,"Changed "+key+" table")
        elif args.save and not path.exists():
            with path.open("x",encoding="utf8",newline="") as output:
                output.write(data)
        print(table([r for r in report[key] if key=="atlas" or
                     r["thursday"]==r["sector"]=="all" and r["setup"]==12]),end="")
    if args.save:
        ROOT.mkdir(exist_ok=True,parents=True)
        print("Private report",stability.save(ROOT,report).name)


if __name__=="__main__":
    main()
