"""Late morning issues, for offline research only. Never assign an earlier receipt."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
import subprocess

from camp_history import read_late
from collect import require
import daybreak
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, offset, stamp
from stability import save
import stay

ROOT = daybreak.ROOT.parent/"reconnect-v1"
PLAN = "c453d25085c6e5e9dd7bd5983e7997255faf120757553a21f2becdcca81c459c"
MORNINGS = "c8cd1c36c6a831d6fa88519acaa4fa36c328ddbc65120b52a76f20f28554f391"
RECEIPTS = "f797aa9cab93ffdb86e40194866507d26d4d89696eb2cdd109cc859923024f5a"


def eligible(now):
    t = now-6*HOUR
    return t.replace(hour=12*(t.hour//12),minute=0,second=0,microsecond=0)


def later(source,init):
    run = next((r for r in source["runs"] if r and stamp(r["init"])==init),None)
    if run:
        return "original",run["data"],[dict(fetched=run["fetched"])]
    record = read_late(stay.sites.ROOT,source["sites"],init)
    if record:
        return "recovered",record["grids"],record["receipts"]
    return "missing",None,[]


def measure(case,first,now,pair,original,update):
    source,grids,receipts = update
    init = eligible(now)
    row = {k:case[k] for k in ("radius","index","origin","target","now","date")}
    row.update(source=source,issue=init.isoformat()+"Z")
    if grids is None:
        return dict(row,status="missing")
    fetched = stamp(receipts[-1]["fetched"])
    require(init==first and fetched>now and (fetched>=init+24*HOUR)==(source=="recovered"),
            "Expected a later receipt for this morning")
    require(stamp(original["fetched"])<first+min(map(offset,pair)) and
            now==first+8*HOUR+offset(pair[0]),"Original choice or opening clock changed")
    row["received"] = receipts[-1]["fetched"]
    row["before_cutoff"] = fetched<=first+min(map(offset,pair))+9*HOUR
    row["edge"] = now==first+min(map(offset,pair))+9*HOUR
    row["points"] = tuple((s["state"],stay.point(original,s["id"])) for s in pair)
    ids = case["origin"],case["target"]
    require(tuple(s["id"] for s in pair)==ids,"Wrong trip")
    if any(k not in grids or (grids[k]["lat"],grids[k]["lon"])!=cell or
           any(len(grids[k][f])!=216 for f in ("speed","gust","direction"))
           for k,(_,cell) in zip(ids,row["points"],strict=True)):
        return dict(row,status="incompatible")
    # This is a score calculation on the grids. The late records are never
    # loaded as live forecasts or sent to a plan store.
    def scores(site):
        g = grids[site["id"]]
        lead = offset(site)//HOUR
        return [daybreak.hourly(g["speed"][i],g["gust"][i],5,15) for i in range(lead,lead+120)]
    a,b = pair
    prior = daybreak.hours(original,b,first)
    home,away = scores(a),scores(b)
    local = (now-first-offset(b))//HOUR
    if daybreak.warning(prior,away,local):
        return dict(row,status="warning")
    km = daybreak.distance((a["lat"],a["lon"]),(b["lat"],b["lon"]))
    baseline,_ = daybreak.calculate(daybreak.hours(original,a,first),prior,km)
    net,check = daybreak.calculate(home,away,km)
    return dict(row,status="scored",original=baseline,net=net,misses=check["misses"])


def summarize(rows):
    c = Counter(r["status"] for r in rows)
    paths,windows,issues = set(),set(),set()
    early,short = set(),set()
    for r in rows:
        if r["status"] not in ("warning","scored"):
            continue
        paths.add((r["origin"],r["target"]))
        issues.add(r["issue"])
        window = r["points"],r["issue"],r["date"]
        windows.add(window)
        if r["before_cutoff"]:
            early.add(window)
        c["at_cutoff"] += r["edge"]
        c["received_by_nine"] += r["before_cutoff"]
        if r["status"]=="warning":
            continue
        a,b = r["original"],r["net"]
        c["initial_five"] += a>=5
        c["kept_five"] += a>=5 and b>=5
        c["lost_five"] += a>=5 and b<5
        c["turned_negative"] += a>=0 and b<0
        c["five"] += b>=5
        c["daytime_pass"] += not r["misses"]
        c["both"] += b>=5 and not r["misses"]
        if r["misses"] or b<5:
            short.add(window)
        c.update(r["misses"])
    fields = ("missing","incompatible","warning","scored","at_cutoff","received_by_nine",
              "initial_five","kept_five","lost_five","turned_negative","five","daytime_pass","both")
    require(sum(c[k] for k in fields[:4])==len(rows) and
            c["initial_five"]==c["kept_five"]+c["lost_five"],"Unbalanced late checks")
    return dict(expired=len(rows),routes=len(paths),updates=len(issues),windows=len(windows),
                received_windows=len(early),shortfall_windows=len(short),
                **{k.replace("-","_"):c[k] for k in (*fields,*daybreak.REASONS)})


def run():
    require(digest((HERE/"reconnect_design.md").read_text(encoding="utf8").encode())==PLAN,"Changed design")
    frozen = daybreak.run()
    require(digest(json.dumps(frozen["cases"],sort_keys=True).encode())==MORNINGS and
            table(frozen["summary"])==(HERE/"summary/daybreak.csv").read_text(encoding="utf8"),
            "Earlier morning replay changed")
    source,files = stay.inputs()
    require(files==frozen["files"],"Source files changed")
    pool = {s["id"]:s for s in source["sites"]}
    updates,rows = {},[]
    for case in frozen["cases"]:
        if case["status"]!="expired":
            continue
        now = daybreak.EPOCH+timedelta(milliseconds=case["now"])
        init = eligible(now)
        if init not in updates:
            updates[init] = later(source,init)
        pair = pool[case["origin"]],pool[case["target"]]
        first = datetime.strptime(case["date"],"%b %d, %Y")
        rows.append(measure(case,first,now,pair,source["runs"][case["index"]],updates[init]))
    receipts = {t.isoformat()+"Z":v[2] for t,v in updates.items()}
    require(digest(json.dumps(receipts,sort_keys=True).encode())==RECEIPTS,"Changed morning receipts")
    new = {t.isoformat()+"Z":v[1] for t,v in updates.items() if v[1]}
    req = dict(rows=rows,grids=new,sites=source["sites"],originals=source["runs"])
    subprocess.run(["node","check_reconnect.js","--scores"],cwd=HERE,check=True,timeout=90,
                   input=json.dumps(req).encode())
    summary = []
    for radius in stay.RADII:
        group = [r for r in rows if r["radius"]==radius]
        for key in ("all","original","recovered","missing"):
            subset = group if key=="all" else [r for r in group if r["source"]==key]
            summary.append(dict(radius=radius,source=key,**summarize(subset)))
    code = ("reconnect.py","camp_history.py","check_reconnect.js","browser_weather.js")
    return dict(plan=PLAN,mornings=MORNINGS,files=files,rows=rows,summary=summary,
                receipts=receipts,
                sources={**frozen["sources"],**{k:digest((HERE/k).read_bytes()) for k in code}})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    result = table(report["summary"])
    path = HERE/"summary/reconnect.csv"
    if args.verify or args.save and path.exists():
        require(path.read_text(encoding="utf8")==result,"Late forecast counts changed")
    elif args.save:
        with path.open("x",encoding="utf8",newline="") as stream:
            stream.write(result)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        print("Local record",save(ROOT,report).name)
    print(result,end="")
