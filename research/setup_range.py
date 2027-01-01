"""Compare the setup window with explicit drive trials on fixed December receipts."""
import argparse
from datetime import timedelta
import json
import subprocess

import road_end_study as roads
from road_end_study import HERE, archive, cards, digest, require, table

DESIGN = "3379ee719455124c1cb7adbbda273f5fd4e43b20bd5c6a57ec2e8b0bce6aec49"


def expected(home, away):
    n = len(home)
    require(2<=n<=7 and len(away)==n, "Window length")
    stay = sum(len(day[2]) for day in home)
    trials = []
    for hour in range(9,18):
        move = sum(i>0 or h>=hour for i,d in enumerate(away) for h in d[2])
        trials.append(dict(hour=hour,move=move,**{"pass":move-stay>=n}))
    passes = [t for t in trials if t["pass"]]
    require(passes and trials[:len(passes)]==passes, "Drive needs a qualifying start")
    cutoff = passes[-1]["hour"] if len(passes)<9 else None
    result = dict(stay=stay,trials=trials,low=passes[-1]["move"],high=passes[0]["move"],
                  cutoff=cutoff,full=[trials[-1]["move"],trials[0]["move"]])
    if cutoff:
        result["later"] = trials[len(passes)]["move"]-stay
        require(result["low"]-stay==n and result["later"]==n-1, "Unexpected cutoff")
    return result


def summarize(n, rows):
    group = [r for r in rows if r["days"]==n]
    affected = [r for r in group if r["cutoff"]]
    gains = [r["full"][0]-r["stay"] for r in affected]
    trials = [t for r in group for t in r["trials"]]
    passed = sum(t["pass"] for t in trials)
    return dict(days=n,moves=len(group),affected=len(affected),
                issues=len({r["index"] for r in affected}),starts=len({r["dates"][0] for r in affected}),
                routes=len({(r["origin"],r["target"]) for r in affected}),
                late_positive=sum(g>0 for g in gains),late_tie=gains.count(0),late_loss=sum(g<0 for g in gains),
                before_noon=sum(r["cutoff"]<12 for r in affected),
                one_gain=sum(r["low"]==r["high"] for r in affected),passes=passed,fails=len(trials)-passed)


def run():
    require(digest((HERE/"setup_range_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed setup comparison design")
    source,rows,details = roads.replay()
    for key,values in roads.summarize(source,rows,details).items():
        require((HERE/"summary"/(key+".csv")).read_text(encoding="utf8")==table(values),
                "Earlier counts changed")
    cases = [{k:r[k] for k in ("index","origin","target","days","dates")} for r in rows if r["kind"]=="move"]
    payload = dict(sites=source["sites"],runs=source["runs"],cases=cases)
    results = json.loads(subprocess.check_output(["node","check_setup_range.js","--replay"],cwd=HERE,
                                                input=json.dumps(payload).encode(),timeout=120))
    sites = {s["id"]:s for s in source["sites"]}
    for case,result in zip(cases,results,strict=True):
        i = case["index"]
        run = source["runs"][i]
        pair = [sites[case[key]] for key in ("origin","target")]
        base = (archive.stamp(run["fetched"])-archive.offset(pair[0])).date()
        dates = [base+timedelta(days=j+1) for j in range(case["days"])]
        home,away = [cards.scores(run,s,dates) for s in pair]
        km = cards.distance(*(tuple(s[k] for k in ("lat","lon")) for s in pair))
        require(cards.compare(home,away,km)["wind"], "Original comparison failed")
        require(result=={**case,**expected(home,away)}, f"Check setup range for issue {i}")
    return table([summarize(n,results) for n in (2,5,7)])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    path = HERE/"summary/setup_range.csv"
    if args.save:
        with path.open("x",encoding="utf8",newline="") as f:
            f.write(report)
    if args.verify:
        require(path.read_text(encoding="utf8")==report,"Setup counts changed")
    print(report,end="")
