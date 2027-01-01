"""Diagnose five-day wind revisions on identical dates and camps."""
import argparse
from collections import Counter
from datetime import timedelta
import json
import subprocess

import shared_hours as shared
from shared_hours import HERE, archive, cards, digest, require, table

DESIGN = "eca758e86eacd92aef463f54082783b95f812bb10ad7a65bf7445398daa8e8ca"


def means(camp):
    return [sum(day[k] for day in camp)/len(camp) for k in (0,1)]


def decision(home, away, km):
    n = len(home)
    score = cards.compare(home,away,km)
    daily = [b[0]-a[0] for a,b in zip(home,away,strict=True)]
    wins = sum(d>=10 for d in daily)
    net = score["hours"]-sum(h<12 for h in away[0][2])
    checks = (
        ("already-comfortable",means(home)[0]>=80), ("destination",means(away)[0]<60),
        ("daytime",score["gain"]<15+.05*km), ("general",score["general"]<10),
        ("hours",score["hours"]<n), ("consistency",wins<=n//2),
        ("worse-day",min(daily)<-10), ("travel",net<n<=score["hours"]))
    misses = [label for label,flag in checks if flag]
    require((not misses)==score["noon"],"Disputed noon decision")
    return dict(misses=misses,wins=wins,net=net,gain=score["gain"])


def sensitivity(before, after, km):
    home = bool(decision(after[0],before[1],km)["misses"])
    away = bool(decision(before[0],after[1],km)["misses"])
    return "either" if home and away else "start" if home else "destination" if away else "neither"


def cases(source, moves):
    sites = {s["id"]:s for s in source["sites"]}
    runs = source["runs"]
    counts = Counter()
    rows = []
    for move in moves:
        if move["days"]!=5:
            continue
        a,b,i = (move[k] for k in ("origin","target","index"))
        pair = (sites[a],sites[b])
        first = (archive.stamp(runs[i]["fetched"])-archive.offset(pair[0])).date()+timedelta(days=1)
        dates = [first+timedelta(days=j) for j in range(5)]
        state = shared.follow_state(runs,i,pair,dates)
        counts[state]+=1
        if state!="full":
            continue
        km = cards.distance(*(tuple(s[k] for k in ("lat","lon")) for s in pair))
        def scores(j):
            return [cards.scores(runs[j],s,dates) for s in pair]
        before,after = scores(i),scores(i+1)
        opening,latest = decision(*before,km),decision(*after,km)
        require(not opening["misses"],"Noon selection differs")
        previous = bool(decision(*scores(i-1),km)["misses"]) if i and runs[i-1] else None
        cells = shared.roads.weekly.cells(runs[i])
        key = (i,first,*(tuple(cells[k]) for k in (a,b)))
        rows.append(dict(grid=key,index=i,drive=(a,b),days=dates,dates=move["dates"],state=state,
                         before=before,after=after,opening=opening,latest=latest,preview=previous,
                         side=sensitivity(before,after,km),no_cost=cards.compare(*after,0)["noon"]))
    require(counts==Counter(full=14,remaining=7,end=2,missing=6,late=4),"Updated calendar")
    return rows


def expected_focus(r):
    misses = r["latest"]["misses"]
    old,new = r["before"],r["after"]
    if "worse-day" in misses or "consistency" in misses:
        loss = "worse-day" in misses
        delta = lambda pair,i: pair[1][i][0]-pair[0][i][0]
        index = min((i for i in range(5) if loss or delta(old,i)>=10),key=lambda i:delta(new,i))
        require(delta(new,index)<(-10 if loss else 10),"Expected a lost date")
        return dict(reason="worse-day" if loss else "consistency",date=r["dates"][index],
                    before=[s[index][0] for s in old],after=[s[index][0] for s in new])
    if misses and misses[0] in ("daytime","destination","already-comfortable","general"):
        k = int(misses[0]=="general")
        return dict(reason=misses[0],date=None,before=[means(s)[k] for s in old],
                    after=[means(s)[k] for s in new])
    return None


def verify(rows, results):
    def close(x,y):
        if isinstance(x,list):
            return isinstance(y,list) and len(x)==len(y) and all(map(close,x,y))
        if isinstance(x,float):
            return isinstance(y,(int,float)) and abs(x-y)<1e-8
        if isinstance(x,dict):
            return isinstance(y,dict) and x.keys()==y.keys() and all(close(v,y[k]) for k,v in x.items())
        return x==y
    for r,actual in zip(rows,results,strict=True):
        old,new = r["before"],r["after"]
        misses = r["latest"]["misses"]
        daily = [dict(date=date,saved=old[1][i][0]-old[0][i][0],gain=new[1][i][0]-new[0][i][0])
                 for i,date in enumerate(r["dates"])]
        expected = dict(preview=r["preview"],misses=misses,net=r["latest"]["net"],
                        original=r["opening"]["net"],saved=list(map(means,old)),latest=list(map(means,new)),
                        days=daily if misses else None,focus=expected_focus(r))
        require(close(expected,actual),"Planner and independent reconstruction disagree")


def collapse(rows):
    # Post hoc sensitivity. Only combine if all inputs, decisions and signs
    # reported in these tables agree despite potentially different distances.
    unique = {}
    for r in rows:
        prior = unique.setdefault(r["grid"],r)
        require(all(prior[k]==r[k] for k in ("before","after","opening","latest","preview","side","no_cost")),
                "Shared cells produced different results")
    return list(unique.values())


def summarize(rows):
    tests,sides,signals = [],[],[]
    for sample,group in (("drives",rows),("cells",collapse(rows))):
        for result in ("all","short","pass"):
            items = [r for r in group if result=="all" or bool(r["latest"]["misses"])==(result=="short")]
            dates = shared.schedule(items if sample=="drives" else
                                    [dict(r,drive=r["grid"][2:]) for r in items])
            count = Counter(k for r in items for k in r["latest"]["misses"])
            keys = ("moves","issues","starts","dates","blocks","drives")
            tests.append(dict(sample=sample,result=result,**{k:dates[k] for k in keys},
                       enough=sum(r["latest"]["net"]>=5 for r in items),
                       home=count["already-comfortable"],destination=count["destination"],
                       base=sum(r["latest"]["gain"]<15 for r in items),
                       distance=sum(r["latest"]["gain"]>=15 and "daytime" in r["latest"]["misses"] for r in items),
                       general=count["general"],hours=count["hours"],travel=count["travel"],
                       consistency=count["consistency"],loss=count["worse-day"],
                       pass_without_distance=sum(r["no_cost"] for r in items)))
            if result=="all":
                continue
            counts = Counter(r["side"] for r in items)
            def shift(r,k):
                return means(r["after"][k])[0]-means(r["before"][k])[0]
            sides.append(dict(sample=sample,result=result,total=len(items),start_only=counts["start"],
                       destination_only=counts["destination"],either=counts["either"],neither=counts["neither"],
                       start_improved=sum(shift(r,0)>0 for r in items),destination_worsened=sum(shift(r,1)<0 for r in items),
                       both=sum(shift(r,0)>0>shift(r,1) for r in items)))
            common = [r for r in items if r["preview"] is not None]
            minimum = lambda r:r["opening"]["wins"]==3
            signals.append(dict(sample=sample,result=result,total=len(items),minimum=sum(map(minimum,items)),
                         missing=len(items)-len(common),available=len(common),none=0,
                         previous=sum(r["preview"] for r in common),minimum_matched=sum(map(minimum,common)),
                         both=sum(r["preview"] and minimum(r) for r in common)))
    return dict(drive_tests=tests,drive_sides=sides,drive_signals=signals)


def run():
    require(digest((HERE/"drive_changes_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Drive comparison design changed")
    source,moves,_ = shared.sample()
    rows = cases(source,moves)
    payload = dict(sites=source["sites"],runs=source["runs"],
                   cases=[dict(index=r["index"],origin=r["drive"][0],target=r["drive"][1],dates=r["dates"])
                          for r in rows])
    raw = subprocess.check_output(["node","check_drive_changes.js"],cwd=HERE,
                                  input=json.dumps(payload).encode(),timeout=120)
    verify(rows,json.loads(raw))
    return summarize(rows)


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
