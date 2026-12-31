"""Fixed-trip road limits on the next scheduled IFS issue. No station outcomes."""
import argparse
from collections import Counter
from datetime import datetime
import json
import subprocess

import road_sensitivity as sensitivity
from road_sensitivity import HERE, digest, require, save, table, gaps, wind

ROOT = sensitivity.ROOT.parent/"road-followup-v1"
DESIGN = "5be5f7bcb8b96915d2a500088e3925d271121a39fa8c15e300bde89440feffd5"
PRIOR = "8bebb419ca415eaf3970554320401a9b05ea8611cc15aed3075743391627b6c5"
TABLES = ("changes","prediction","tests")
SET_ASIDE = ("missing","late","grid","warning","remaining")
RESULTS = ("direct","no_entry","incomplete","over","mixed","within")
FIT = ("within","mixed")


def group(label):
    if label in sensitivity.MIXED:
        return "mixed"
    return "incomplete" if label=="missing" else label


def key(r):
    return r["index"],r["pair"],r["wait"],r["scope"]


def analyse(move,old,prior,sites,runs,road,total):
    """Coverage comes from the independently verified hourly replay."""
    a,b = move["origin"],move["target"]
    i = move["index"]
    pair = a+"|"+b
    require(key(prior)==(i,pair,move["wait"],move["scope"]) and old["target"]==b
            and old["dates"]==move["dates"] and old["kind"]=="move","Changed drive or calendar")
    opening = group(prior["outcomes"]["forecast"])
    example = group(prior["outcomes"]["split"])
    row = dict(index=i,pair=pair,scope=move["scope"],wait=move["wait"],opening=opening,example=example)
    status = old["status"]
    if status in SET_ASIDE:
        return dict(**row,result=status),dict(status=status)
    require(status=="full","Unexpected follow-up")
    next_run = runs[i+1]
    first = datetime.strptime(move["dates"][0],"%b %d, %Y").date()
    days = [wind.atlas.repeat.days(next_run,sites[k],first) for k in (a,b)]
    require(all(days),"Follow-up must precede both local midnights")
    c = wind.atlas.repeat.compare(*days,move["km"])
    require(c["hours"]==old["checks"][0]["after"],"Changed net hours at 9 AM")
    limit = wind.ceiling(c["gain"],move["km"])
    if not c["wind"] or not limit:
        result = "no_entry" if c["wind"] else "direct"
        return dict(**row,result=result),dict(status=status,result=result)
    original = move["profiles"]["forecast"]["cap"]
    def states(km):
        return [gaps.state(x,y,km) for x,y in zip(road[pair],total[pair],strict=True)]
    before,after = states(original),states(limit)
    require(group(gaps.verdict(before))==opening,"Opening road fit changed")
    result = gaps.verdict(after)
    return (dict(**row,result=group(result),before=before,after=after),
            dict(status=status,result=result,original=original,limit=limit,prior=before,states=after))


def combine(rows):
    """Removing a duplicate search filter must leave every other field unchanged."""
    found = {}
    for row in rows:
        identity = key(row)[:3]
        body = {k:v for k,v in row.items() if k!="scope"}
        require(found.setdefault(identity,body)==body,"Filters disagree for the same drive")
    return list(found.values())


def count(rows):
    return dict(cases=len(rows),combinations=len(combine(rows)),routes=len({r["pair"] for r in rows}),
                issues=len({r["index"] for r in rows}))


def prediction(rows):
    """Only a lost fit is a positive event. Unknown road results stay separate."""
    eligible = [r for r in rows if r["opening"] in FIT and r["result"] not in SET_ASIDE]
    score = [r for r in eligible if "incomplete" not in (r["result"],r["example"])]
    output = []
    for unit,sample,total in (("cases",score,len(eligible)),("combinations",combine(score),len(combine(eligible)))):
        for name in ("persist","split"):
            matrix = Counter((r["result"] not in FIT,name=="split" and r["example"] not in FIT) for r in sample)
            output.append(dict(unit=unit,method=name,eligible=total,unresolved=total-len(sample),
                retained=matrix[False,False],false_warning=matrix[False,True],
                missed_loss=matrix[True,False],detected_loss=matrix[True,True],
                errors=matrix[False,True]+matrix[True,False]))
    return output


def tables(rows):
    changes,tests = [],[]
    for name in ("all","mixed","within","over","incomplete"):
        sample = [r for r in rows if name=="all" or r["opening"]==name]
        for label in ("all",*SET_ASIDE,"full",*RESULTS):
            subset = [r for r in sample if label=="all" or r["result"]==label or
                      label=="full" and r["result"] in RESULTS]
            changes.append(dict(opening=name,outcome=label,**count(subset)))
        # Compare the same road estimate only when both direct tests still qualify.
        measured = [r for r in sample if r["result"] in (*FIT,"over")]
        for i,(radius,mode) in enumerate(gaps.roads.SCENARIOS):
            c = Counter((r["before"][i]=="within",r["after"][i]=="within") for r in measured)
            tests.append(dict(opening=name,radius=radius,rule=mode,measured=len(measured),
                kept=c[True,True],lost=c[True,False],gained=c[False,True],still_over=c[False,False]))
    return dict(changes=changes,prediction=prediction(rows),tests=tests)


def run():
    require(digest((HERE/"road_followup_design.md").read_text(encoding="utf8").encode())==DESIGN,"Design changed")
    original = wind.sw.original(sensitivity.ROOT,PRIOR)
    current = sensitivity.run()
    for field in ("design","prior","rows","counts"):
        require(current[field]==original[field],"Original sensitivity results changed")
    moves = wind.sw.original(wind.ROOT,gaps.PRIOR)["moves"]
    previous = wind.sw.original(wind.atlas.ROOT,wind.sw.ATLAS)
    # sensitivity.run revalidates this exact hourly record including flags and receipt timing.
    source,manifest = wind.atlas.inputs()
    require(previous["files"]==manifest,"Changed receipts")
    lookup = {(r["index"],r["origin"],r["wait"],r["scope"]):r
              for r in previous["rows"] if r["kind"]=="move"}
    roster = source["sites"]
    pool = {s["id"]:s for s in roster}
    data,refs = gaps.layer.read(gaps.sites.ROOT,roster)
    layers = {}
    gaps.roads.attach(layers,gaps.sites.ROOT,roster)
    gaps.layer.attach(layers,gaps.sites.ROOT,roster)
    jobs = [{k:m[k] for k in ("index","origin","target","wait","scope","dates")} for m in moves]
    payload = gaps.encode(dict(**source,layers=layers,moves=jobs))
    replay = json.loads(subprocess.check_output(["node","road_followup.js"],cwd=HERE,input=payload,timeout=120))
    rows = []
    for m,prior,actual in zip(moves,original["rows"],replay,strict=True):
        old = lookup.pop((m["index"],m["origin"],m["wait"],m["scope"]))
        row,expected = analyse(m,old,prior,pool,source["runs"],refs,data["links"])
        require(actual==expected,"Planner disagrees with follow-up scoring or road checks")
        rows.append(row)
    require(len(rows)==181 and not lookup and len({key(r) for r in rows})==181,"Incomplete cohort")
    code = {**current["code"],**{k:wind.sw.lh.sha(HERE/k) for k in ("road_followup.js","road_followup.py")}}
    return dict(design=DESIGN,prior=PRIOR,calendar=wind.sw.ATLAS,code=code,rows=rows,**tables(rows))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("road_followup_"+k+".csv"):table(report[k]) for k in TABLES}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
    print(table([r for r in report["changes"] if r["opening"] in ("all","mixed") and r["cases"]]),end="")
    print(table(report["prediction"]),end="")
