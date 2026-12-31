"""Check whether later station downloads filled the earlier reference gap."""
import argparse
from collections import defaultdict
from contextlib import closing
import csv
from datetime import datetime, timedelta
from io import StringIO
import json
import sqlite3

from collect import require, stamp
import drive_stations as study
from drive_stations import HERE, DAY, HOUR, collect, digest, meter, save, table

ROOT = study.ROOT.parent/"station-delay-v1"
DESIGN = "45418bd8a8401314b3b9f6695fa6a5f5fbc78a32ea3b7ac858c76f1cc89fadfd"
ORIGINAL = "f9f0d0b44d438af6e04e54a3e89867af29786083e7e4d049fc9c39d551dbac3f"
FILES = "6d69158d5804bd223ea87ea0e66d1014685778610ae043492eb50f8971e03c58"
EVENTS = "2a2f06ee5e0abf26e7577f2ec2b2185ebdecf00d44723adcbb08e566946ee954"
CUTOFFS = [datetime(2026,12,d) for d in (21,22,24,27,31)]+[study.CHECKED]
FIRST = datetime(2026,12,17)
TABLES = ("availability","downloads")


def references():
    original = study.road.wind.sw.original(study.ROOT,ORIGINAL)
    groups = {}
    for r in original["rows"]:
        if "single" not in r:
            continue
        s = r["single"]
        label = "same" if s["aligned"] else "different"
        require(s["side"]==1,"Changed single reference")
        ref = s["station"],s["daily"]
        require(groups.setdefault(label,ref)==ref,"Multiple stations or calendars")
    require(set(groups)=={"same","different"} and len({r[0] for r in groups.values()})==2,
            "Changed reference group")
    return groups


def select_reports(raw,station,meta,wanted):
    """Read only the timestamp to select rows. Validate the source header even on an empty match."""
    require(wanted and min(wanted)>=meter.START and max(wanted)+HOUR<=meter.CUTOFF,
            "Hours outside the historical study")
    rows = csv.reader(StringIO(raw.decode("utf-8-sig")))
    stream = StringIO()
    out = csv.writer(stream)
    for i,row in enumerate(rows):
        if i<10 or row and datetime.fromisoformat(row[1]).replace(
                minute=0,second=0,microsecond=0) in wanted:
            out.writerow(row)
    yield from collect.parse_sivea(stream.getvalue().encode(),station,meta)


def history(db,panel,k,files,wanted):
    by_hour = defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    coverage = {}
    for key,url,received,fingerprint,info in files:
        if key.split("/")[1]!=k:
            continue
        fetched = datetime.fromisoformat(received)
        day = datetime.fromisoformat(key.split("/")[2])
        require(day<=fetched<CUTOFFS[-1] and
                url in {collect.observation_url(k,panel,day,0,mode) for mode in (True,False)},
                "Unexpected station request")
        raw = meter.screen.payload(db,key,fingerprint)
        seen = set()
        for _,utc,speed,direction,gust in select_reports(raw,k,panel[k],wanted):
            t = datetime.fromisoformat(utc)
            hour = t.replace(minute=0,second=0,microsecond=0)
            require(hour in wanted,"Unexpected report time")
            seen.add(t)
            by_hour[hour][t.minute][t].append((fetched,(speed,direction,gust)))
        coverage[key] = (fetched,seen)
    return by_hour,coverage


def assess(opportunities,records,cutoff):
    rows = []
    for hour in opportunities:
        minutes = {}
        for m,events in records.get(hour,{}).items():
            versions = defaultdict(lambda:defaultdict(set))
            for when,copies in events.items():
                for fetched,values in copies:
                    if fetched<cutoff:
                        versions[when][fetched].add(values)
            if versions:
                minutes[m] = meter.flag(versions,hour+timedelta(minutes=m))
        minute,reason = meter.nearest(minutes,meter.PRESET["SMN"])
        if not minutes:
            reason = "absent"
        rows.append(dict(hour=hour,reported=len(minutes),minute=minute,reason=reason))
    return rows


def daily(rows):
    require(len(rows)%8==0,"Incomplete daytime windows")
    return [sum(x["minute"] is not None for x in rows[j:j+8]) for j in range(0,len(rows),8)]


def summary(label,cutoff,rows,original):
    pairs = list(zip(original,rows,strict=True))
    require(all(a["hour"]==b["hour"] for a,b in pairs),"Unmatched hours")
    days = daily(rows)
    return dict(reference=label,before_utc=stamp(cutoff)+"Z",hours=len(rows),
                minutes=sum(x["reported"] for x in rows),
                **{k:sum(x["reason"]==k for x in rows) for k in ("absent",*meter.REASONS)},
                gained=sum(a["minute"] is None and b["minute"] is not None for a,b in pairs),
                lost=sum(a["minute"] is not None and b["minute"] is None for a,b in pairs),
                shifted=sum(None not in (a["minute"],b["minute"]) and a["minute"]!=b["minute"] for a,b in pairs),
                days=len(days),matched_days=sum(n>0 for n in days),six_daily=sum(n>=6 for n in days),
                blocks=len(days)//5,
                passed=sum(min(days[i-5:i])>=6 for i in range(5,len(days)+1,5)))


def receipts(label,events,coverage,focus):
    for i in range(5):
        day = FIRST+i*DAY
        calls = [(datetime.fromisoformat(t),key,state) for t,key,state in events if day<=datetime.fromisoformat(t)<day+DAY]
        require(all(state in ("ok","error") for _,_,state in calls),"Review station events")
        successes = [key for t,key,state in calls if state=="ok"]
        require(all(coverage[key][0]<=t for t,key,state in calls if state=="ok"),"Late receipt")
        require(sorted(successes)==sorted(k for k,(t,_) in coverage.items() if day<=t<day+DAY),
                "Successful request mismatch")
        hours = {t.replace(minute=0,second=0,microsecond=0) for key in successes for t in coverage[key][1]}
        yield dict(reference=label,date_utc=day.date().isoformat(),successes=len(successes),
                   errors=len(calls)-len(successes),target_hours=len(hours&focus),
                   other_hours=len(hours-focus))


def run():
    require(digest((HERE/"station_delay_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed station delay design")
    groups = references()
    keys = sorted(k for k,_ in groups.values())
    availability,downloads = [],[]
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        panel = collect.roster(db)
        require(meter.digest(panel)==meter.screen.ROSTER and not set(keys)&set(collect.holds(db))
                and all(k in collect.CORE and panel[k]["agency"]=="SMN" for k in keys),"Verify references")
        files = [r for r in db.execute("""SELECT key,url,fetched_utc,sha256,info FROM raw
                 WHERE key LIKE 'obs/%' AND fetched_utc<? ORDER BY key""",(stamp(CUTOFFS[-1]),))
                 if r[0].split("/")[1] in keys]
        events = sorted(row for k in keys for row in db.execute("""SELECT at_utc,source_key,outcome
                       FROM events WHERE source_key GLOB ? AND at_utc>=? AND at_utc<?""",
                       ("obs/"+k+"/*",stamp(FIRST),stamp(FIRST+5*DAY))))
        require(meter.digest(files)==FILES and meter.digest(events)==EVENTS,"Changed receipt list")
        clock = list(meter.targets(panel,meter.networks(panel)))
        meter.check_clock(clock)
        for label in ("same","different"):
            k,baseline = groups[label]
            hours = [t["utc"] for t in clock if t["station"]==k]
            require(len(hours)==120 and all(FIRST<=t<FIRST+4*DAY for t in hours[-24:]),"Wrong dates")
            records,coverage = history(db,panel,k,files,set(hours))
            original = assess(hours,records,CUTOFFS[0])
            require(daily(original)==baseline,"Original report coverage changed")
            downloads.extend(receipts(label,[e for e in events if e[1].split("/")[1]==k],coverage,set(hours[-24:])))
            for cutoff in CUTOFFS:
                rows = assess(hours,records,cutoff)
                availability.append(summary(label,cutoff,rows,original))
                if label=="same":
                    availability.append(summary("gap",cutoff,rows[-24:],original[-24:]))
                    availability.append(summary("other_days",cutoff,rows[:-24],original[:-24]))
    code = ("station_delay.py","drive_stations.py","collect.py","station_screen.py","meter_networks.py",
            "prospective.py","paired_errors.py","wind.js")
    return dict(design=DESIGN,original=ORIGINAL,files=FILES,events=EVENTS,
                code={f:meter.sha(HERE/f) for f in code},availability=availability,downloads=downloads)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = run()
    outputs = {HERE/"summary"/("station_delay_"+k+".csv"):table(result[k]) for k in TABLES}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,result)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
    print(table([r for r in result["availability"] if r["reference"]=="gap"]),end="")
    print(table(result["downloads"]),end="")


if __name__=="__main__":
    main()
