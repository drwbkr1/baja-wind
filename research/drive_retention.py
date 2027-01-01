"""Check five-day noon selections against the next scheduled IFS receipt."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from fractions import Fraction
import json
from statistics import median
import subprocess

import map_drive
from map_drive import HERE, archive, cards, digest, require, table

DESIGN = "b48e5644053fc82b888c4efa95bf320b7b09766c21ff1ad173fa5d4f5b8c386a"
OBSERVED = ("full","morning")
BANDS = ((5,7),(8,11),(12,40))


def read_cases():
    """Require the original selection and its published aggregate counts."""
    for name,expected in (("drive_retention",DESIGN),("map_drive",map_drive.DESIGN),
                          ("pick_fit",cards.PLAN)):
        require(digest((HERE/(name+"_design.md")).read_text(encoding="utf8").encode())==expected,
                "Changed study design")
    source,_ = archive.inputs()
    payload = json.dumps(source).encode()

    def replay(file):
        return json.loads(subprocess.check_output(["node",file,"--replay"],cwd=HERE,input=payload,timeout=150))

    prior = cards.reconcile(source,replay("check_pick_fit.js"))
    for key,values in cards.summarize(prior,source["runs"]).items():
        require((HERE/"summary"/(key+".csv")).read_text(encoding="utf8")==table(values),"Card counts changed")
    rows = map_drive.reconcile(source,prior,replay("check_map_drive.js"))
    report = table([map_drive.summarize(rows,n,m) for m in cards.METRICS for n in (5,2,7)])
    require(report==(HERE/"summary/map_drive.csv").read_text(encoding="utf8"),"Drive replay changed")
    sites = {s["id"]:s for s in source["sites"]}
    selected = []
    for row in rows:
        if row["metric"]!="daytime" or row["days"]!=5:
            continue
        for c in row["higher"]:
            if "gains" not in c or c["gains"][3]<5:
                continue
            i,a,b = row["index"],row["origin"],c["id"]
            xy = [tuple(sites[k][v] for v in ("lat","lon")) for k in (a,b)]
            selected.append(dict(index=i,origin=a,target=b,start=row["start"],pair=(a,b),
                                 cells=cells(source["runs"][i],(a,b)),km=cards.distance(*xy),
                                 gain=c["gains"][3],passed=c["passes"][3]))
    require(len(selected)==len({(r["index"],r["pair"]) for r in selected})==168 and
            sum(r["passed"] for r in selected)==38,"Unexpected opening sample")
    return source,selected


def cells(run,pair):
    return tuple(tuple(run["data"][k][v] for v in ("lat","lon")) for k in pair)


def select(rows):
    """Set the quota and first occurrence flags without any follow-up data."""
    groups = defaultdict(list)
    seen = set()
    for r in sorted(rows,key=lambda x:(x["index"],x["km"],x["pair"])):
        groups[r["index"]].append(r)
        key = r["passed"],r["cells"],r["start"]
        r["first"] = key not in seen
        seen.add(key)
    for group in groups.values():
        quota = sum(r["passed"] for r in group)
        for j,r in enumerate(sorted(group,key=lambda x:(-x["gain"],x["km"],x["pair"]))):
            r["largest"] = j<quota


def net(slots):
    home,away = slots
    require(len(home)==len(away)==5 and all(len(d)==8 and set(d)<={"0","1"} for d in home+away),
            "Need five complete local days")
    return sum(d.count("1") for d in away)-away[0][:3].count("1")-sum(d.count("1") for d in home)


def timing(receipt,midnight):
    if receipt>midnight+9*archive.HOUR:
        return "late"
    return "full" if receipt<midnight else "morning"


def check(source,rows):
    sites = {s["id"]:s for s in source["sites"]}
    runs = source["runs"]
    cases = []
    for r in rows:
        dates = [r["start"]+timedelta(days=j) for j in range(5)]
        cases.append(dict(index=r["index"],origin=r["origin"],target=r["target"],
                          dates=[f"{cards.MONTH[d.month-1]} {d.day}, {d.year}" for d in dates]))
    result = json.loads(subprocess.check_output(["node","check_drive_retention.js","--replay"],cwd=HERE,
                        input=json.dumps(dict(**source,cases=cases)).encode(),timeout=120))
    for r,js in zip(rows,result,strict=True):
        i = r["index"]
        pair = [sites[k] for k in r["pair"]]
        dates = [r["start"]+timedelta(days=j) for j in range(5)]
        midnight = datetime.combine(r["start"],datetime.min.time())+min(map(archive.offset,pair))

        def slots(run):
            return [["".join("1" if archive.score(run,s,d,h)>=80 else "0" for h in range(9,17))
                     for d in dates] for s in pair]

        def decision(run):
            return cards.compare(*(cards.scores(run,s,dates) for s in pair),r["km"])["noon"]

        before = slots(runs[i])
        require(net(before)==r["gain"] and decision(runs[i])==r["passed"],"Opening disagreement")
        expected = dict(index=i,origin=r["origin"],target=r["target"],before=before,**{"pass":r["passed"]})
        if i+1==len(runs):
            state = "end"
        elif not runs[i+1]:
            state = "missing"
        elif cells(runs[i+1],r["pair"])!=r["cells"]:
            state = "grid"
        else:
            state = timing(archive.stamp(runs[i+1]["fetched"]),midnight)
        expected["state"] = r["state"] = state
        if state in OBSERVED:
            after = slots(runs[i+1])
            r["updated"] = net(after)
            r["again"] = decision(runs[i+1]) if state=="full" else None
            expected.update(after=after,again=r["again"])
        require(js==expected, f"Check issue {i}, {state} at the original local hours")


def measured(group):
    return [r for r in group if r["state"] in OBSERVED]


def retained(group):
    return sum(r["updated"]>=5 for r in group)


def summary(group):
    valid = measured(group)
    state = Counter(r["state"] for r in group)
    counts = {k:state[k] for k in ("end","missing","grid","late","full","morning")}
    require(len(group)==sum(counts.values()),"Unaccounted follow-up")
    full = [r for r in valid if r["state"]=="full"]
    yes = retained(valid)
    extra = sum(0<r["updated"]<5 for r in valid)
    tie = sum(r["updated"]==0 for r in valid)
    loss = sum(r["updated"]<0 for r in valid)
    require(len(valid)==yes+extra+tie+loss,"Unbalanced outcomes")
    med = lambda key: median(r[key] for r in valid) if valid else ""
    return dict(n=len(group),**counts,measured=len(valid),retained=yes,small=extra,tie=tie,loss=loss,
                full_retained=retained(full),full_pass=sum(r["again"] for r in full),
                opening_median=med("gain"),update_median=med("updated"),
                lower=yes,upper=yes+len(group)-len(valid))


def dependence(group):
    valid = measured(group)
    def distinct(rows,prefix):
        return {prefix+k:len({r[k] for r in rows}) for k in ("index","start","pair","cells")}
    rates = []
    for day in {r["start"] for r in valid}:
        kept = [r for r in valid if r["start"]!=day]
        if kept:
            rates.append(Fraction(retained(kept),len(kept)))
    return dict(**distinct(group,"all_"),**distinct(valid,"seen_"),
                omit_low=float(min(rates)) if rates else "",omit_high=float(max(rates)) if rates else "")


def support(rows):
    groups = defaultdict(lambda:[[],[]])
    for r in measured(rows):
        groups[r["index"],r["gain"]][int(r["passed"])].append(r)
    weight = matched = 0
    totals = [Fraction(0),Fraction(0)]
    for pair in groups.values():
        n = min(map(len,pair))
        if not n:
            continue
        weight += n
        matched += 1
        for i,g in enumerate(pair):
            totals[i] += Fraction(n*retained(g),len(g))
    return dict(strata=matched,weight=weight,passed=float(totals[1]/weight) if weight else "",
                other=float(totals[0]/weight) if weight else "")


def summarize(rows):
    results,checks = [],[]
    groups = {"passed":[r for r in rows if r["passed"]],"other":[r for r in rows if not r["passed"]],
              "all":rows,"largest":[r for r in rows if r["largest"]],
              "both":[r for r in rows if r["passed"] and r["largest"]],
              "passed_only":[r for r in rows if r["passed"] and not r["largest"]],
              "largest_only":[r for r in rows if not r["passed"] and r["largest"]]}
    for key,group in groups.items():
        results.append(dict(group=key,view="all",**summary(group)))
        checks.append(dict(group=key,**dependence(group)))
        if key in ("passed","other"):
            results.append(dict(group=key,view="first",**summary([r for r in group if r["first"]])))
            for a,b in BANDS:
                results.append(dict(group=key,view=f"{a}-{b}",**summary([r for r in group if a<=r["gain"]<=b])))
    return dict(drive_retention=results,drive_repeats=checks,drive_support=[support(rows)])


def run():
    source,rows = read_cases()
    select(rows)
    check(source,rows)
    return {k:table(values) for k,values in summarize(rows).items()}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    reports = {HERE/"summary"/(k+".csv"):text for k,text in run().items()}
    if args.save:
        require(not any(p.exists() for p in reports),"Existing results")
        for p,text in reports.items():
            with p.open("x",encoding="utf8",newline="") as out:
                out.write(text)
    if args.verify:
        for p,text in reports.items():
            require(p.read_text(encoding="utf8")==text,"Drive results changed")
    for text in reports.values():
        print(text,end="")
