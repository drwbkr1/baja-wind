"""What kept the camper at home? Check five-day decisions without changing the atlas."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from math import isclose
import subprocess

from beach_change import eligible
from collect import require
from evaluate import distance
from offer_study import compare
from outlook import cached_issue, digest, request_points
from paired_errors import table
from pick_distance import free
import repeat_study as prior
from repeat_study import HERE, HOUR, days, offset, stamp
import sites
from stability import save

PLAN = "86670d14605c1010491db21b4c33286a2eafecb0e2bf26df271bd4c281e2abe8"
MANIFEST = "15842318e82a731a3ff24a4aad037c2497dac2452df5b5294020c0aea929b463"
FROZEN = "2aad291bf06ee402ec965d12356032c8032b7452e8a2b072005f2a8743090cea"
ROOT = sites.DATA/"experiments"/"stay-v1"
RADII = (100,200)
REASONS = ("already-comfortable","destination","daytime","general","hours","consistency","worse-day")


def inputs():
    require(digest((HERE/"stay_design.md").read_text(encoding="utf8").encode())==PLAN, "Changed design")
    source,manifest = prior.inputs()
    roster,runs = source["sites"],source["runs"]
    version = request_points(roster)[2]
    for hour in (0,12):
        init = datetime(2026,12,30,hour)
        path = sites.ROOT/"forecasts"/f"{init:%Y%m%d_%H}_{version}.json.gz"
        manifest[path.name] = digest(path.read_bytes())
        f = cached_issue(sites.ROOT,roster,init)
        require(stamp(f["init"])==init and init+6*HOUR<=stamp(f["fetched"])<init+24*HOUR,
                "Wrong issue or receipt")
        runs.append(f)
    require(len(runs)==27 and digest(json.dumps(manifest,sort_keys=True).encode())==MANIFEST,
            "Changed forecast inputs")
    return dict(sites=roster,runs=runs),manifest


def explain(here,away,km):
    require(len(here)==len(away)==5, "Five full days required")
    ref = compare(here,away,km)
    changes = [y[0]-x[0] for x,y in zip(here,away,strict=True)]
    wins = sum(x>=10 for x in changes)
    limit = 15+.05*km
    failed = (sum(x[0] for x in here)/5>=80, sum(x[0] for x in away)/5<60,
              ref["gain"]<limit, ref["general"]<10, ref["hours"]<5, wins<3, min(changes)<-10)
    misses = [k for k,miss in zip(REASONS,failed,strict=True) if miss]
    noon = ref["hours"]-sum(h<12 for h in away[0][2])
    require(ref["wind"]==(not misses) and ref["noon"]==(not misses and noon>=5), "Changed planner rule")
    return dict(misses=misses,hours=ref["hours"],wins=wins,noon=noon,changes=changes,
                limit=limit,rank=ref["rank"],km=km)


def verify_facts(row, expected):
    facts = row["facts"]
    if row["kind"]!="stay":
        require(facts is None,"Unexpected explanation")
        return
    lead = row["ranked"][0]
    require(facts and facts["id"]==lead["id"] and facts["threshold"]==10 and facts["needed"]==3 and
            all(facts[k]==lead[k] for k in ("misses","wins","hours")) and
            isclose(facts["requiredGain"],expected["limit"],abs_tol=1e-9), "Wrong reason")
    for d,date,x in zip(facts["days"],row["dates"],expected["changes"],strict=True):
        require(d["date"]==date and isclose(d["gain"],x,abs_tol=1e-9) and
                d["result"]==("win" if x>=10 else "loss" if x< -10 else "other"), "Wrong date or gain")


def choose(row):
    if row["kind"]=="move":
        return "original",row["ranked"][0]
    for alt in row["ranked"]:
        if alt["misses"]==["consistency"] and alt["wins"]==2:
            return "added",alt
    return None,None


def point(run,k):
    g = run["data"][k]
    return g["lat"],g["lon"]


def prepare(source):
    proc = subprocess.run(["node","check_stay.js","--replay"],cwd=HERE,input=json.dumps(source).encode(),
                          stdout=subprocess.PIPE,check=True,timeout=90)
    app = json.loads(proc.stdout)
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    require(len(pool)==32, "Changed starts")
    left = {(i,k,r) for i,f in enumerate(source["runs"]) if f for k in pool for r in RADII}
    scores = {}
    for row in app:
        i,a,radius = (row[k] for k in ("index","origin","radius"))
        require((i,a,radius) in left, "Unexpected or duplicated comparison")
        left.remove((i,a,radius))
        f = source["runs"][i]
        first = (stamp(f["fetched"])-offset(pool[a])).date()+timedelta(days=1)
        require([datetime.strptime(t,"%b %d, %Y").date() for t in row["dates"]]==
                [first+timedelta(days=j) for j in range(5)], "Wrong calendar")
        if (i,first) not in scores:
            scores[i,first] = {k:days(f,s,first) for k,s in pool.items()}
        values = scores[i,first]
        expected = {}
        for b,s in pool.items():
            km = distance(xy[a],xy[b])
            if km<=radius and free(s) and point(f,a)!=point(f,b) and values[b]:
                expected[b] = explain(values[a],values[b],km)
        order = sorted(expected,key=lambda k:(bool(expected[k]["misses"]),-expected[k]["rank"],
                                              expected[k]["km"],k))
        require([x["id"] for x in row["ranked"]]==order, "Ranking or coverage changed")
        for actual in row["ranked"]:
            est = expected[actual["id"]]
            require(all(actual[k]==est[k] for k in ("misses","hours","wins","noon")), "Wrong drive tests")
        lead = expected[order[0]] if order else None
        kind = "watch" if not lead else "stay" if lead["misses"] else "move"
        require(row["kind"]==kind, "Different decision")
        verify_facts(row,lead)
        row["group"],row["choice"] = choose(row)
    require(not left, "Missing comparison")
    return app,pool


def binding(rows):
    return digest(json.dumps(rows,sort_keys=True,allow_nan=False).encode())


def follow(row,runs,pool):
    i,a,b = row["index"],row["origin"],row["choice"]["id"]
    if i+1==len(runs):
        return dict(status="outside")
    now,later = runs[i:i+2]
    if not later:
        return dict(status="missing")
    require(stamp(later["init"])-stamp(now["init"])==12*HOUR and
            stamp(later["fetched"])>stamp(now["fetched"]), "Wrong next issue")
    require(all(point(now,k)==point(later,k) for k in (a,b)), "Forecast point shifted")
    first = datetime.strptime(row["dates"][0],"%b %d, %Y").date()
    cutoff = datetime.combine(first,datetime.min.time())+min(offset(pool[k]) for k in (a,b))
    if stamp(later["fetched"])>=cutoff:
        return dict(status="late")
    home,away = (days(later,pool[k],first) for k in (a,b))
    require(home and away, "Missing dates in a timely forecast")
    xy = [(pool[k]["lat"],pool[k]["lon"]) for k in (a,b)]
    return dict(status="matched",**explain(home,away,distance(*xy)))


def overview(rows):
    counts = Counter()
    for row in rows:
        counts[row["kind"]] += 1
        if row["kind"]=="stay":
            alt = row["ranked"][0]
            counts[alt["misses"][0]] += 1
            counts["five_after_noon"] += alt["noon"]>=5
            counts["only_consistency"] += alt["misses"]==["consistency"]
            counts["two_wins_only"] += alt["misses"]==["consistency"] and alt["wins"]==2
    require(sum(counts[k] for k in REASONS)==counts["stay"], "Unexplained stay")
    keys = ("watch","move","stay",*REASONS,"five_after_noon","only_consistency","two_wins_only")
    return dict(starts=len(rows),**{k.replace("-","_"):counts[k] for k in keys})


def drive_totals(rows):
    counts = Counter()
    routes,issues = set(),set()
    for r in rows:
        a,b = r["choice"],r["next"]
        routes.add((r["origin"],a["id"]))
        issues.add(r["index"])
        counts["led"] += r["ranked"][0]==a
        counts["five"] += a["noon"]>=5
        counts["net"] += a["noon"]
        counts[b["status"]] += 1
        if b["status"]!="matched":
            continue
        strict = not b["misses"]
        relaxed = strict or (b["misses"]==["consistency"] and b["wins"]==2)
        enough = b["noon"]>=5
        counts["initial_net"] += a["noon"]
        counts["next_net"] += b["noon"]
        counts["next_five"] += enough
        counts["next_loss"] += b["noon"]<0
        counts["next_three"] += strict
        counts["next_two"] += relaxed
        counts["next_three_noon"] += strict and enough
        counts["next_two_noon"] += relaxed and enough
    require(sum(counts[k] for k in ("outside","missing","late","matched"))==len(rows),
            "Missing follow-up category")
    keys = ("led five net outside missing late matched initial_net next_net next_five next_loss "
            "next_three next_two next_three_noon next_two_noon").split()
    return dict(drives=len(rows),routes=len(routes),issues=len(issues),**{k:counts[k] for k in keys})


def run():
    source,manifest = inputs()
    cases,pool = prepare(source)
    require(binding(cases)==FROZEN, "Changed initial choices before follow-up")
    runs = source["runs"]
    cases = [dict(r,next=follow(r,runs,pool)) if r["choice"] else r for r in cases]
    summaries,drives = [],[]
    groups = [("all",cases),("earlier",[r for r in cases if r["index"]<25]),
              ("dec30",[r for r in cases if r["index"]>=25])]
    groups.extend((run["init"],[r for r in cases if r["index"]==i])
                  for i,run in enumerate(runs) if run)
    for period,group in groups:
        for radius in RADII:
            rows = [r for r in group if r["radius"]==radius]
            stats = overview(rows)
            summaries.append(dict(period=period,radius=radius,**stats))
            for kind in ("original","added"):
                counts = drive_totals([r for r in rows if r["group"]==kind])
                require(counts["drives"]==(stats["move"] if kind=="original" else
                        sum(r["kind"]=="stay" and any(a["wins"]==2 and a["misses"]==["consistency"]
                            for a in r["ranked"]) for r in rows)), "Changed drive count")
                drives.append(dict(period=period,radius=radius,group=kind,**counts))
    files = ("stay.py","check_stay.js","planner.js","wind.js","offer_study.py","repeat_study.py",
             "pick_distance.py","beach_change.py","evaluate.py","sites.py","outlook.py")
    # Follow-up breakdown of the leading miss within the five-extra-hour subset.
    reasons = []
    for radius in RADII:
        for reason in REASONS:
            leads = [r["ranked"][0] for r in cases if r["radius"]==radius and r["kind"]=="stay"
                     and r["ranked"][0]["misses"][0]==reason]
            reasons.append(dict(radius=radius,reason=reason,stays=len(leads),
                                five_after_noon=sum(a["noon"]>=5 for a in leads)))
    return dict(design=PLAN,forecast=MANIFEST,choices=FROZEN,roster=prior.gulf.NEW[0],files=manifest,
                sources={k:digest((HERE/k).read_bytes()) for k in files},
                slots=[r and r["fetched"] for r in runs],cases=cases,
                tables=dict(stay=summaries,stay_drives=drives,stay_reasons=reasons))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    if args.save:
        ROOT.mkdir(exist_ok=True,parents=True)
        print("Local record",save(ROOT,report).name)
    for name,rows in report["tables"].items():
        path = HERE/"summary"/(name+".csv")
        if args.verify or (args.save and path.exists()):
            require(path.read_text(encoding="utf8")==table(rows), "Different table "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as stream:
                stream.write(table(rows))
        print(table([r for r in rows if r.get("period","all")=="all"]),end="")
