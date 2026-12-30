"""Compare original and updated two-hour start times, without changing travel plans."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlencode

import acquire
import collect
from collect import require, stamp
from evaluate import KMH
import local_hours as lh
import prospective
import two_hours as two

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent/"data"/"experiments"/"start-update-v1"
DESIGN = "38128ffdcbbfd45ad6ace10af83b1442463c044861ca6885860496700e1dacf2"
ARCHIVE = "62952e643177eb4cd1382ea2c1a704373261a6508ef7912e676c9c7cfd8af7ba"
HISTORY = "e66b6bd15a9da6f7f7e28f5c67d61e700d38ed209f8492d904312a28f67f7062"
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
DATES = tuple(init+d*DAY for init in two.TEST for d in range(1,6))
LOCK = datetime(2026,12,21)
LIVE = tuple(datetime(2026,12,15)+i*DAY for i in range(5))
SECTORS = prospective.SECTORS
METHODS = ("keep","replan","retain")
PREDICTIONS = "2c9d21fe014f5f63d785210fa4d05dfcfb45b18268552f828b3128dff9b27630"


def check_design():
    require(sha256((HERE/"start_update_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Start time protocol changed")


def request(xy,init):
    require(init in DATES and init+7*DAY<LOCK and prospective.digest(xy)==prospective.STATIONS,
            "Outside the development panel")
    order = sorted(SECTORS)
    params = dict(latitude=",".join(str(xy[k][0]) for k in order),
                  longitude=",".join(str(xy[k][1]) for k in order),
                  hourly="wind_speed_10m,wind_direction_10m",models="ecmwf_ifs",
                  run=init.strftime("%Y-%m-%dT%H:00"),forecast_hours=168,
                  cell_selection="land",wind_speed_unit="kmh",timezone="GMT")
    return init.strftime("ifs_%Y%m%d_00.json"),acquire.RUNS+"?"+urlencode(params)


def acquire_updates():
    check_design()
    xy,_,_,_ = lh.sources()
    ROOT.mkdir(parents=True,exist_ok=True)
    lock = ROOT/"design.json"
    if not lock.exists():
        with lock.open("x",encoding="utf8") as f:
            json.dump(dict(design=DESIGN,recorded=datetime.now(timezone.utc).isoformat()),f)
    require(json.loads(lock.read_bytes())["design"]==DESIGN,"Different local design")
    for init in DATES:
        data = acquire.capture(ROOT,*request(xy,init))
        lh.validate(json.loads(data),init,sorted(SECTORS))
    print("Checked",len(DATES),"historical runs")


def receipt_index(db):
    keys = ["ifs/"+stamp(d+h*HOUR) for d in (LIVE[0]-DAY,*LIVE) for h in (0,12)]
    keys += [f"obs/{s}/{(LIVE[0]+d*DAY).date()}" for s in sorted(SECTORS) for d in range(-1,6)]
    index = {}
    for key in keys:
        row = db.execute("SELECT fetched_utc,sha256,url FROM raw WHERE key=? AND fetched_utc<?",
                         (key,stamp(LOCK))).fetchone()
        require(row is not None,"Missing pre-winter receipt")
        index[key] = dict(fetched=row[0],sha256=row[1],url=row[2])
    return index


def read_body(db,index,key):
    packed, = db.execute("SELECT compressed FROM raw WHERE key=?",(key,)).fetchone()
    raw = gzip.decompress(packed)
    require(sha256(raw).hexdigest()==index[key]["sha256"],"Archived payload changed")
    return raw


def load_updates(xy):
    design = json.loads((ROOT/"design.json").read_bytes())
    receipts = [json.loads(line) for line in (ROOT/"manifest.jsonl").read_text().splitlines()]
    require(design["design"]==DESIGN and len(receipts)==len(DATES) and
            two.digest([design,receipts])==HISTORY,"Historical receipt list changed")
    result = {}
    for init in DATES:
        name,url = request(xy,init)
        receipt, = (r for r in receipts if r["file"]==name)
        raw = (ROOT/name).read_bytes()
        require(receipt["url"]==url and len(raw)==receipt["bytes"] and
                lh.timestamp(design["recorded"])<=lh.timestamp(receipt["fetched_utc"]) and
                receipt["sha256"]==sha256(raw).hexdigest(),"Changed day-of forecast")
        grids = lh.validate(json.loads(raw),init,sorted(SECTORS))
        result[init] = {k:g["wind_speed_10m"] for k,g in grids.items()}
    return result,[design,receipts]


def archived_runs(db,index,panel):
    runs = {}
    for key,info in index.items():
        if not key.startswith("ifs/"):
            continue
        t = datetime.fromisoformat(key[4:])
        require(info["url"]==collect.forecast_url(t,panel),"Station request changed")
        raw = read_body(db,index,key)
        source = collect.parse_run(raw,t,panel)
        saved = db.execute("""SELECT init_utc,station,lead_h,valid_utc,cell_lat,cell_lon,speed_kmh,from_deg,gust_kmh
                               FROM forecast WHERE source_key=? ORDER BY station,lead_h""",(key,))
        require(sorted(source)==list(saved),"Stored forecast differs from source")
        cells = {}
        series = {k:[] for k in SECTORS}
        for init,k,h,valid,lat,lon,v,_,_ in source:
            if k in SECTORS:
                cells[k] = lat,lon
                require(len(series[k])==h and valid==stamp(t+h*HOUR),"Shifted lead")
                series[k].append(v)
        require(prospective.digest(cells)==prospective.CELLS,"Unexpected grid point")
        runs[t] = (datetime.fromisoformat(info["fetched"]),series)
    return runs


def available(runs,check):
    return max((t for t,(f,_) in runs.items() if t+6*HOUR<=f<check<t+24*HOUR),default=None)


def speeds(series,init,start):
    offset = (start-init)//HOUR
    require(init+offset*HOUR==start and 0<=offset<=len(series)-8,"Missing target hours")
    return [v/KMH for v in series[offset:offset+8]]


def dates(d,k):
    require(d in DATES+LIVE and k in SECTORS,"Unlisted station day")
    # All dates are in standard time. Cross-check with the atlas clock in the audit.
    local = d+(8 if SECTORS[k]=="north" else 7)*HOUR
    return local-5*HOUR,local+8*HOUR,local+9*HOUR


def starts(values,setup):
    require(len(values)==8 and setup in (9,12),"Invalid timing inputs")
    return [h for h in range(setup,16) if max(values[h-9:h-7])<=lh.LIMIT]


def pick(options):
    def length(h):
        end = h
        while end in options:
            end += 1
        return end-h
    return max(sorted(options),key=length,default=None)


def choices(old,new,setup):
    a,b = starts(old,setup),starts(new,setup)
    first,latest = pick(a),pick(b)
    return dict(before=a,after=b,keep=first,replan=latest,retain=first if first in b else latest)


def predictions(test,updates,runs):
    rows = []
    for group in two.days(test,two.TEST):
        a = group[0]
        t,k,d = a["init"],a["station"],a["init"]+a["day"]*DAY
        first = dates(d,k)[2]
        require(a["valid"]==first,"Original clock changed")
        original = [r["speed"] for r in group]
        latest = speeds(updates[d][k],d,first)
        period = "extension" if t in lh.EXTENSION else "development"
        rows.append(dict(period=period,issue=t.date().isoformat(),date=d.date().isoformat(),station=k,
                         sector=SECTORS[k],first=first,old_init=t,new_init=d,availability="updated",
                         old=original,new=latest))
    for d in LIVE:
        for k in SECTORS:
            plan,check,first = dates(d,k)
            before,after = (available(runs,c) for c in (plan,check))
            status = ("neither" if after is None and before is None else "no_evening" if before is None
                      else "no_morning" if after is None else "same" if before==after else "updated")
            def values(t):
                return speeds(runs[t][1][k],t,first) if t is not None else None
            rows.append(dict(period="receipt",issue=d.date().isoformat(),date=d.date().isoformat(),station=k,
                             sector=SECTORS[k],first=first,plan=plan,check=check,old_init=before,new_init=after,
                             old=values(before),new=values(after),availability=status))
    for row in rows:
        if row["availability"]=="updated":
            require(row["old_init"]<row["new_init"]<row["first"],"Invalid forecast sequence")
            row["choices"] = {str(h):choices(row["old"],row["new"],h) for h in (9,12)}
    require(len(rows)==len({(r["date"],r["station"]) for r in rows})==180,"Missing station date")
    return rows


def resolve(entries):
    """Each receipt carries all reports at that scheduled minute."""
    if not entries:
        return None
    latest = max(t for t,_ in entries)
    if any(len(values)!=1 for t,values in entries if t==latest):
        return None
    seen = {v for t,values in entries if t==latest for v in values}
    if len(seen)!=1 or None in seen:
        return None
    return int(seen.pop()/KMH<=lh.LIMIT)


def recent_reports(db,index,panel,rows):
    targets = defaultdict(set)
    for r in rows:
        if r["period"]=="receipt" and "choices" in r:
            targets[r["station"]].update(r["first"]+timedelta(minutes=h*10) for h in range(48))
    return scheduled_reports(db,index,panel,targets)


def scheduled_reports(db,index,panel,targets):
    """Resolve the requested pre-winter minutes from the pinned December receipts."""
    values = {}
    for k,times in targets.items():
        require(k in SECTORS and k not in collect.holds(db) and max(times)<LOCK,"Excluded station or date")
        seen = defaultdict(list)
        early = set()
        for key,info in index.items():
            if not key.startswith("obs/"+k+"/"):
                continue
            received = datetime.fromisoformat(info["fetched"])
            require(received<LOCK and info["url"] in {collect.observation_url(k,panel,received,0,f) for f in (True,False)},
                    "Unexpected observation source")
            group = defaultdict(list)
            for _,text,v,_,_ in collect.parse_sivea(read_body(db,index,key),k,panel[k]):
                t = datetime.fromisoformat(text)
                minute = t.replace(second=0)
                if minute in times:
                    if t>received:
                        early.add(minute)
                    group[minute].append(v)
            for minute,speeds_ in group.items():
                seen[minute].append((received,speeds_))
        for minute in times:
            values[k,minute] = None if minute in early else resolve(seen[minute])
    return values


def match(rows,historical,live):
    for row in rows:
        if "choices" not in row:
            continue
        k,t = row["station"],row["first"]
        if row["period"]=="receipt":
            samples = [live[k,t+timedelta(minutes=i*10)] for i in range(48)]
        else:
            samples = [v for i in range(8) for v in historical[k,t+i*HOUR]]
        require(len(samples)==48,"Incomplete schedule")
        labels = [two.event(samples[h:h+12]) for h in range(0,42,6)]
        yield dict(**row,samples=samples,labels=labels)


def assess(group,setup,method):
    counter = dict.fromkeys(("complete","old_errors","new_errors","offered","met","failed","unknown",
                             "same","neither","shifted","helped","hurt","tied","uncertain",
                             "added","added_good","added_bad","added_unknown",
                             "withdrawn","lost_good","avoided_bad","lost_unknown",
                             "failed_with_option","rescued","gain_low","gain_high"),0)
    for row in group:
        c,labels = row["choices"][str(setup)],row["labels"]
        for start in range(setup,16):
            i = start-9
            if None not in row["samples"][i*6:i*6+12]:
                counter["complete"] += 1
                counter["old_errors"] += (start in c["before"])!=labels[i]
                counter["new_errors"] += (start in c["after"])!=labels[i]
        before,after = c["keep"],c[method]
        if before is None and after is None:
            counter["neither"] += 1
            continue
        a = 0 if before is None else labels[before-9]
        b = 0 if after is None else labels[after-9]
        if after is not None:
            counter["offered"] += 1
            counter[{1:"met",0:"failed",None:"unknown"}[b]] += 1
        if before is not None and a==0 and 1 in labels[setup-9:]:
            counter["failed_with_option"] += 1
            counter["rescued"] += b==1
        if before==after:
            counter["same"] += 1
            continue
        counter["gain_low"] += int(b==1)-int(a!=0)
        counter["gain_high"] += int(b!=0)-int(a==1)
        if before is None:
            counter["added"] += 1
            counter[{1:"added_good",0:"added_bad",None:"added_unknown"}[b]] += 1
        elif after is None:
            counter["withdrawn"] += 1
            counter[{1:"lost_good",0:"avoided_bad",None:"lost_unknown"}[a]] += 1
        else:
            counter["shifted"] += 1
            key = ("uncertain" if None in (a,b) else "tied" if a==b else "helped" if b else "hurt")
            counter[key] += 1
    return counter


def summarize(rows,scored):
    result = []
    for period in ("extension","development","receipt"):
        days = [r for r in rows if r["period"]==period]
        for issue in ["all",*sorted({r["issue"] for r in days})]:
            for sector in ("all","north","south"):
                def accept(r):
                    return (r["period"]==period and (sector=="all" or r["sector"]==sector) and
                            (issue=="all" or r["issue"]==issue))
                eligible = [r for r in days if accept(r)]
                group = [r for r in scored if accept(r)]
                availability = {key:sum(r["availability"]==key for r in eligible) for key in
                                ("no_evening","no_morning","neither","same","updated")}
                require(availability["updated"]==len(group) and sum(availability.values())==len(eligible),
                        "Unmatched receipt accounting")
                for setup in (9,12):
                    for method in METHODS:
                        result.append(dict(period=period,issue=issue,sector=sector,setup=setup,method=method,
                            days=len(eligible),missing_evening=availability["no_evening"],
                            missing_morning=availability["no_morning"],missing_both=availability["neither"],
                            same_run=availability["same"],paired=len(group),**assess(group,setup,method)))
    return result


def run():
    check_design()
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        index = receipt_index(db)
        require(two.digest(index)==ARCHIVE,"Changed December receipt index")
        panel = collect.roster(db)
        updates,history = load_updates(prospective.locations(db))
        runs = archived_runs(db,index,panel)
        test,_,_,_,receipts,manifest,clock = lh.prepare()
        require(two.projection(test,"station init day hour valid speed angle sector x")==two.PREDICTORS,
                "Original forecasts changed")
        rows = predictions(test,updates,runs)
        require(two.digest(rows)==PREDICTIONS,"Changed choices before matching")
        scored = list(match(rows,two.readings(test,receipts),recent_reports(db,index,panel,rows)))
        require(two.digest(rows)==PREDICTIONS,"Choices changed while matching observations")
    results = summarize(rows,scored)
    sources = ("start_update.py","two_hours.py","local_hours.py","acquire.py","collect.py","prospective.py",
               "sampling.py","evaluate.py","wind.js","paired_errors.py")
    return dict(design=DESIGN,inputs=index,historical=history,receipts=receipts,extension=manifest,node_tz=clock,
                prediction_digest=PREDICTIONS,hashes={n:lh.sha(HERE/n) for n in sources},
                predictions=json.loads(json.dumps(rows,default=two.encode)),
                decisions=json.loads(json.dumps(scored,default=two.encode)),results=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="Resume historical retrieval only")
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    if args.fetch:
        require(not args.verify and not args.save,"Keep downloads separate from scoring")
        acquire_updates()
        return
    report = run()
    result = lh.table(report["results"])
    path = HERE/"summary"/"start_update.csv"
    if args.verify or (args.save and path.exists()):
        require(path.read_text(encoding="utf8")==result,"Summary changed")
    if args.save:
        if not path.exists():
            with path.open("x",encoding="utf8",newline="") as out:
                out.write(result)
        print("Private report",lh.stability.save(ROOT,report).name)
    print(lh.table([r for r in report["results"] if r["issue"]==r["sector"]=="all"]),end="")


if __name__=="__main__":
    main()
