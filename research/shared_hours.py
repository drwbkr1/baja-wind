"""Check when a repeated move gains the same comfortable hours across IFS receipts."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from itertools import combinations
import json
import subprocess

import entrance_pairs as entrances
import road_end_study as roads
from road_end_study import HERE, archive, cards, digest, require, table

DESIGN = "3f42ebe4b1c67e849686c093417d625d2b01b826f54bae80c9998aa3d5c8d59f"
SETUPS = (9,12,15)
GROUPS = ("repeated","other","five")


def sample():
    source,rows,cases = roads.replay()
    pins = source["layers"]["roadEnds"]
    groups = {n:[entrances.classify(r,pins) for r in cases if r["days"]==n] for n in (2,5,7)}
    for report in (roads.summarize(source,rows,cases),entrances.compare(groups)):
        for name,values in report.items():
            require((HERE/"summary"/(name+".csv")).read_text(encoding="utf8")==table(values),
                    "Prior counts changed")
    candidates = groups[2]
    counts = Counter(r["route"] for r in candidates)
    first,second = counts.most_common(2)
    route = first[0]
    choices = {frozenset(c):sum(t["gap"]<=set(c) for t in candidates)
               for c in combinations(set().union(*(r["gap"] for r in candidates)),2)}
    require(first[1]>second[1] and [k for k,n in choices.items() if n==max(choices.values())]==[route],
            "Need a unique route shared by the priority entrances")
    moves = [r for r in rows if r["days"] in (2,5) and r["kind"]=="move"]
    return source,moves,route


def favorable(pair,hour):
    home,away = pair
    stay = {(d,h) for d,row in enumerate(home) for h in row[2]}
    move = {(d,h) for d,row in enumerate(away) for h in row[2] if d or h>=hour}
    return move-stay,stay-move


def view(dates,current,prior,hour):
    a,b = favorable(current,hour)
    x,y = favorable(prior,hour)

    def select(points,i):
        return sorted(h for d,h in points if d==i)

    rows = [dict(date=date,current=dict(added=select(a,i),lost=select(b,i)),
                 previous=dict(added=select(x,i),lost=select(y,i)),same=select(a&x,i))
            for i,date in enumerate(dates)]
    return dict(hour=hour,rows=rows)


def assessment(now,next_pair,hour):
    a,b = favorable(now,hour)
    x,y = favorable(next_pair,hour)
    net = len(a)-len(b)
    per_day = Counter(d for d,h in a)
    needed = len(now[0])
    return dict(added=len(a),lost=len(b),kept=len(a&x),new=len(x-a),gone=len(a-x),
                pass_now=net>=needed,pass_next=len(x)-len(y)>=needed,
                one_day=len(per_day)==1,depends=net>=needed and net-max(per_day.values(),default=0)<needed,
                changed=a!=x,same_net=net==len(x)-len(y))


def follow_state(runs,i,pair,dates):
    if i+1==len(runs):
        return "end"
    nxt = runs[i+1]
    if not nxt:
        return "missing"
    midnight = datetime.combine(dates[0],datetime.min.time())+min(map(archive.offset,pair))
    fetched = archive.stamp(nxt["fetched"])
    if fetched>midnight+9*archive.HOUR:
        return "late"
    if any(roads.weekly.cells(nxt)[s["id"]]!=roads.weekly.cells(runs[i])[s["id"]] for s in pair):
        return "grid"
    if archive.warning(runs[i:i+2],pair,dates,False):
        return "warning"
    return "remaining" if fetched>=midnight else "full"


def verify(source,moves,details,route):
    sites = {s["id"]:s for s in source["sites"]}
    runs = source["runs"]
    out = []
    for move,r in zip(moves,details,strict=True):
        require(all(move[k]==r[k] for k in ("index","origin","target","days","dates")),"Drive changed")
        a,b,i,n = (r[k] for k in ("origin","target","index","days"))
        pair = sites[a],sites[b]
        km = cards.distance(*(tuple(s[k] for k in ("lat","lon")) for s in pair))
        first = (archive.stamp(runs[i]["fetched"])-archive.offset(pair[0])).date()+timedelta(days=1)
        dates = [first+timedelta(days=j) for j in range(n)]
        score = lambda j:[cards.scores(runs[j],s,dates) for s in pair]
        now = score(i)
        require(cards.compare(*now,km)["wind"],"Original comparison failed")
        prior = score(i-1) if i and runs[i-1] else None
        state = follow_state(runs,i,pair,dates)
        require(r["next"]["state"]==state,"Wrong follow-up group")
        after = score(i+1) if state in ("remaining","full") else None
        group = "five" if n==5 else "repeated" if frozenset((a,b))==route else "other"
        record = dict(group=group,index=i,drive=(a,b),days=dates,state=state,preview={},update={},initial={})
        require(("range" in r)==("trials" in r)==bool(prior),"Earlier comparison availability")
        if prior:
            require(r["range"]==dict(early=view(r["dates"],now,prior,9),late=view(r["dates"],now,prior,17)),
                    "Unknown setup differs")
            require(len(r["trials"])==9,"Missing previous setup")
        require(bool(after)==("trials" in r["next"]),"Follow-up availability")
        if after:
            require(len(r["next"]["trials"])==9,"Missing update setup")
        for h in range(9,18):
            base = assessment(now,now,h)
            record["initial"][h] = base
            if prior:
                compare = assessment(now,prior,h)
                both = compare["pass_next"] and cards.compare(*prior,km)["wind"]
                expected = {"pass":both,"view":view(r["dates"],now,prior,h)}
                require(r["trials"][h-9]==(expected if base["pass_now"] else None),"Earlier hours differ")
                record["preview"][h] = dict(**compare,both=both and base["pass_now"])
            if after:
                stats = assessment(now,after,h)
                trial = r["next"]["trials"][h-9]
                (u,v),(x,y) = favorable(now,h),favorable(after,h)
                def cells(gained,lost,j):
                    return [int((j,k) in gained)-int((j,k) in lost) for k in range(9,17)]
                check = [dict(date=date,prior=cells(u,v,j),cells=cells(x,y,j))
                         for j,date in enumerate(r["dates"])]
                full = cards.compare(*after,km)["wind"] and stats["pass_next"] if state=="full" else None
                require(trial=={"hour":h,"net":len(x)-len(y),"pass":full,"kept":len(u&x),"rows":check},
                        "Follow-up hours or full tests differ")
                record["update"][h] = dict(**stats,full=full)
        out.append(record)
    return out


def schedule(rows):
    starts = {r["days"][0] for r in rows}
    dates = {d for r in rows for d in r["days"]}
    directions = Counter(r["drive"] for r in rows)
    status = Counter(r["state"] for r in rows)
    counts = dict(moves=len(rows),issues=len({r["index"] for r in rows}),starts=len(starts),
                  dates=len(dates),blocks=sum(d-timedelta(days=1) not in dates for d in dates),
                  drives=len(directions),routes=len({frozenset(d) for d in directions}),
                  previous=sum(bool(r["preview"]) for r in rows))
    counts.update({k:status[k] for k in ("end","missing","late","grid","warning","full","remaining")})
    require(len(rows)==sum(counts[k] for k in status),"Missing status")
    if counts["routes"]==1:
        counts.update(more=max(directions.values()),reverse=len(rows)-max(directions.values()))
    else:
        counts.update(more="",reverse="")
    return counts


def summarize(rows):
    samples,preview,update = [],[],[]
    for name in GROUPS:
        group = [r for r in rows if r["group"]==name]
        samples.append(dict(group=name,**schedule(group)))
        for h in SETUPS:
            opening = [r["initial"][h] for r in group if r["initial"][h]["pass_now"]]
            prior = [r["preview"][h] for r in group if r["preview"] and r["preview"][h]["pass_now"]]
            both = [v for v in prior if v["both"]]
            preview.append(dict(group=name,setup=h,passes=len(opening),
                       one_day=sum(v["one_day"] for v in opening),depends=sum(v["depends"] for v in opening),
                       prior=len(prior),both=len(both),identical=sum(not v["changed"] for v in both),
                       no_overlap=sum(not v["kept"] for v in both),
                       current_hours=sum(v["added"] for v in both),overlap=sum(v["kept"] for v in both)))
            available = [r["update"][h] for r in group if r["update"]]
            base = [v for v in available if v["pass_now"]]
            passed = [v for v in base if v["pass_next"]]
            update.append(dict(group=name,setup=h,comparable=len(available),passes=len(base),
                       retained=len(passed),changed=sum(v["changed"] for v in passed),
                       same_net_changed=sum(v["same_net"] and v["changed"] for v in passed),
                       full=sum(v["full"] is not None for v in base),
                       full_pass=sum(v["full"] is True for v in base),
                       depends=sum(v["depends"] for v in base),
                       dependent_pass=sum(v["depends"] for v in passed),
                       initial_hours=sum(v["added"] for v in base),kept=sum(v["kept"] for v in base),
                       new=sum(v["new"] for v in base),gone=sum(v["gone"] for v in base)))
    return dict(shared_dates=samples,shared_preview=preview,shared_followup=update)


def run():
    require(digest((HERE/"shared_hours_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed shared hours design")
    source,moves,route = sample()
    payload = dict(sites=source["sites"],runs=source["runs"],
                   cases=[{k:r[k] for k in ("index","origin","target","days")} for r in moves])
    results = subprocess.check_output(["node","check_shared_hours.js","--replay"],cwd=HERE,
                                      input=json.dumps(payload).encode(),timeout=150)
    rows = verify(source,moves,json.loads(results),route)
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
