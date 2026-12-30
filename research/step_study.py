"""Test the spacing of hourly IFS gusts and its effect on hypothetical stays."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
import json
from math import cos, isclose, radians, sqrt
import subprocess

from beach_change import eligible
from collect import require
from evaluate import distance
from offer_study import compare
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, SLOTS, gulf, inputs, offset, stamp
from sites import DATA
from stability import save

PLAN = "fa7667e6d9fda8b6c640d992dfaf558e799024eb164e9fa4ad4be43c21c02665"
STEPS = (*range(91), *range(93, 145, 3), *range(150, 211, 6))
GAPS = {(a+j): (a, b) for a, b in zip(STEPS, STEPS[1:]) for j in range(1, b-a)}
SECTIONS = (("control", 6, 90, 3), ("later", 90, 144, 3),
            ("control", 6, 90, 6), ("later", 144, 210, 6))
METHODS = ("original", "gust", "vector")


def interpolate(a, b, c, d, t):
    """Straight chord and a Hermite curve with centered endpoint slopes."""
    chord = b + t*(c-b)
    ease = t*t*(3-2*t)
    curve = b + ease*(c-b) + t*(1-t)*((1-t)*(c-a)-t*(d-b))/2
    return chord, max(0, curve)


def differences(series, start, stop, width):
    # Preserve decimal inputs and exact fractions of a step. For example a
    # difference of exactly 0.5 km/h must be included at the tolerance boundary.
    samples = {h:Fraction(str(series[h])) for h in range(start,stop+1)}
    for h in range(start+width, stop-width, width):
        a, b, c, d = [samples[h+j*width] for j in (-1, 0, 1, 2)]
        for j in range(1, width):
            value = samples[h+j]
            line, curve = interpolate(a, b, c, d, Fraction(j,width))
            yield abs(value-line), abs(value-curve), not min(b, c) <= value <= max(b, c)


def reconstruction(grids):
    for section, start, stop, width in SECTIONS:
        errors = [v for series in grids for v in differences(series, start, stop, width)]
        n = len(errors)
        require(n == len(grids)*((stop-start)//width-2)*(width-1), "Missing comparisons")
        line, curve, outside = zip(*errors)
        yield dict(section=section, stride=width, samples=n, linear_kmh=float(sum(line)/n),
                   cubic_kmh=float(sum(curve)/n), linear_within=sum(v<=.5 for v in line)/n,
                   cubic_within=sum(v<=.5 for v in curve)/n, outside=sum(outside)/n)


def at(grid, h, method):
    require(0 < h <= STEPS[-1] and method in METHODS, "Cannot bracket hour")
    speed, gust = grid["speed"], grid["gust"]
    if method == "original" or h not in GAPS:
        return speed[h], gust[h]
    a, b = GAPS[h]
    t = (h-a)/(b-a)
    v = speed[h]
    if method == "vector":
        # Length of the weighted sum, without averaging compass angles.
        turn = radians(grid["direction"][a]-grid["direction"][b])
        u, w = speed[a]*(1-t), speed[b]*t
        v = sqrt(max(0, u*u + w*w + 2*u*w*cos(turn)))
    return v, gust[a] + t*(gust[b]-gust[a])


def longest(slots):
    best = None
    for start in slots:
        if start-1 in slots:
            continue
        end = start+1
        while end in slots:
            end += 1
        if best is None or end-start > best["end"]-best["start"]:
            best = dict(start=start, end=end)
    return best


def day(grid, base, method):
    scores = []
    for h in range(base, base+24):
        speed, gust = at(grid, h, method)
        scores.append(100-min(75, 5*max(0, speed/1.609344-5))-min(25, max(0, gust/1.609344-15)))
    main = sum(scores[9:17])/8
    general = .75*main + .25*sum(scores[:9]+scores[17:])/16
    return main, general, [i for i in range(9, 17) if scores[i] >= 80]


def checked(run, pool, method, actual):
    """Rebuild local dates and selections independently of JS day buckets."""
    require(len(actual) == len(pool) and {r["id"] for r in actual} == set(pool), "Wrong starts")
    dates, units, decisions = {}, {}, {}
    init, fetched = stamp(run["init"]), stamp(run["fetched"])
    grids = run["data"]
    cell = lambda k: (grids[k]["lat"], grids[k]["lon"])
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    for item in actual:
        k = item["id"]
        local = fetched-offset(pool[k])
        first = datetime.combine(local.date()+timedelta(days=1), datetime.min.time())
        leads = (first+offset(pool[k])-init)//HOUR
        for i, (j, js_day, js_general, n, best) in zip(range(7), item["days"], strict=True):
            base = leads+24*i
            values = day(grids[k], base, method)
            daytime, general, slots = values
            require(j == base and isclose(daytime, js_day, abs_tol=1e-8) and
                    isclose(general, js_general, abs_tol=1e-8) and n == len(slots)
                    and best == longest(slots), "Different daily scores or stretch")
            dates[k,first.date()+timedelta(days=i)] = values
            units[cell(k), pool[k]["state"], i] = (base, slots)
    for item in actual:
        k = item["id"]
        for length, (names, ids, kind, target) in zip((5, 7), item["plans"], strict=True):
            days = sorted(d for a,d in dates if a == k)[:length]
            require([datetime.strptime(t, "%b %d, %Y").date() for t in names] == days, "Wrong dates")
            home = [dates[k,d] for d in days]
            choices = {}
            for b, site in pool.items():
                if site["fee_status"] not in ("free_reported","free_verified") or cell(k)==cell(b):
                    continue
                km = distance(xy[k], xy[b])
                if km <= 100 and all((b,d) in dates for d in days):
                    choices[b] = compare(home, [dates[b,d] for d in days], km)
            order = sorted(choices, key=lambda b: (not choices[b]["wind"], -choices[b]["rank"],
                                                    choices[b]["km"], b))
            move = bool(order and choices[order[0]]["wind"])
            result = ("move",order[0]) if move else ("stay" if choices else "watch", k)
            require(order == ids and (kind,target) == result, "Different search or drive")
            decisions[length,k] = result
    return units, decisions


def changes(original, alternate, length):
    days, plans = original
    other, revised = alternate
    require(days.keys()==other.keys() and plans.keys()==revised.keys(), "Inconsistent pairs")
    row = dict(dates=0, hours=0, between=0, gained=0, lost=0, stretch=0,
               stay=0, watch=0, move=0, added=0, dropped=0, switched=0)
    for key,(base,slots) in days.items():
        if key[-1] >= length:
            continue
        start, after = other[key]
        require(base==start, "Clock shift")
        row["dates"] += 1
        row["hours"] += 8
        row["between"] += sum(base+h in GAPS for h in range(9,17))
        row["gained"] += len(set(after)-set(slots))
        row["lost"] += len(set(slots)-set(after))
        row["stretch"] += longest(slots)!=longest(after)
    for key,(kind,place) in plans.items():
        if key[0] != length:
            continue
        new,dest = revised[key]
        row[kind] += 1
        row["added"] += new=="move" and kind!="move"
        row["dropped"] += new!="move" and kind=="move"
        row["switched"] += new==kind=="move" and dest!=place
    return row


def run():
    require(digest((HERE/"step_design.md").read_text(encoding="utf8").encode())==PLAN, "Plan changed")
    source, manifest = inputs()
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    require(len(pool)==32, "Different camp panel")
    proc = subprocess.run(["node", "step_study.js"], input=json.dumps(source).encode(),
                          cwd=HERE, stdout=subprocess.PIPE, check=True, timeout=120)
    app = json.loads(proc.stdout)
    for h, info in zip(range(216), app["schedule"], strict=True):
        spacing = 1 if h<=90 else 3 if h<=144 else 6
        require(info==dict(hours=spacing,between=h not in STEPS), "Wrong step display")
    grids, receipts, rows = [], [], []
    # Follow-up after seeing the switches. Count each directed pair once
    # across horizons and issues, keeping both endpoints private.
    pairs, changed_issues = set(), set()
    for slot, fc, browser in zip(SLOTS, source["runs"], app["results"], strict=True):
        receipts.append(fc and fc["fetched"])
        if not fc:
            require(browser is None, "Substituted forecast")
            continue
        cells = {(g["lat"],g["lon"]):g["gust"] for g in fc["data"].values()}
        grids.extend(cells.values())
        methods = {m:checked(fc, pool, m, b) for m,b in zip(METHODS, browser, strict=True)}
        for m in METHODS[1:]:
            for key, before in methods["original"][1].items():
                after = methods[m][1][key]
                if before != after:
                    changed_issues.add(slot)
                    pairs.update((key[1],b) for kind,b in (before,after) if kind=="move")
            for length in (5,7):
                counts = changes(methods["original"], methods[m], length)
                rows.append(dict(init=fc["init"], method=m, days=length, **counts))
    totals = []
    for m in METHODS[1:]:
        for length in (5,7):
            net = Counter()
            for r in rows:
                if r["days"]==length and r["method"]==m:
                    net.update({k:v for k,v in r.items() if k not in ("init","method","days")})
            totals.append(dict(init="all", method=m, days=length, **net))
    spacing = list(reconstruction(grids))
    report = dict(plan=PLAN, roster=gulf.NEW[0], files=manifest, receipts=receipts, exact_spacing=True,
                  changed_pairs=len(pairs), changed_issues=len(changed_issues),
                  spacing=spacing, choices=totals+rows)
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--csv", choices=("choices","spacing"))
    args = parser.parse_args()
    report = run()
    if not args.csv:
        print("Changed decisions involved", report["changed_pairs"], "directed pairs across",
              report["changed_issues"], "issues")
    for key in ("spacing","choices"):
        if args.verify:
            require((HERE/"summary"/f"step_{key}.csv").read_text(encoding="utf8")==table(report[key]),
                    "Table changed")
        if not args.csv or args.csv==key:
            print(table(report[key] if args.csv else report[key][:4]), end="")
    if args.save:
        folder = DATA/"experiments"/"steps-v1"
        folder.mkdir(exist_ok=True, parents=True)
        save(folder, report)
