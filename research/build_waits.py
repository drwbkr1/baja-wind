"""Stress the logged availability of the original December moves. No live forecasts."""
import argparse
from collections import Counter
from datetime import timedelta
import json
import subprocess

import build_bounds as builds
from collect import require
from early_wind import active
import morning
from outlook import digest
from paired_errors import table
from repeat_study import HERE, inputs, stamp
from stability import save

DESIGN = "32e4666b3e9380ea45bd9ffae8a659aadadf64fd44c3ff6547cc4477c55ed952"
DELAYS_MS = (0,5000,28407,28408,30000,300000,3600000)
SUMMARY = HERE/"summary"/"build_waits.csv"
ROOT = builds.DATA/"experiments"/"build-waits-v1"


def classify(row,files,done,delay):
    evening,check = stamp(row["at"]),stamp(row["now"])
    start,update = row["saved"],row["morning"]
    if done[start]+delay>evening:
        return "lost_evening",False,None
    if not update or update<=start:
        return "no_update",False,None
    if done[update]+delay>check:
        available = [r for r in files if r and done[r["init"]]+delay<=check]
        older = active(available,check)
        require(not older or older["init"]<update,"Unexpected later update")
        change = row["change"]["revision"] if not row["warning"] else None
        return "delayed",bool(older),change
    return "warning" if row["warning"] else "checked",False,None


def summarize(moves,files,done):
    for label,(hour,_) in morning.CUTS.items():
        for scope in ("free","all"):
            subset = [r for r in moves if r["scope"]==scope and r["hour"]==hour]
            for ms in DELAYS_MS:
                counts,issues,routes = Counter(),set(),set()
                for row in subset:
                    status,prior,change = classify(row,files,done,timedelta(milliseconds=ms))
                    counts[status] += 1
                    if status=="checked":
                        issues.add(row["morning"])
                        routes.add((row["origin"],row["target"]))
                    if status=="delayed":
                        counts["older_usable"] += int(prior)
                        effect = "review" if change is None else "up" if change>0 else "down" if change<0 else "same"
                        counts["hidden_"+effect] += 1
                lost = ("lost_evening","no_update","delayed","warning","checked")
                hidden = ("hidden_up","hidden_down","hidden_same","hidden_review")
                require(sum(counts[k] for k in lost)==len(subset) and
                        sum(counts[k] for k in hidden)==counts["delayed"],"Unclassified opening")
                yield dict(at=label,scope=scope,extra_ms=ms,moves=len(subset),
                           **{k:counts[k] for k in lost},routes=len(routes),issues=len(issues),
                           older_usable=counts["older_usable"],**{k:counts[k] for k in hidden})


def inspect_losses(moves,files,done):
    """After seeing the delayed declines, check magnitude and the five-hour threshold."""
    for scope in ("free","all"):
        delayed = [r for r in moves if r["hour"]==10 and r["scope"]==scope and
                   classify(r,files,done,timedelta(0))[0]=="checked" and
                   classify(r,files,done,timedelta(seconds=30))[0]=="delayed"]
        changes = [r["change"] for r in delayed]
        yield dict(scope=scope,issues=len({r["morning"] for r in delayed}),checked=len(changes),
                   largest_drop=max((-c["revision"] for c in changes),default=None),
                   below=sum(c["remaining"]>=5>c["updated"] for c in changes),
                   at_five=sum(c["updated"]==5 for c in changes))


def run():
    require(digest((HERE/"build_waits_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed contingency design")
    require(digest((HERE/"morning_design.md").read_text(encoding="utf8").encode())==morning.DESIGN,
            "Original design changed")
    raw = (builds.DATA/"experiments"/"atlas-build-v1"/"reports.json").read_bytes()
    require(digest(raw)==builds.SOURCE,"Changed build reports")
    source,manifest = inputs()
    files = source["runs"]
    done,_ = builds.bounds(files,json.loads(raw))
    clocks = [dict(local=label,**builds.openings(files,done,*cut)) for label,cut in morning.CUTS.items()]
    require(table(clocks)==(HERE/"summary"/"build_bounds.csv").read_text(encoding="utf8"),
            "Original timing changed")
    result = subprocess.run(["node","morning.js"],cwd=HERE,input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=90)
    rows = json.loads(result.stdout)
    original = list(morning.verify(source,rows))
    require(table(original)==(HERE/"summary"/"morning.csv").read_text(encoding="utf8"),"Original moves changed")
    moves = [r for r in rows if r["kind"]=="move"]
    counts = list(summarize(moves,files,done))
    for before,after in zip(original,[r for r in counts if not r["extra_ms"]],strict=True):
        require(all(before[k]==after[k] for k in ("at","scope","checked","warning")) and
                before["move"]==after["moves"] and before["no_morning"]+before["same"]==after["no_update"]
                and not (after["lost_evening"] or after["delayed"]),"Baseline availability changed")
    code = ("build_waits.py","build_bounds.py","morning.py","morning.js","early_wind.py",
            "repeat_study.py","wind.js","planner.js","atlas_output.py")
    return dict(design=DESIGN,reports=builds.SOURCE,manifest=manifest,moves=moves,counts=counts,
                losses=list(inspect_losses(moves,files,done)),
                code={name:digest((HERE/name).read_bytes()) for name in code})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--losses",action="store_true",help="Show the follow-up on 30-second delays")
    args = parser.parse_args()
    report = run()
    text = table(report["counts"])
    if args.verify or args.save and SUMMARY.exists():
        require(text==SUMMARY.read_text(encoding="utf8"),"Changed delay comparison")
    if args.save:
        if not SUMMARY.exists():
            with SUMMARY.open("x",encoding="utf8",newline="") as out:
                out.write(text)
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
    print(table(report["losses"]) if args.losses else text,end="")
