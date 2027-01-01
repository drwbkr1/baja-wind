"""Count how often checking one or two entrances would address every missing match."""
import argparse
from itertools import combinations

import road_end_study as previous
from road_end_study import HERE, digest, require, table

DESIGN = "93b80d1c3bb65076d09d9c9998c3e398bae4cf56e279d7b9dcd8a58a4a214d93"


def classify(row,pins):
    a,b = row["origin"],row["target"]
    gap = {"start":{a},"destination":{b},"both":{a,b}}.get(row["side"])
    by_pin = {k for k in (a,b) if pins[k]["vertex"]!="near"}
    require(a!=b and gap and gap==by_pin,"Recheck the cause of this incomplete drive")
    return dict(issue=row["index"],drive=(a,b),route=frozenset((a,b)),
                gap=frozenset(gap),noon=row["trials"]==[True,True])


def coverage(rows,selected):
    full = [r for r in rows if r["gap"]<=selected]
    any_end = sum(bool(r["gap"]&selected) for r in rows)
    one = sum(len(r["gap"])==1 for r in full)
    two = sum(len(r["gap"])==2 for r in full)
    require(one+two==len(full)<=any_end<=len(rows),"Inconsistent coverage")
    return dict(size=len(selected),cases=len(rows),any_end=any_end,full=len(full),one=one,two=two,
                issues=len({r["issue"] for r in full}),drives=len({r["drive"] for r in full}),
                routes=len({r["route"] for r in full}),noon_both=sum(r["noon"] for r in full))


def winners(results,metric):
    best = max(row[metric] for row in results.values())
    return {choice for choice,row in results.items() if row[metric]==best}


def omit(rows,pairs,choice,field):
    tally = {"alone":0,"tied":0,"behind":0}
    groups = {r[field] for r in rows}
    for group in groups:
        kept = [r for r in rows if r[field]!=group]
        best = winners({s:coverage(kept,s) for s in pairs},"full")
        outcome = "behind" if choice not in best else "tied" if len(best)>1 else "alone"
        tally[outcome] += 1
    require(sum(tally.values())==len(groups),"Missed omission")
    return {field+"_"+k:v for k,v in tally.items()}


def compare(groups):
    rows = groups[2]
    pins = sorted(set().union(*(r["gap"] for r in rows)))
    candidates = {frozenset(s):coverage(rows,frozenset(s))
                  for n in (1,2) for s in combinations(pins,n)}
    pairs = {s:t for s,t in candidates.items() if len(s)==2}
    require(pairs,"Need two or more pins for a paired check")
    best = winners(pairs,"full")
    require(len(best)==1,"Tied pairs. Review before carrying a choice across stay lengths.")
    choice, = best
    counts = dict(pairs=len(pairs),all_issues=len({r["issue"] for r in rows}),
                  all_drives=len({r["drive"] for r in rows}),all_routes=len({r["route"] for r in rows}))
    for metric in ("full","drives","routes","noon_both"):
        top = winners(pairs,metric)
        counts[metric+"_leaders"] = len(top)
        counts[metric+"_selected"] = int(choice in top)
    for field in ("issue","route"):
        counts.update(omit(rows,pairs,choice,field))
    ranking = sorted(candidates.values(),key=lambda t:(t["size"],-t["full"],-t["noon_both"],
                                                          -t["routes"],-t["drives"],-t["any_end"]))
    by_stay = [dict(days=n,**coverage(groups[n],choice)) for n in (2,5,7)]
    return dict(entrance_choices=ranking,entrance_stays=by_stay,entrance_checks=[counts])


def run():
    require(digest((HERE/"entrance_pairs_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed comparison design")
    source,matched,cases = previous.replay()
    for name,rows in previous.summarize(source,matched,cases).items():
        require((HERE/"summary"/(name+".csv")).read_text(encoding="utf8")==table(rows),
                "Different prior replay")
    pins = source["layers"]["roadEnds"]
    groups = {n:[classify(r,pins) for r in cases if r["days"]==n] for n in (2,5,7)}
    return compare(groups)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    paths = {HERE/"summary"/(name+".csv"):table(rows) for name,rows in report.items()}
    if args.save:
        require(not any(p.exists() for p in paths),"Existing tables")
        for path,text in paths.items():
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(text)
    if args.verify:
        for path,text in paths.items():
            require(path.read_text(encoding="utf8")==text,"Mismatch in "+path.name)
    for values in paths.values():
        print(values,end="")
