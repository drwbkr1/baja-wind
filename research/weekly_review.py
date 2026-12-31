"""Prepare, inspect, rehearse or score the fixed weekly campsite study."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import subprocess
import tempfile

import weekly as w
from weekly import HERE,HOUR,require,rules,clock,stamp,encode,digest

FOLDER = w.history.ROOT
OUTPUT = HERE/"summary"/"weekly_rehearsal.csv"


def classify(rows,results):
    """Same opening pair and delay across filters is one forecast comparison."""
    counts = Counter(searches=len(rows))
    found = {}
    for row,result in zip(rows,results,strict=True):
        kind = row["kind"]
        require(kind in ("move","stay","watch"),"Invalid recommendation")
        counts[kind] += 1
        if kind!="move":
            require(result is None,"Unexpected travel result")
            continue
        opening = row["opening"]
        if opening not in rules.FIT:
            require(opening in ("missing","no_entry","over") and result is None,"Bad exclusion")
            counts[opening] += 1
            continue
        counts["fits"] += 1
        identity = row["origin"],row["target"],row["wait"]
        value = {k:v for k,v in row.items() if k!="scope"},result
        if identity in found:
            require(found[identity]==value,"Search filters disagree")
            counts["duplicates"] += 1
        else:
            found[identity] = value
    cases = []
    valid = ("direct","no_entry","over",*rules.FIT)
    for row,result in found.values():
        previous,example = row["previous"],row["example"]
        if result is None:
            counts["no_update"] += 1
        elif result=="warning":
            counts["reviews"] += 1
        elif previous is None:
            counts["no_prior"] += 1
        else:
            require(all(x in valid for x in (previous,example,result)),"Unresolved fit")
            cases.append(dict(pair=row["origin"]+"|"+row["target"],lost=result not in rules.FIT,
                persist=False,split=example not in rules.FIT,previous_direct=previous=="direct",
                previous_road=previous not in rules.FIT))
    counts["matched"] = len(cases)
    counts["routes"] = len({c["pair"] for c in cases})
    counts["losses"] = sum(c["lost"] for c in cases)
    fields = ("searches","watch","stay","move","missing","no_entry","over","fits","duplicates",
              "no_update","reviews","no_prior","matched","routes","losses")
    return {k:counts[k] for k in fields},cases


def scores(cases):
    out = {}
    for name in rules.METHODS:
        c = Counter((r["lost"],r[name]) for r in cases)
        out[name] = dict(hits=c[True,True],misses=c[True,False],false_alarms=c[False,True],
                         quiet=c[False,False],errors=c[True,False]+c[False,True])
    return out


def aggregate(blocks):
    contributing = [rows for rows in blocks if rows]
    differences = []
    for rows in contributing:
        stats = scores(rows)
        differences.append((stats["previous_road"]["errors"]-stats["persist"]["errors"])/len(rows))
    all_rows = [r for block in blocks for r in block]
    return dict(weeks=len(blocks),contributing=len(differences),matched=len(all_rows),
                routes=len({r["pair"] for r in all_rows}),pooled=scores(all_rows),
                contrast=sum(differences)/len(differences) if differences else None,
                evidence="insufficient" if len(differences)<2 else "descriptive")


def run_block(fixed,monday,old,current,later,committed=None):
    rows = rules.predict(fixed,monday,old,current)
    require(len(rows)==128,"Expected 128 searches")
    if committed is not None:
        require(encode(rows)==encode(committed),"Opening predictions changed")
    results = rules.outcomes(fixed,monday,rows,current,later) if later else [None]*len(rows)
    counts,cases = classify(rows,results)
    return dict(rows=rows,results=results),counts,cases


def compare_planner(folder,jobs,expected):
    """Execute only the pinned public sources. No personal settings or storage."""
    if not jobs:
        return
    with tempfile.TemporaryDirectory() as temp:
        for name in ("planner.js","wind.js","weekly_review.js"):
            (Path(temp)/name).write_bytes(w.source(name,w.root(folder)))
        output = subprocess.check_output(["node","weekly_review.js"],input=encode(jobs),cwd=temp,timeout=120)
    actual = json.loads(output)
    for a,b in zip(expected,actual,strict=True):
        require(encode(a["rows"])==encode(b["rows"]),"Planner disagrees with the opening prediction")
        require(a["results"]==b["results"],"Planner disagrees with the follow-up")


def simulate(folder,fixed,items):
    jobs,checks,reports,blocks = [],[],[],[]
    for monday,metadata,old,current,later,committed in items:
        if current:
            check,counts,cases = run_block(fixed,monday,old,current,later,committed)
            jobs.append(dict(profile=fixed,previous=old,current=current,later=later))
            checks.append(check)
        else:
            counts,cases = classify([],[])
        blocks.append(cases)
        stats = scores(cases)
        difference = stats["previous_road"]["errors"]-stats["persist"]["errors"]
        reports.append(dict(issue=monday.date().isoformat(),**metadata,**counts,scores=stats,
                            contrast=difference/len(cases) if cases else None))
    compare_planner(folder,jobs,checks)
    return dict(weeks=reports,summary=aggregate(blocks))


def rehearse(folder):
    """Historical timing only. These fixed files have no prospective study receipts."""
    import gain_hours
    fixed = w.profile(folder)
    source,files = gain_hours.inputs()
    require(w.roster(source["sites"])==fixed["sites"],"Different December roster")
    runs = dict(zip(gain_hours.ISSUES,source["runs"],strict=True))
    require(all(w.cells(run)==fixed["cells"] for run in runs.values() if run),"Changed December cells")
    def timed(t,delay):
        old,current,later = (runs[t+j*HOUR] for j in (-12,0,12))
        if not current:
            return "missing_opening",None,None,None
        if w.read_time(current["fetched"])>=t+delay*HOUR:
            return "late_opening",None,None,None
        if not later:
            return "missing_update",old,current,None
        if w.read_time(later["fetched"])>=t+(delay+12)*HOUR:
            return "late_update",old,current,None
        require(w.read_time(later["fetched"])>t+delay*HOUR,"Next issue predates simulated opening")
        return "triple" if old else "no_prior",old,current,later
    items = []
    for day in range(18,31):
        t = datetime(2026,12,day)
        state,a,b,c = timed(t,16)
        items.append((t,dict(by_12h=timed(t,12)[0],by_16h=state),a,b,c,None))
    return simulate(folder,fixed,items)


def public(report):
    out = io.StringIO()
    rows = []
    for block in report["weeks"]:
        fields = {k:v for k,v in block.items() if k not in ("scores","contrast")}
        fields.update({k+"_errors":v["errors"] if block["matched"] else ""
                       for k,v in block["scores"].items()})
        rows.append(fields)
    writer = csv.DictWriter(out,fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def missing_evidence(events,init):
    """Describe matching build log evidence without substituting for a seal."""
    cutoff = init+16*HOUR
    evidence = set()
    for _,_,result in events:
        if not result or result["error"] or not result["page"]:
            continue
        weather = result["weather"]
        if not weather or weather["failed"] or w.read_time(weather["init"])!=init:
            continue
        if w.read_time(weather["fetched"])>=cutoff:
            evidence.add("late_receipt")
        elif w.read_time(result["finished"])>=cutoff:
            evidence.add("late_build")
        else:
            return "timely_build_without_seal"
    return "late_build" if "late_build" in evidence else "late_receipt" if evidence else "no_matching_build"


def enrolled(folder,at,score=False):
    if score:
        require(at>=w.LOCK and at<=clock(),"Weekly outcomes are locked")
    fixed = w.profile(folder)
    items = []
    events = None
    for monday in w.DATES:
        metadata = {}
        records = {}
        for name in w.SLOTS:
            state,r = w.receipt(folder,monday,name,at)
            metadata[name] = state
            metadata[name+"_map"] = r["map_matches"] if r else None
            if state=="missing":
                if events is None:
                    events = list(w.history.events(folder,min(at,w.LOCK),True))
                metadata[name+"_evidence"] = missing_evidence(events,w.init_for(monday,name))
            if r:
                metadata[name+"_sha256"] = digest(encode(r))
                metadata[name+"_fetched"] = r["weather"]["fetched"]
                metadata[name+"_confirmed"] = r["page"]["confirmed"]
                verified,old,run = w.check_inputs(folder,fixed,monday,name,r)
                require(state==verified,"Receipt no longer matches inputs")
                if name=="opening":
                    require((run is None)==("predictions" not in r),"Missing prediction record")
                    metadata["prior"] = ("unavailable" if not run else "available" if old else
                                         "grid" if r["prior"] else "missing")
                else:
                    require("predictions" not in r and r["prior"] is None,"Unexpected update payload")
                records[name] = old,run,r.get("predictions")
        old,current,commit = records.get("opening",(None,None,None))
        later = records.get("update",(None,None,None))[1]
        items.append((monday,metadata,old,current,later,commit))
    if not score:
        return [dict(issue=t.date().isoformat(),**meta) for t,meta,*_ in items]
    result = simulate(folder,fixed,items)
    return dict(profile=w.PROFILE,sources=w.SOURCES,lock=stamp(w.LOCK),**result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    for action in ("prepare","rehearse","score"):
        mode.add_argument("--"+action,action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    if args.verify and not args.rehearse:
        parser.error("--verify requires --rehearse")
    if args.prepare:
        w.prepare(FOLDER)
    if args.rehearse:
        report = rehearse(FOLDER)
        text = public(report)
        if args.verify:
            require(text==OUTPUT.read_text(encoding="utf8"),"Historical rehearsal changed")
        print(text,end="")
        print("December rehearsal only. No prospective observations or user decisions.")
        return
    if args.score:
        if clock()<w.LOCK:
            parser.exit(2,"Weekly outcomes are locked until "+stamp(w.LOCK)+".\n")
        result = enrolled(FOLDER,clock(),score=True)
        w.once(w.root(FOLDER)/"result.json",encode(result))
        print(json.dumps(result["summary"],indent=2))
        return
    print("Weekly campsite v1. UTC. Opening Monday 16, update Tuesday 04.")
    for row in enrolled(FOLDER,clock()):
        print(row["issue"],row["opening"],row["update"],row.get("prior",""))
        for key in w.SLOTS:
            if key+"_evidence" in row:
                print(" ",key,row[key+"_evidence"])
            if row[key+"_map"] is False:
                print(" ",key,"live map differs from the study snapshot")
    print("Availability only. Outcome lock",stamp(w.LOCK))


if __name__=="__main__":
    main()
