"""Separate the first reason to stay from a single decisive check in the camping forecasts."""
import argparse
from collections import Counter
import csv
from datetime import timedelta
import json
from math import floor
import subprocess

from drive_retention import HERE, archive, cards, cells, digest, require, table
import road_gaps_layer as roads
from stay import REASONS

DESIGN = "b847bd8acc529e80c6097be53d456b1414b5dcf4bd8ada819abde9eabce5ff38"
ROADS = "97f4d95d9afe9e02ee35a76ada390af6682a27a5b818ccbcae9743d1821eb35a"
SUMMARY = HERE/"summary"
LENGTHS = range(2,8)
SETUPS = (9,12,15,17)
MAPS = ("direct","missing","within","mixed","over")


def distance_test(gain,km,refs,lengths):
    """Use unrounded metres for the independent check against a whole-km allowance."""
    def fits(k):
        return gain>=15+.05*k
    if not fits(km):
        return None,"direct"
    limit = floor((gain-15)*20)
    while not fits(limit):
        limit -= 1
    while fits(limit+1):
        limit += 1
    if not limit or not refs:
        return limit,"missing"
    require(len(refs)==len(lengths)==4,"Expected four road scenarios")
    if any(isinstance(x,str) or x<1000 for x in refs):
        return limit,"missing"
    count = sum(x<=limit*1000 for x in lengths)
    return limit,"within" if count==4 else "mixed" if count else "over"


def assess(home,away,km,refs,lengths):
    n = len(home)
    require(n in LENGTHS and len(away)==n and 0<=km<=100,"Unexpected dates or distance")
    mean = lambda d,i: sum(x[i] for x in d)/n
    before,after = mean(home,0),mean(away,0)
    gain = after-before
    delta = [b[0]-a[0] for a,b in zip(home,away,strict=True)]
    wins = sum(x>=10 for x in delta)
    stay = sum(len(d[2]) for d in home)
    gains = [sum(len(d[2]) for d in away[1:])+sum(t>=h for t in away[0][2])-stay
             for h in range(9,18)]
    failed = (before>=80,after<60,gain<15+.05*km,mean(away,1)-mean(home,1)<10,
              gains[0]<n,2*wins<=n,min(delta)<-10)
    misses = [k for k,bad in zip(REASONS,failed,strict=True) if bad]
    a = cards.compare(home,away,km)
    require((not misses)==a["wind"] and (not misses and gains[3]>=n)==a["noon"] and
            (not misses and gains[6]>=n)==a["afternoon"],"Changed decision")
    limit,label = distance_test(gain,km,refs,lengths)
    latest = max((h for h,v in enumerate(gains,9) if v>=n),default=None)
    return dict(misses=misses,wins=wins,gains=gains,latest=latest,limit=limit,map=label,
                required=n,rank=floor(after-.05*km+.5),floor=gain<15)


def prepare():
    require(digest((HERE/"stay_time_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed plan")
    source,_ = archive.inputs()
    roster = source["sites"]
    data,refs = roads.read(archive.sites.ROOT,roster)
    links = data["links"]
    require(roads.digest(roads.encode(dict(measures=links,roads=refs)))==ROADS,"Road evidence changed")
    layers = dict(roadGaps=roads.display(links,refs))
    roads.roads.attach(layers,archive.sites.ROOT,roster)
    require(set(layers["crossings"])|set(layers["otherRoads"])==set(links),"Missing map comparisons")
    js = subprocess.check_output(["node","check_stay_time.js","--replay"],cwd=HERE,
                                 input=json.dumps(dict(**source,layers=layers)).encode(),timeout=120)
    rows = json.loads(js)
    actual = {(r["index"],r["origin"],r["days"]):r for r in rows}
    require(len(actual)==len(rows)==20*32*6,"Repeated or missing previews")
    pool = {s["id"]:s for s in roster if cards.eligible(s)}
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    require(len(pool)==32,"Unexpected starts")
    distances = {a:{b:cards.distance(x,y) for b,y in xy.items()} for a,x in xy.items()}
    seen = set()
    results = []
    for i,run in enumerate(source["runs"]):
        if not run:
            continue
        starts = {(archive.stamp(run["fetched"])-archive.offset(s)).date()+timedelta(days=1)
                  for s in pool.values()}
        require(len(starts)==1,"Check local calendars")
        start = starts.pop()
        dates = [start+timedelta(days=j) for j in range(7)]
        labels = [f"{cards.MONTH[d.month-1]} {d.day}, {d.year}" for d in dates]
        full = {k:cards.scores(run,s,dates) for k,s in pool.items()}
        for a,km in distances.items():
            first = (start,a) not in seen
            seen.add((start,a))
            candidates = [b for b in pool if a!=b and cards.free(pool[b]) and km[b]<=100
                          and len(set(cells(run,(a,b))))==2]
            for n in LENGTHS:
                obs = actual.pop((i,a,n))
                ranked = []
                for b in candidates:
                    link = a+"|"+b
                    x = assess(full[a][:n],full[b][:n],km[b],refs.get(link),links.get(link))
                    ranked.append(dict(target=b,cells=cells(run,(a,b)),**x))
                ranked.sort(key=lambda x:(bool(x["misses"]),-x["rank"],km[x["target"]],x["target"]))
                kind = "watch" if not ranked else "stay" if ranked[0]["misses"] else "move"
                require(obs["kind"]==kind and obs["dates"]==labels[:n],"Decision or dates differ")
                for choice,display in zip(ranked,obs["ranked"],strict=True):
                    expected = dict(target=choice["target"],misses=choice["misses"])
                    if choice["misses"]:
                        expected.update({k:choice[k] for k in ("wins","gains","latest","limit","map","required")})
                        expected["start"] = labels[0]
                    require(expected==display,"Different checks, order, hours or mapped distances")
                results.append(dict(index=i,origin=a,start=start,first=first,days=n,kind=kind,ranked=ranked))
    require(not actual and len(seen)==12*32,"Unmatched starts")
    return results


def original(rows):
    """Reproduce the preceding stay experiment over its exact earlier panel."""
    sample = [r for r in rows if r["days"]==5 and r["index"]<27]
    lead = [r["ranked"][0] for r in sample if r["kind"]=="stay"]
    first = Counter(a["misses"][0] for a in lead)
    enough = Counter(a["misses"][0] for a in lead if a["gains"][3]>=5)
    with (SUMMARY/"stay.csv").open(encoding="utf8") as f:
        ref, = [r for r in csv.DictReader(f) if r["period"]=="all" and r["radius"]=="100"]
    counts = dict(starts=len(sample),**Counter(r["kind"] for r in sample),
                  **{k.replace("-","_"):first[k] for k in REASONS},
                  five_after_noon=sum(enough.values()),
                  only_consistency=sum(a["misses"]==["consistency"] for a in lead),
                  two_wins_only=sum(a["misses"]==["consistency"] and a["wins"]==2 for a in lead))
    require(dict(period="all",radius="100",**{k:str(v) for k,v in counts.items()})==ref,
            "Earlier five-day stays changed")
    with (SUMMARY/"stay_reasons.csv").open(encoding="utf8") as f:
        ref = {r["reason"]:(int(r["stays"]),int(r["five_after_noon"]))
               for r in csv.DictReader(f) if r["radius"]=="100"}
    require(ref=={k:(first[k],enough[k]) for k in REASONS},"Earlier reasons changed")


def choose(row,rule,hour):
    """Only stays may change. Keep the initial order through the setup comparison."""
    if row["kind"]!="stay":
        return None
    for j,a in enumerate(row["ranked"]):
        if len(a["misses"])!=1 or rule!="any" and a["misses"]!=[rule]:
            continue
        if hour is None or a["gains"][hour-9]>=row["days"]:
            return j,a
    return None


def summarize(sample,n,first):
    stays = [r for r in sample if r["kind"]=="stay"]
    lead = [r["ranked"][0] for r in stays]
    require(stays,"No comparable stays")
    scores,changes = [],[]
    key = dict(first=first,days=n)
    for rule in (*REASONS,"any"):
        candidates = [(r,choose(r,rule,None)) for r in stays]
        if rule!="any":
            scores.append(dict(**key,rule=rule,stays=len(stays),
                               shown=sum(a["misses"][0]==rule for a in lead),
                               failed=sum(rule in a["misses"] for a in lead),
                               alone=sum(a["misses"]==[rule] for a in lead),
                               anywhere=sum(v is not None for r,v in candidates)))
        previous = len(stays)
        for hour in SETUPS:
            trips = [(r,*v) for r,_ in candidates if (v:=choose(r,rule,hour)) is not None]
            require(len(trips)<=previous,"More starts despite later setup")
            previous = len(trips)
            dates = {r["start"] for r in stays}
            rates = [(sum(r["start"]!=d for r,j,a in trips)/sum(r["start"]!=d for r in stays))
                     for d in dates if any(r["start"]!=d for r in stays)]
            maps = Counter(a["map"] for r,j,a in trips)
            require(sum(maps[k] for k in MAPS)==len(trips),"Missed a map comparison")
            below = sum(a["floor"] for r,j,a in trips)
            require(below<=maps["direct"],"Distance allowance below the floor")
            changes.append(dict(**key,rule=rule,setup=hour,stays=len(stays),changed=len(trips),
                                lower_rank=sum(j>0 for r,j,a in trips),
                                routes=len({(r["origin"],a["target"]) for r,j,a in trips}),
                                cells=len({a["cells"] for r,j,a in trips}),
                                starts=len({r["start"] for r,j,a in trips}),
                                issues=len({r["index"] for r,j,a in trips}),
                                **{k:maps[k] for k in MAPS},below_floor=below,
                                distance_only=maps["direct"]-below,
                                omit_low=min(rates,default=""),omit_high=max(rates,default="")))
    require(sum(r["shown"] for r in scores)==len(lead),"Unexplained stay")
    ties = [a for a in lead if n==4 and a["wins"]==2]
    solo = [a for a in ties if a["misses"]==["consistency"]]
    groups = []
    for hour in SETUPS:
        qualify = lambda a:a["gains"][hour-9]>=n
        changes_at = [x for x in changes if x["setup"]==hour]
        individual,combined = changes_at[:-1],changes_at[-1]
        hit = sum(qualify(a) and len(a["misses"])==1 for a in lead)
        require(hit==combined["changed"]-combined["lower_rank"] and
                hit<=combined["changed"]<=sum(x["changed"] for x in individual),"Invalid union")
        groups.append(dict(**key,setup=hour,searches=len(sample),
                           watch=sum(r["kind"]=="watch" for r in sample),
                           move=sum(r["kind"]=="move" for r in sample),stay=len(stays),
                           positive=sum(a["gains"][hour-9]>0 for a in lead),
                           enough=sum(map(qualify,lead)),single=sum(x["alone"] for x in scores),
                           lead_after=hit,any_after=combined["changed"],
                           multiple_rules=sum(x["changed"] for x in individual)-combined["changed"],
                           tie=len(ties),tie_other=len(ties)-len(solo),
                           tie_setup=sum(not qualify(a) for a in solo),tie_clear=sum(map(qualify,solo))))
    return groups,scores,changes


def run():
    rows = prepare()
    original(rows)
    tables = dict(stay_time=[],stay_checks=[],stay_changes=[])
    for n,first in [*((n,0) for n in LENGTHS),(4,1)]:
        sample = [r for r in rows if r["days"]==n and (not first or r["first"])]
        groups = summarize(sample,n,first)
        for data,chunk in zip(tables.values(),groups,strict=True):
            data.extend(chunk)
    return tables


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    for name,rows in run().items():
        path = SUMMARY/(name+".csv")
        content = table(rows)
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==content,"Results changed")
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as stream:
                stream.write(content)
        print(table([r for r in rows if r["days"]==4 and r["first"]==0 and r.get("setup",12)==12]),end="")
