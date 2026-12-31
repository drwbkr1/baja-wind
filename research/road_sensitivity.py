"""Which map assumptions change a decision, and does the distinction survive changed wind?"""
import argparse
import json
import subprocess

import road_gaps as gaps
from road_gaps import HERE, digest, require, save, table, wind

ROOT = gaps.ROOT.parent/"road-sensitivity-v1"
DESIGN = "eb295ef6e2a9caa1fbad06510f69f4329b19b18856ca3367d5a365ec5b1a2352"
PRIOR = "cfeecc16b3fbc73fddc57b09daa4ee717b41ee5096d5161d58c75ceba736d16e"
OUTPUT = HERE/"summary"/"road_sensitivity.csv"
MIXED = ("surface","radius","both")
FITS = (*MIXED,"within")
CATEGORIES = ("direct","missing","over",*FITS)


def classify(states):
    """Order is broad and restricted at 1 km, then broad and restricted at 3 km."""
    result = gaps.verdict(states)
    if result!="mixed":
        return result
    # A complete comparison can differ in just four ways. An extra choice
    # of endpoint cannot cost more. Removing roads cannot improve a minimum.
    fits = tuple(i for i,s in enumerate(states) if s=="within")
    patterns = {(0,2):"surface",(2,3):"radius",(2,):"both",(0,2,3):"both"}
    require(fits in patterns,"Inconsistent order of map results")
    return patterns[fits]


def join(moves,rows):
    """An absent map test is a direct failure only after checking the original profile."""
    lookup = {}
    for r in rows:
        key = (r["index"],r["pair"],r["scope"],r["wait"],r["example"])
        require(key not in lookup and gaps.verdict(r["states"])==r["result"],"Duplicate or changed test")
        lookup[key] = r
    output = []
    for m in moves:
        pair = m["origin"]+"|"+m["target"]
        outcomes = {}
        require(set(m["profiles"])==set(gaps.EXAMPLES),"Missing wind example")
        for name,p in m["profiles"].items():
            key = (m["index"],pair,m["scope"],m["wait"],name)
            test = lookup.pop(key,None)
            direct = wind.direct(p)
            require(direct!="no_entry","No whole km entry")
            if direct!="pass_direct":
                require(test is None and name!="forecast","Conflicting direct test")
                outcomes[name] = "direct"
            else:
                require(test is not None and test["km"]==p["cap"],"Missing comparison or changed limit")
                outcomes[name] = classify(test["states"])
        output.append(dict(index=m["index"],pair=pair,scope=m["scope"],wait=m["wait"],outcomes=outcomes))
    require(not lookup,"Unmatched proposals")
    return output


def counts(rows):
    result = []
    for group,keep in (("mixed",MIXED),("within",("within",)),("all",CATEGORIES)):
        sample = [r for r in rows if r["outcomes"]["forecast"] in keep]
        for example in gaps.EXAMPLES:
            for category in ("all",*CATEGORIES,"any_fit"):
                included = CATEGORIES if category=="all" else FITS if category=="any_fit" else (category,)
                selected = [r for r in sample if r["outcomes"][example] in included]
                result.append(dict(group=group,example=example,category=category,cases=len(selected),
                    combinations=len({(r["index"],r["pair"],r["wait"]) for r in selected}),
                    routes=len({r["pair"] for r in selected}),issues=len({r["index"] for r in selected})))
    return result


def run():
    require(digest((HERE/"road_sensitivity_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Design changed")
    require(gaps.roads.SCENARIOS==((1,"motor"),(1,"local"),(3,"motor"),(3,"local")),"Changed test order")
    original = wind.sw.original(gaps.ROOT,PRIOR)
    replay = gaps.run()
    for k in ("design","prior","measurements","reports","rows","trips","tests","excluded"):
        require(replay[k]==original[k],"Opening replay changed")
    moves = wind.sw.original(wind.ROOT,gaps.PRIOR)["moves"]
    cases = replay["rows"]
    # gaps.run checks the actual JS distances and states against unrounded metres.
    script = ("const p=require('./planner.js'),rs=JSON.parse(require('node:fs').readFileSync(0,'utf8'));"
              "process.stdout.write(JSON.stringify(rs.map(r=>p.roadFactor(r)||r.result)))")
    checks = json.loads(subprocess.check_output(["node","-e",script],cwd=HERE,input=gaps.encode(cases),timeout=30))
    require(checks==[classify(r["states"]) for r in cases],"Map explanation disagrees with planner")
    rows = join(moves,cases)
    require(len(rows)==181 and sum(r["outcomes"]["forecast"] in MIXED for r in rows)==19,"Wrong sample")
    code = {**replay["code"],"road_sensitivity.py":wind.sw.lh.sha(HERE/"road_sensitivity.py")}
    return dict(design=DESIGN,prior=PRIOR,code=code,rows=rows,counts=counts(rows))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    text = table(report["counts"])
    if args.verify or args.save and OUTPUT.exists():
        require(OUTPUT.read_text(encoding="utf8")==text,"Published groups changed")
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        if not OUTPUT.exists():
            with OUTPUT.open("x",encoding="utf8",newline="") as f:
                f.write(text)
    print(table([r for r in report["counts"] if r["group"]=="mixed" and r["cases"]]),end="")
