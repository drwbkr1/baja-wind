"""Retrospective station gains on fixed five-day stays. No operational decisions."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
from itertools import combinations
import json
from math import fsum, isfinite
import platform
import sqlite3

from collect import HOME, require
import drive_update as prior
from drive_update import HERE, lh, table, two, wm
from gain_evidence import PREVIOUS, read_reports
from stability import save

ROOT = prior.ROOT.parent / "gain-size-v1"
DESIGN = "0b9062890613b67c8b09da9b67beca457c447b2c43dcbc298c434e23fc7a4108"
DAYS = ("monday", "tuesday")
CUTS = (5, 8, 12)
BANDS = ("negative", "below", "5-7", "8-11", "12+")
TOL = 1e-10


def band(gain):
    require(isfinite(gain) and -40 <= gain <= 37, "Invalid gain")
    return BANDS[sum(gain >= x-TOL for x in (0, *CUTS))]


def freeze(cases):
    """Make all group assignments from forecasts alone."""
    rows = []
    for case in cases:
        a, b, t = case["origin"], case["target"], case["init"]
        require(t in two.TEST and a != b and lh.SECTORS[a] == lh.SECTORS[b] == case["sector"],
                "Unexpected route or dates")
        for day, policy in zip(DAYS, ("keep","replan"), strict=True):
            for method in lh.METHODS:
                gain = case[day]["prob"][method]
                calls = [n for n in CUTS if gain >= n-TOL]
                require(bool(calls) == case["decisions"]["prob"][method][policy], "Choice changed")
                rows.append(dict(day=day, method=method, sector=case["sector"], week=t, route=(a,b),
                                 band=band(gain), gain=gain, calls=calls))
    routes = {(c["origin"],c["target"]) for c in cases}
    require(len(cases) == 40 and len(routes) == 8 and all((b,a) in routes for a,b in routes) and
            {(c["init"],c["origin"],c["target"]) for c in cases} ==
            {(w,a,b) for w in two.TEST for a,b in routes}, "Incomplete two-way panel")
    return rows


def evidence(hours, reports, cases):
    """Count ten-minute readings, validating each trip against the original block method."""
    calendar = defaultdict(dict)
    values = {}
    for h in hours:
        k, t = h["station"], h["valid"]
        slot = h["day"], h["hour"]
        slots = calendar[h["init"], k]
        require(slot not in slots and (k,t) not in values, "Repeated station time")
        slots[slot] = t
        record = reports[k,t]
        require(len(record) == 6 and all(v is None or isfinite(v) and v >= 0 for v in record),
                "Bad report")
        values[k,t] = (sum(v is not None and v <= 9 for v in record), record.count(None))
    require(len(values) == 1200 and sum(m for _,m in values.values()) == 96, "Coverage changed")
    blocks = {w:wm.intervals(h for h in hours if h["init"] == w) for w in two.TEST}
    weights = {}
    for c in cases:
        w, a, b = c["init"], c["origin"], c["target"]
        left,right = calendar[w,a],calendar[w,b]
        require(left == right and set(left) == {(d,h) for d in range(1,6) for h in range(9,17)},
                "Misaligned station hours")
        coeff = {(a,t):-1 for t in left.values()}
        coeff.update({(b,t):1 for (day,hour),t in right.items() if day > 1 or hour >= 12})
        require(len(coeff) == 77 and wm.bounds(coeff,values) ==
                wm.bounds(wm.weights([(a,b)]),blocks[w]), "Departure time or readings changed")
        weights[w,(a,b)] = coeff
    return weights,values


def order(rows):
    """Compare weeks on the same directed trip. No observation breaks a forecast tie."""
    routes = defaultdict(list)
    for r in rows:
        routes[r["route"]].append(r)
    stats = Counter()
    spans = choices = 0
    for trips in routes.values():
        require(len({r["week"] for r in trips}) == len(trips), "Repeated week")
        spans += len(trips) > 1
        ranked = False
        for x,y in combinations(trips,2):
            stats["comparisons"] += 1
            if abs(x["gain"]-y["gain"]) <= TOL:
                stats["no_choice"] += 1
                continue
            ranked = True
            if x["gain"] < y["gain"]:
                x,y = y,x
            # Distinct Tuesday-Saturday weeks have no shared station times.
            lo,hi = x["low"]-y["high"],x["high"]-y["low"]
            stats["right" if lo > 0 else "wrong" if hi < 0 else
                  "tie" if lo == hi == 0 else "uncertain"] += 1
        choices += ranked
    fields = ("comparisons","no_choice","right","wrong","tie","uncertain")
    require(stats["comparisons"] == sum(stats[k] for k in fields[1:]), "Lost comparison")
    return dict(starts=len(rows), repeated_routes=spans, ranked_routes=choices,
                **{k:stats[k] for k in fields})


def totals(rows, weights):
    counts = Counter()
    for r in rows:
        counts.update(weights[r["week"],r["route"]])
    return counts


def difference(first, second, values, n, m):
    """Sharp bounds on the difference of means, even with a shared station."""
    if not n or not m:
        return None,None
    joint = {k:first.get(k,0)*m-second.get(k,0)*n for k in first.keys() | second.keys()}
    return tuple(v/(6*n*m) for v in wm.bounds(joint,values))


def describe(rows, weights, values):
    lo,hi = wm.bounds(totals(rows,weights),values)
    n = len(rows)
    return dict(n=n, weeks=len({r["week"] for r in rows}), routes=len({r["route"] for r in rows}),
                predicted=fsum(r["gain"] for r in rows)/n if n else None,
                low=lo/(6*n) if n else None, high=hi/(6*n) if n else None,
                met=sum(r["low"] >= 30 for r in rows), short=sum(r["high"] < 30 for r in rows),
                unresolved=sum(r["low"] < 30 <= r["high"] for r in rows),
                loss=sum(r["high"] < 0 for r in rows))


def policies(rows, weights, values):
    n = len(rows)
    baseline = [r for r in rows if 5 in r["calls"]]
    base = totals(baseline,weights)
    for cut in CUTS:
        moved = [r for r in rows if cut in r["calls"]]
        info = describe(moved,weights,values)
        curr = totals(moved,weights)
        low,high = difference(curr,{},values,n,n)
        change_low,change_high = difference(curr,base,values,n,n)
        yield dict(minimum=cut, starts=n, moves=len(moved), met=info["met"], short=info["short"],
                   unresolved=info["unresolved"], loss=info["loss"],
                   missed=sum(r["low"] >= 30 for r in rows)-info["met"],
                   low=low, high=high, cost_low=low-5*len(moved)/n, cost_high=high-5*len(moved)/n,
                   change_low=change_low, change_high=change_high,
                   change_cost_low=change_low+5*(len(baseline)-len(moved))/n,
                   change_cost_high=change_high+5*(len(baseline)-len(moved))/n)


def subsets(rows, sensitivity):
    for sector in wm.SECTORS:
        yield sector,"none",[r for r in rows if sector=="all" or r["sector"]==sector]
    if sensitivity:
        for i,w in enumerate(sorted(two.TEST),1):
            yield "all","week"+str(i),[r for r in rows if r["week"]!=w]
        pairs = sorted({tuple(sorted(r["route"])) for r in rows})
        for i,pair in enumerate(pairs,1):
            yield "all","pair"+str(i),[r for r in rows if tuple(sorted(r["route"]))!=pair]


def summarize(predictions, weights, values, old):
    rows = []
    for p in predictions:
        low,high = wm.bounds(weights[p["week"],p["route"]],values)
        rows.append(dict(**p, low=low, high=high))
    reference = {(r["method"],r["sector"]):r for r in old if r["issue"]=="all" and r["donors"]=="all"}
    sizes, ranks, decisions, contrasts = [],[],[],[]
    for day in DAYS:
        for method in lh.METHODS:
            sample = [r for r in rows if r["day"]==day and r["method"]==method]
            for sector, omit, group in subsets(sample, day=="monday" and method=="raw"):
                tag = dict(day=day, method=method, sector=sector, omit=omit)
                qualified = [r for r in group if r["calls"]]
                for name,parts in (("all",group),("both5",qualified)):
                    ranks.append(dict(**tag, sample=name, **order(parts)))
                for stats in policies(group,weights,values):
                    if omit=="none" and stats["minimum"]==5:
                        ref = reference[method,sector]
                        key = "keep_" if day=="monday" else "replan_"
                        require(ref["starts"]==stats["starts"] and ref[key+"calls"]==stats["moves"]
                                and all(ref[key+k]==stats[k] for k in
                                        ("met","short","unresolved","missed","low","high")),
                                "Earlier station results changed")
                    decisions.append(dict(**tag, **stats))
                for name in BANDS:
                    members = [r for r in group if r["band"]==name]
                    sizes.append(dict(**tag, band=name, **describe(members,weights,values)))
                large = [r for r in qualified if 12 in r["calls"]]
                smaller = [r for r in qualified if 12 not in r["calls"]]
                lo,hi = difference(totals(large,weights), totals(smaller,weights),values,
                                   len(large),len(smaller))
                contrasts.append(dict(**tag, large=len(large), smaller=len(smaller), low=lo, high=hi))
    return dict(gain_size=sizes, gain_order=ranks, gain_minimum=decisions, gain_difference=contrasts)


def run():
    import numpy
    require(sha256((HERE/"gain_size_design.md").read_text(encoding="utf8").encode()).hexdigest()
            == DESIGN, "Changed study design")
    with closing(sqlite3.connect((HOME/"wind.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        original,updated,cases,meta = prior.prepare(db)
    require(two.digest([original,updated,cases])==prior.FROZEN, "Frozen choices changed")
    predictions = freeze(cases)
    selected = two.digest(predictions)
    hours = prior.matched_hours(original,updated,meta)
    previous = prior.ROOT/("replay-"+PREVIOUS[:20]+".json")
    require(lh.sha(previous)==PREVIOUS, "Earlier private replay changed")
    old = json.loads(previous.read_bytes())
    require(old["updated_digest"]==prior.FROZEN and old["update_design"]==prior.DESIGN and
            two.digest(hours)==two.digest(old["hours"]) and two.digest(cases)==two.digest(old["cases"]),
            "Forecast or report mismatch")
    for key,name in (("results","drive_update"),("pairs","drive_update_pairs")):
        published = (HERE/"summary"/(name+".csv")).read_text(encoding="utf8")
        fields = published.splitlines()[0].split(",")
        # The private JSON sorts its keys. Preserve the public column order.
        require(all(set(row)==set(fields) and len(row)==len(fields) for row in old[key]) and
                table([{k:r[k] for k in fields} for r in old[key]])==published, "Earlier table changed")
    weights,values = evidence(hours,read_reports(hours,meta["pilot"]),cases)
    result = summarize(predictions,weights,values,old["results"])
    require(selected==two.digest(predictions) and two.digest([original,updated,cases])==prior.FROZEN,
            "Selections changed after joining reports")
    sources = ("gain_size.py","drive_update.py","gain_evidence.py","local_hours.py","week_match.py",
               "two_hours.py","sampling.py","paired_errors.py")
    return dict(design=DESIGN, previous=PREVIOUS, selection=selected, python=platform.python_version(),
                numpy=numpy.__version__, code={k:lh.sha(HERE/k) for k in sources}, tables=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/(name+".csv"):table(rows) for name,rows in report["tables"].items()}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(text==path.read_text(encoding="utf8"), "Changed "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
    for rows in report["tables"].values():
        print(table([r for r in rows if r["day"]=="monday" and r["method"]=="raw"
                     and r["sector"]=="all" and r["omit"]=="none"]),end="")


if __name__=="__main__":
    main()
