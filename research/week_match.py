"""Does matching five-day forecasts to their weather week help? Offline development data."""
import argparse
import csv
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from hashlib import sha256
from itertools import permutations
import json
from math import fsum
import platform
import sqlite3
import subprocess

import collect
from collect import require, stamp
import local_hours as lh
from local_hours import HERE, table
import prospective
import start_update as archive
import two_hours as two

ROOT = lh.ROOT.parent / "week-match-v1"
DESIGN = "f0e8751bfc86fe45c2791581d106707d5bb9b4266542867fda64962f923d82a8"
FOLLOWUP = "ec223da05a8f335d9a0c06e08f1f8605c1b637250997805f669f11fc2d7d58cb"
EARLIER = "bc6bcc2eb1844971c80be3848f2a45e1b9b9152e7261491e73c2c6cccd6b876f"
FROZEN = "825a8f11bbdab2db3e6ac219aa710e2bff077daa43be93171d028634b756c59e"
LAST = datetime(2026, 12, 14)
WEEKS = (*two.TEST, LAST)
METHODS = (*lh.METHODS, "stay")
LABELS = ("prob", "omit")
SECTORS = ("all", "north", "south")
HOUR = timedelta(hours=1)


def added_forecast(db, index, panel, profiles):
    """Use only the Monday initialized before all five dates. No later forecast substitution."""
    key = "ifs/" + stamp(LAST)
    info = index[key]
    received = datetime.fromisoformat(info["fetched"])
    require(info["url"] == collect.forecast_url(LAST, panel) and
            LAST + 6*HOUR <= received < LAST + 24*HOUR, "Unexpected Monday forecast receipt")
    raw = archive.read_body(db, index, key)
    original = collect.parse_run(raw, LAST, panel)
    stored = db.execute("""SELECT init_utc,station,lead_h,valid_utc,cell_lat,cell_lon,
                           speed_kmh,from_deg,gust_kmh FROM forecast WHERE source_key=?
                           ORDER BY station,lead_h""", (key,))
    require(sorted(original) == list(stored), "Monday forecast changed")
    grids = lh.validate(json.loads(raw), LAST, list(panel))
    checks, rows = [], []
    for k, sector in lh.SECTORS.items():
        for day, date in enumerate(archive.LIVE, 1):
            first = archive.dates(date, k)[2]
            for hour in lh.HOURS:
                t = first + (hour-9)*HOUR
                lead = (t-LAST)//HOUR
                require(received < t < archive.LOCK and
                        grids[k]["time"][lead] == t.isoformat(timespec="minutes"), "Invalid target")
                checks.append([lh.CLOCKS[sector], stamp(t)+"Z", str(date.date()), hour])
                speed = grids[k]["wind_speed_10m"][lead]/lh.KMH
                angle = grids[k]["wind_direction_10m"][lead]
                r = dict(init=LAST, valid=t, hour=hour, day=day, sector=sector, station=k,
                         speed=speed, angle=angle)
                features = lh.study.features(r, profiles[k])
                x = {name:features[name] for name in ("speed","east","north","hill","sea",
                                                      "reverse_hill","reverse_sea")}
                x.update(day=day, **{f"local{h}":int(hour==h) for h in lh.HOURS})
                rows.append(dict(**r, x=x))
    script = """
    const W=require('./wind.js'), assert=require('node:assert/strict');
    for(const [state,iso,date,hour] of JSON.parse(require('node:fs').readFileSync(0,'utf8'))){
      for(const delta of [0,3599999]){
        const p=W.local(Date.parse(iso)+delta,state);
        assert.equal(p.hour,hour);
        assert.equal(new Date(p.date+' 00:00 UTC').toISOString().slice(0,10),date);
      }
    }"""
    subprocess.run(["node","-e",script], cwd=HERE, check=True, timeout=30,
                   input=json.dumps(checks).encode())
    return rows


def probabilities(r, models):
    """Apply the October parameters to another issue. Check against the older five first."""
    require(r["init"] in WEEKS and not {"n","passed","mean","y"}.intersection(r), "Unsealed row")
    sector, k, h = r["sector"], r["station"], r["hour"]
    fit = models["folds"][sector]
    require(lh.SECTORS[k] == sector and len(fit["donors"]) >= 2 and
            all(lh.SECTORS[s] != sector for s in fit["donors"]), "Wrong donor sector")
    local = models["local"][k]
    p = dict(raw=int(r["speed"] <= lh.LIMIT), donor_rate=fit["rate"][h],
             local_rate=local["rate"][h], local_offset=int(r["speed"]+local["offset"] <= lh.LIMIT))
    p.update({m:lh.predict(fit["fits"][m], r["x"]) for m in lh.FEATURES})
    require(set(p) == set(lh.METHODS) and all(0 <= v <= 1 for v in p.values()), "Invalid model")
    return p


def drives(rows, pairs):
    """Make every decision before reading the later station reports."""
    hours = defaultdict(dict)
    for r in rows:
        require(not {"n","passed","mean","y"}.intersection(r), "Observation in prediction")
        slot = (r["day"],r["hour"])
        group = hours[r["init"],r["station"]]
        require(slot not in group, "Repeated forecast")
        group[slot] = r
    calendar = {(d,h) for d in range(1,6) for h in lh.HOURS}
    require(set(hours) == {(w,k) for w in WEEKS for k in lh.SECTORS} and
            all(set(s) == calendar for s in hours.values()), "Incomplete forecast calendar")
    cases = []
    for w in WEEKS:
        for a,b,_ in pairs:
            for origin,target in ((a,b),(b,a)):
                stay = hours[w,origin].values()
                move = [r for (d,h),r in hours[w,target].items() if d > 1 or h >= 12]
                require(len(move) == 37 and lh.SECTORS[a] == lh.SECTORS[b], "Invalid drive")
                estimates = {}
                for label in LABELS:
                    estimates[label] = {
                        m:fsum(r[label][m] for r in move)-fsum(r[label][m] for r in stay)
                        for m in lh.METHODS}
                cases.append(dict(init=w, sector=lh.SECTORS[origin], origin=origin, target=target,
                                  **estimates))
    require(len(cases) == len({(c["init"],c["origin"],c["target"]) for c in cases}) == 48,
            "Wrong drive panel")
    return cases


def prepare(db):
    require(sha256((HERE/"week_match_design.md").read_text(encoding="utf8").encode()).hexdigest() == DESIGN, "Changed week comparison design")
    require(sha256((HERE/"week_match_followup.md").read_text(encoding="utf8").encode()).hexdigest()
            == FOLLOWUP, "Changed follow-up design")
    index = archive.receipt_index(db)
    require(two.digest(index) == archive.ARCHIVE and not collect.holds(db).keys() & lh.SECTORS.keys(),
            "Changed receipt panel or station hold")
    xy, _, panels, _ = lh.sources()
    require(prospective.locations(db) == xy and LAST + 7*archive.DAY == archive.LOCK == prospective.FIRST,
            "Changed station coordinates or time boundary")
    earlier, train, fits, pairs, receipts, extension, clock = lh.prepare()
    require(two.digest(earlier) == EARLIER and
            two.projection(train,"station valid n passed speed angle x mean") == two.TRAINING,
            "Original five-week predictions or October observations changed")
    panel = collect.roster(db)
    rows = earlier + added_forecast(db, index, panel, panels)
    for r in rows:
        for name,label in zip(("six","omit"), LABELS):
            p = probabilities(r, fits[name])
            if r["init"] != LAST:
                require(p == r[label], "Could not reproduce earlier probabilities")
            r[label] = p
    cases = drives(rows, pairs)
    metadata = dict(design=DESIGN, followup=FOLLOWUP, inputs=index, pilot=receipts, extension=extension, node_tz=clock,
                    terrain=lh.TERRAIN, models=fits, prediction_digest=two.digest([rows,cases]))
    return rows, cases, metadata


def outcomes(db, rows, metadata):
    """Use scheduled readings. No retrospective backfill of the live Monday."""
    historical = lh.observed([r for r in rows if r["init"] != LAST], metadata["pilot"])
    require(two.projection(historical, "station valid n passed") == two.REPORTS, "Changed prior labels")
    new = [r for r in rows if r["init"] == LAST]
    targets = defaultdict(set)
    for r in new:
        targets[r["station"]].update(r["valid"]+timedelta(minutes=m) for m in range(0,60,10))
    live = archive.scheduled_reports(db, metadata["inputs"], collect.roster(db), targets)
    require(len(targets) == 6 and len(live) == 1440, "Incomplete December target list")
    matched = []
    for r in new:
        labels = [live[r["station"], r["valid"]+timedelta(minutes=m)] for m in range(0,60,10)]
        good = [v for v in labels if v is not None]
        matched.append(dict(**r, n=len(good), passed=sum(good)))
    return historical + matched


def bounds(coefficients, blocks):
    """Sharp totals in passing reports. Each missing report gets one value across all trips."""
    low = high = 0
    for key, w in coefficients.items():
        passed, missing = blocks[key]
        low += w*passed + min(0,w)*missing
        high += w*passed + max(0,w)*missing
    return low, high


def difference(a, b, factor=1):
    # Counter subtraction discards negative weights, which are essential here.
    return {k:factor*a.get(k,0)-b.get(k,0) for k in a.keys() | b.keys()}


def weights(calls):
    """Each origin loses all hours. Each destination gains only hours after setup."""
    out = Counter()
    for origin,target in calls:
        out[origin,0] -= 1
        out[origin,1] -= 1
        out[target,1] += 1
    return out


def intervals(group):
    blocks = defaultdict(lambda:[0,0])
    for r in group:
        require(0 <= r["passed"] <= r["n"] <= 6, "Broken report count")
        b = blocks[r["station"], int(r["day"] > 1 or r["hour"] >= 12)]
        b[0] += r["passed"]
        b[1] += 6-r["n"]
    return dict(blocks)


def derangements(weeks):
    return [p for p in permutations(weeks) if all(t != f for t,f in zip(weeks,p))]


def sum_bounds(parts):
    return tuple(map(sum,zip(*parts)))


def effect(weeks, calls, blocks, starts):
    """Bind each forecast week to every other outcome week with equal weight."""
    n = len(weeks)
    require(n >= 2 and len(set(weeks)) == n and starts > 0, "Need distinct weather weeks and starts")
    actions = {w:weights(calls[w]) for w in weeks}
    matched, wrong, delta, individual = [], [], [], {}
    for w in weeks:
        other = Counter()
        for v in weeks:
            if w != v:
                other.update(actions[v])
                individual[w,v] = bounds(difference(actions[w], actions[v]), blocks[w])
        matched.append(bounds(actions[w], blocks[w]))
        wrong.append(bounds(other, blocks[w]))
        delta.append(bounds(difference(actions[w], other, n-1), blocks[w]))
    # Every fixed-point-free order uses each donor once. Keep all stations together.
    counts = Counter()
    for order in derangements(weeks):
        lo,hi = sum_bounds(individual[w,v] for w,v in zip(weeks,order))
        counts["better" if lo > 0 else "worse" if hi < 0 else
               "equal" if lo == hi == 0 else "uncertain"] += 1
    out = {}
    for field, terms, scale in (("matched",matched,1), ("wrong",wrong,n-1), ("difference",delta,n-1)):
        lo,hi = sum_bounds(terms)
        out[field+"_low"] = lo/(6*starts*scale)
        out[field+"_high"] = hi/(6*starts*scale)
    return dict(**out, assignments=sum(counts.values()),
                **{k:counts[k] for k in ("better","worse","equal","uncertain")})


def score_calls(group, blocks, label, method):
    selected = []
    hit = short = missed = 0
    for c in group:
        trip = (c["origin"],c["target"])
        lo,hi = bounds(weights([trip]), blocks)
        if method != "stay" and c[label][method] >= 5-1e-10:
            selected.append(trip)
            hit += lo >= 30
            short += hi < 30
        else:
            missed += lo >= 30
    count = len(selected)
    return selected, dict(starts=len(group), calls=count, met=hit, short=short,
                          unresolved=count-hit-short, missed=missed)


def errors(index, weeks, label, method):
    """Hours are keyed by local station, day and time, independent of drive frequency."""
    complete = [(w,k,r) for w in weeks for k,r in index[w].items() if r["n"] == 6]
    result = dict(hours=sum(len(index[w]) for w in weeks), complete=len(complete),
                  missing_reports=sum(6-r["n"] for w in weeks for r in index[w].values()))
    matched = wrong = reduction = None
    if method != "stay" and complete:
        matched = fsum(lh.brier(r,r[label][method]) for w,k,r in complete)/len(complete)
        if len(weeks) > 1:
            wrong = fsum(lh.brier(r,index[v][k][label][method]) for w,k,r in complete
                         for v in weeks if v != w)/(len(complete)*(len(weeks)-1))
            if method in ("donor_rate","local_rate"):
                require(abs(wrong-matched) < 1e-12, "Fixed rate changed")
                wrong = matched
            reduction = wrong-matched
    return dict(**result,brier=matched,wrong_brier=wrong,brier_reduction=reduction)


def summarize(rows, cases):
    by_week, comparison, pair_rows = [], [], []
    pairs = sorted({tuple(sorted((c["origin"],c["target"]))) for c in cases})
    require(len(pairs) == 4, "Incomplete pairs")
    scopes = [(s,None) for s in SECTORS] + [(lh.SECTORS[p[0]],p) for p in pairs]
    for sector, pair in scopes:
        def include(r):
            if pair:
                return r["station"] in pair if "station" in r else {r["origin"],r["target"]} == set(pair)
            return sector == "all" or r["sector"] == sector
        index, blocks, trips = {}, {}, {}
        for w in WEEKS:
            group = [r for r in rows if include(r) and r["init"] == w]
            index[w] = {(r["station"],r["day"],r["hour"]):r for r in group}
            require(len(index[w]) == len(group) == (80 if pair else 240 if sector == "all" else 120),
                    "Repeated or missing station hour")
            blocks[w] = intervals(group)
            trips[w] = [c for c in cases if include(c) and c["init"] == w]
        require(all(index[w].keys() == index[LAST].keys() for w in WEEKS), "Different hourly calendars")
        for label in LABELS if sector == "north" and not pair else ("prob",):
            for method in METHODS:
                keys = dict(sector=sector, donors="all" if label=="prob" else "omit_cabo_pulmo", method=method)
                decisions, counts = {}, {}
                for w in WEEKS:
                    decisions[w],counts[w] = score_calls(trips[w], blocks[w], label, method)
                    if pair:
                        continue
                    lo,hi = bounds(weights(decisions[w]), blocks[w])
                    e = errors(index, (w,), label, method)
                    by_week.append(dict(issue=str(w.date()), **keys, **counts[w],
                                        hours=e["hours"], complete=e["complete"],
                                        missing_reports=e["missing_reports"], brier=e["brier"],
                                        matched_low=lo/(6*len(trips[w])), matched_high=hi/(6*len(trips[w]))))
                omissions = (None,LAST) if pair else (None,*WEEKS) if label == "prob" else (None,)
                for omit in omissions:
                    weeks = tuple(t for t in WEEKS if t != omit)
                    agg = {k:sum(counts[t][k] for t in weeks) for k in counts[LAST]}
                    metrics = errors(index, weeks, label, method)
                    travel = effect(weeks, decisions, blocks, agg["starts"])
                    if method in ("local_rate","donor_rate","stay"):
                        require(travel["equal"] == travel["assignments"] and
                                abs(metrics["brier_reduction"] or 0) < 1e-12, "Fixed predictor changed")
                    result = dict(omitted=str(omit.date()) if omit else "none", **keys, **agg,
                                  **metrics, **travel)
                    if pair:
                        forward = sum(pair in decisions[t] for t in weeks)
                        reverse = sum(pair[::-1] in decisions[t] for t in weeks)
                        require(forward + reverse == agg["calls"], "Reversed drive")
                        pair_rows.append(dict(a=pair[0], b=pair[1], a_to_b=forward, b_to_a=reverse, **result))
                    else:
                        comparison.append(result)
    return dict(comparison=comparison, weekly=by_week, pairs=pair_rows)


def check_previous(weekly):
    """Confirm the five earlier weeks on their original published denominators."""
    index = {(r["issue"],r["sector"],r["donors"],r["method"]):r for r in weekly
             if r["issue"] != str(LAST.date())}
    for kind in ("skill","travel"):
        checked = set()
        with (HERE/"summary"/("local_hours_"+kind+".csv")).open(encoding="utf8") as stream:
            for old in csv.DictReader(stream):
                method = old["method"]
                if (old["issue"] == "all" or method not in METHODS or
                        old.get("setup","12") != "12" or old.get("window","day") != "day"):
                    continue
                key = old["issue"],old["sector"],old["donors"],method
                now = index[key]
                if kind == "skill":
                    require(int(old["scheduled"]) == now["hours"] and int(old["complete"]) == now["complete"]
                            and int(old["missing_reports"]) == now["missing_reports"]
                            and old["brier"] == format(now["brier"], ".6f"), "Earlier hourly score changed")
                else:
                    require(all(int(old[k]) == now[k] for k in ("starts","calls","met","short","unresolved","missed")),
                            "Earlier moves changed")
                require(key not in checked, "Duplicate original comparison")
                checked.add(key)
        require(checked == {k for k in index if kind == "travel" or k[-1] != "stay"},
                "Incomplete original comparison")


def run():
    import numpy
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        predictions, cases, meta = prepare(db)
        require(meta["prediction_digest"] == FROZEN, "Changed predictions before joining reports")
        rows = outcomes(db, predictions, meta)
        require(two.digest([predictions,cases]) == FROZEN, "Changed predictions during verification")
    sources = ("week_match.py","start_update.py","local_hours.py","two_hours.py","wind.js","prospective.py",
               "paired_errors.py","evaluate.py","sampling.py","collect.py","acquire.py","exposure_sources.py",
               "exposure.py","exposure_study.py","move_study.py","stability.py")
    details = json.loads(json.dumps(dict(rows=rows, cases=cases), default=two.encode))
    results = summarize(rows,cases)
    check_previous(results["weekly"])
    return dict(**meta, python=platform.python_version(), numpy=numpy.__version__, **details,
                hashes={k:lh.sha(HERE/k) for k in sources}, **results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = run()
    for kind in ("comparison","weekly","pairs"):
        target = HERE/"summary"/("week_match_"+kind+".csv")
        text = table(report[kind])
        if args.verify or (args.save and target.exists()):
            require(target.read_text(encoding="utf8") == text, "Changed week comparison " + kind)
        elif args.save:
            with target.open("x", encoding="utf8", newline="") as stream:
                stream.write(text)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        print("Private archive",lh.stability.save(ROOT,report).name)
    print(table([r for r in report["comparison"] if r["sector"]=="all" and r["omitted"]=="none"]),end="")


if __name__ == "__main__":
    main()
