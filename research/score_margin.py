"""Compare nearby common comfort cutoffs with the original hourly forecast scores."""
import argparse
from collections import Counter, defaultdict
from datetime import timedelta
import json
import subprocess

import drive_retention as prior
from drive_retention import HERE, archive, cards, digest, require, table

DESIGN = "1fbe143d8b0a2ab1d13ad4a27d7b7e11e166306a18dd21a2961f70430ca9528c"
CUTOFFS = (75,80,85)


def gains(home,away):
    require(all(len(x)==40 and all(0<=v<=100 for v in x) for x in (home,away)), "Incomplete scores")
    return [[sum(v>=c for v in away[h:])-sum(v>=c for v in home) for c in CUTOFFS] for h in range(9)]


def classify(rows):
    issues = defaultdict(list)
    for r in rows:
        lo,base,hi = r["gains"]
        require(r["gain"]==base and base>=5,"Opening gain changed")
        r["flag"] = min(lo,hi)<5
        issues[r["index"]].append(r)
    for group in issues.values():
        size = sum(r["flag"] for r in group)
        for i,r in enumerate(sorted(group,key=lambda x:(x["gain"],x["km"],x["pair"]))):
            r["smallest"] = i<size


def openings(source,rows):
    sites = {s["id"]:s for s in source["sites"]}
    cases,expected = [],[]
    for r in rows:
        d = [r["start"]+timedelta(days=i) for i in range(5)]
        run = source["runs"][r["index"]]
        pair = [[archive.score(run,sites[k],day,h) for day in d for h in range(9,17)] for k in r["pair"]]
        trials = gains(*pair)
        r["gains"] = trials[3]
        ids = {k:r[k] for k in ("index","origin","target")}
        cases.append(dict(**ids,passed=r["passed"],
                          dates=[f"{cards.MONTH[t.month-1]} {t.day}, {t.year}" for t in d]))
        expected.append(dict(**ids,trials=trials))
    classify(rows)
    js = subprocess.check_output(["node","check_score_margin.js","--replay"],cwd=HERE,
                                 input=json.dumps(dict(**source,cases=cases)).encode(),timeout=120)
    require(json.loads(js)==expected,"Atlas hour comparisons differ from source forecasts")


def describe(rows):
    valid = prior.measured(rows)
    state = Counter(r["state"] for r in rows)
    require(set(state)<=set(prior.OBSERVED)|{"end","late","missing","grid"}, "Unknown follow-up")
    left = sum(r["gains"][0]<5 for r in rows)
    right = sum(r["gains"][2]<5 for r in rows)
    both = sum(max(r["gains"][0],r["gains"][2])<5 for r in rows)
    require(sum(r["flag"] for r in rows)==left+right-both,"Overlap mismatch")
    lost = sum(r["updated"]<5 for r in valid)
    checks = prior.dependence(rows)
    return dict(n=len(rows), flag=left+right-both, lower=left, higher=right, both=both,
                gone=sum(min(r["gains"])<=0 for r in rows),
                end=state["end"], missing=state["missing"], late=state["late"], grid=state["grid"],
                measured=len(valid), lost=lost, retained=len(valid)-lost,
                issues=checks["seen_index"], starts=checks["seen_start"],
                routes=checks["seen_pair"], cells=checks["seen_cells"],
                omit_loss_low=1-checks["omit_high"] if checks["omit_high"]!="" else "",
                omit_loss_high=1-checks["omit_low"] if checks["omit_low"]!="" else "")


def support(rows):
    # The earlier matching routine compares retention. Use our flag as the group here.
    s = prior.support([dict(r,passed=r["flag"]) for r in rows])
    def lost(key):
        return 1-s[key] if s["weight"] else ""
    return dict(strata=s["strata"],weight=s["weight"],flag_loss=lost("passed"),other_loss=lost("other"))


def summarize(rows):
    counts = []
    groups = {"all":rows,"passed":[r for r in rows if r["passed"]],
              "other":[r for r in rows if not r["passed"]]}
    for lo,hi in prior.BANDS:
        groups[f"{lo}-{hi}"] = [r for r in rows if lo<=r["gain"]<=hi]
    for label,group in groups.items():
        for first in (False,True) if label in ("all","passed","other") else (False,):
            sample = [r for r in group if not first or r["first"]]
            for view,flag in (("all",None),("flag",True),("clear",False)):
                part = [r for r in sample if flag is None or r["flag"]==flag]
                counts.append(dict(group=label,first=int(first),view=view,**describe(part)))
    for label,subset in (
        ("smallest",[r for r in rows if r["smallest"]]),
        ("both",[r for r in rows if r["smallest"] and r["flag"]]),
        ("flag_only",[r for r in rows if not r["smallest"] and r["flag"]]),
        ("smallest_only",[r for r in rows if r["smallest"] and not r["flag"]])):
        counts.append(dict(group="all",first=0,view=label,**describe(subset)))
    return dict(score_margin=counts,score_support=[support(rows)])


def run():
    require(digest((HERE/"score_margin_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Comparison design changed")
    source,rows = prior.read_cases()
    prior.select(rows)
    openings(source,rows)
    def selection():
        return [(r["index"],r["pair"],r["first"],r["flag"],r["smallest"],tuple(r["gains"])) for r in rows]
    frozen = selection()
    prior.check(source,rows)
    require(selection()==frozen,"Opening groups changed")
    for key,original in prior.summarize(rows).items():
        require((HERE/"summary"/(key+".csv")).read_text(encoding="utf8")==table(original),
                "Earlier forecast comparison changed")
    return {key:table(values) for key,values in summarize(rows).items()}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    results = {HERE/"summary"/(k+".csv"):v for k,v in run().items()}
    if args.save:
        require(not any(p.exists() for p in results),"Existing results")
        for path,content in results.items():
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(content)
    for path,content in results.items():
        if args.verify:
            require(path.read_text(encoding="utf8")==content,"Results changed")
        print(content,end="")
