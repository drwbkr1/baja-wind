"""Check the four distance scenarios for each qualifying drive and its visible peers."""
import argparse
from collections import Counter
from datetime import timedelta
import json
from math import ceil, floor
import subprocess

import pick_fit as cards
from pick_fit import HERE, archive, digest, distance, require, table, DAYS, VIEWS
import weekly

DESIGN = "8d4487a724d8f4d3330349c00303fbd036a1d356b7f7a5189c56265abee68228"
STATES = ("within", "mixed", "over", "missing", "no_entry")
SCENARIOS = ("broad_1", "local_1", "broad_3", "local_3")


def road(gain, km, lengths):
    """Test legal whole-km entries. Pin approaches are already included in total metres."""
    minimum = max(1, floor(km+.5))
    cap = max((n for n in range(minimum,1701) if gain>=15+.05*max(km,n)), default=0)
    fits = [None if not pair or pair[0]<1000 else max(minimum,ceil(pair[1]/1000))<=cap
            for pair in lengths]
    require(len(fits)==4, "Expected four road cases")
    state = ("no_entry" if not cap else "missing" if None in fits else
             "within" if all(fits) else "mixed" if any(fits) else "over")
    warning = state if state in ("over","missing") else None
    if state=="mixed":
        a,b,c,d = fits
        surface = a!=b or c!=d
        radius = a!=c or b!=d
        warning = "both" if surface and radius else "surface" if surface else "radius"
    return dict(limit=cap,fits=fits,road=state,warning=warning)


def reconcile(source,rows):
    actual = {(r["index"],r["days"],r["origin"]):r for r in rows}
    require(len(actual)==len(rows), "Duplicate start")
    pool = {s["id"]:s for s in source["sites"] if cards.eligible(s)}
    require(len(pool)==32, "Unexpected roster")
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    radii = {a:{b:distance(xy[a],xy[b]) for b in pool} for a in pool}
    gaps = source["layers"]["roadGaps"]
    result = []
    for i,f in enumerate(source["runs"]):
        if not f:
            continue
        cells = {k:tuple(c) for k,c in weekly.cells(f).items()}
        starts = {(archive.stamp(f["fetched"])-archive.offset(s)).date() for s in pool.values()}
        require(len(starts)==1, "Incompatible dates")
        today = starts.pop()
        dates = [today+timedelta(days=h) for h in range(1,8)]
        labels = [f"{cards.MONTH[d.month-1]} {d.day}, {d.year}" for d in dates]
        week = {k:cards.scores(f,s,dates) for k,s in pool.items()}
        for n in DAYS:
            daily = {k:values[:n] for k,values in week.items()}
            day = {k:sum(d[0] for d in values)/n for k,values in daily.items()}
            ranked = cards.order(pool,daily,"daytime")
            for a,km in radii.items():
                kind,target,roles = cards.decision(pool,daily,cells,a,km)
                views = {}
                for v in VIEWS:
                    view = cards.view_of(v,ranked,pool,cells,km,roles)
                    views[v] = [k for k,_ in view["cards"]]
                drives = {b:road(day[b]-day[a],km[b],gaps.get(a+"|"+b,[None]*4))
                          for b,r in roles.items() if r in ("target","alternative")}
                expected = dict(index=i,days=n,origin=a,kind=kind,target=target,dates=labels[:n],
                                views=views,drives=drives)
                row = actual.pop((i,n,a),None)
                require(row is not None, "Missing start")
                require(expected==row, f"Issue {i}, {n} days, check "+
                        str([k for k in expected if expected[k]!=row.get(k)]))
                expected["peers"] = {b for b in drives if b!=target and cells[b]==cells[target]}
                result.append(expected)
    require(not actual, "Extra starts")
    return result


def complete(drive):
    return drive["road"] in ("within","mixed","over")


def tally(rows,view):
    fields = ("starts watch stay move visible multiple comparable complete_alts incomplete_alts "
              "alt_cards shared_cards rescue visible_rescue shared_rescue strict visible_strict").split()
    counts = Counter(dict.fromkeys(fields+["lead_"+s for s in STATES]+["card_"+s for s in STATES],0))
    tests = {name:dict(paired=0,lead_over=0,other_fits=0,visible=0,shared=0) for name in SCENARIOS}
    pairs,issues,over_pairs,over_issues,additional = set(),set(),set(),set(),set()
    for r in rows:
        counts["starts"] += 1
        counts[r["kind"]] += 1
        if r["kind"]!="move":
            continue
        lead,drives = r["target"],r["drives"]
        first = drives[lead]
        pair = (r["origin"],lead)
        pairs.add(pair)
        issues.add(r["index"])
        if first["road"]=="over":
            over_pairs.add(pair)
            over_issues.add(r["index"])
        visible = set(r["views"][view])
        counts["visible"] += lead in visible
        counts["lead_"+first["road"]] += 1
        others = set(drives)-{lead}
        additional.update((r["origin"],b) for b in others)
        counts["multiple"] += bool(others)
        counts["alt_cards"] += len(others & visible)
        counts["shared_cards"] += len(r["peers"] & visible)
        for b in others & visible:
            counts["card_"+drives[b]["road"]] += 1
        measured = {k for k in others if complete(drives[k])}
        counts["complete_alts"] += len(measured)
        counts["incomplete_alts"] += len(others-measured)
        if not complete(first) or not measured:
            continue
        counts["comparable"] += 1
        any_fit = set()
        for i,t in enumerate(tests.values()):
            t["paired"] += 1
            if first["fits"][i]:
                continue
            t["lead_over"] += 1
            fits = {k for k in measured if drives[k]["fits"][i]}
            t["other_fits"] += bool(fits)
            t["visible"] += bool(fits & visible)
            t["shared"] += bool(fits & r["peers"])
            any_fit |= fits
        strict = {k for k in measured if first["road"]=="over" and drives[k]["road"]=="within"}
        counts["rescue"] += bool(any_fit)
        counts["visible_rescue"] += bool(any_fit & visible)
        counts["shared_rescue"] += bool(any_fit & r["peers"])
        counts["strict"] += bool(strict)
        counts["visible_strict"] += bool(strict & visible)
    require(counts["starts"]==counts["watch"]+counts["stay"]+counts["move"]
            and counts["move"]==sum(counts["lead_"+s] for s in STATES)
            and counts["alt_cards"]==sum(counts["card_"+s] for s in STATES)
            and counts["visible_strict"]<=counts["strict"]<=counts["rescue"]<=counts["comparable"]
            <=counts["multiple"]<=counts["move"]
            and counts["visible_strict"]<=counts["visible_rescue"]<=counts["rescue"],
            "Unbalanced comparisons")
    return dict(counts,routes=len(pairs),move_issues=len(issues),over_routes=len(over_pairs),
                over_issues=len(over_issues),alternative_routes=len(additional)),tests


def run():
    require(digest((HERE/"card_roads_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Design changed")
    source,_ = archive.inputs()
    profile = weekly.profile(archive.sites.ROOT)
    require(weekly.roster(source["sites"])==profile["sites"] and
            all(weekly.cells(f)==profile["cells"] for f in source["runs"] if f), "Changed pins or grid")
    source["layers"] = profile["layers"]
    result = subprocess.run(["node","check_card_roads.js","--replay"],cwd=HERE,
                            input=json.dumps(source).encode(),stdout=subprocess.PIPE,check=True,timeout=120)
    matched = reconcile(source,json.loads(result.stdout))
    totals,tests,issues = [],[],[]
    for days in DAYS:
        group = [r for r in matched if r["days"]==days]
        for view in VIEWS:
            counts,scenarios = tally(group,view)
            totals.append(dict(days=days,view=view,**counts))
            tests.extend(dict(days=days,view=view,scenario=k,**v) for k,v in scenarios.items())
        if days==5:
            for i,(init,f) in enumerate(zip(archive.ISSUES,source["runs"],strict=True)):
                subset = [r for r in group if r["index"]==i]
                require(len(subset)==(32 if f else 0),"Missing starts")
                for view in VIEWS:
                    counts,_ = tally(subset,view)
                    issues.append(dict(init=init.isoformat()+"Z",available=int(f is not None),
                                       view=view,**(counts if f else dict.fromkeys(counts,""))))
    return dict(card_roads=totals,card_roads_tests=tests,card_roads_issues=issues)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    paths = {HERE/"summary"/(k+".csv"):table(rows) for k,rows in report.items()}
    if args.save:
        require(not any(p.exists() for p in paths), "Existing tables")
        for p,text in paths.items():
            with p.open("x",encoding="utf8",newline="") as out:
                out.write(text)
    if args.verify:
        for p,text in paths.items():
            require(p.read_text(encoding="utf8")==text,"Check "+p.name)
    print(table(report["card_roads"]),end="")
    print(table([r for r in report["card_roads_tests"] if r["view"]=="near"]),end="")
