"""Replay report delays at actual downloads and at recorded collector checks."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime
import json
import sqlite3

import report_clock as clocks
import station_delay as delay
from station_delay import HERE, HOUR, collect, digest, meter, require, save, stamp, table

ROOT = delay.ROOT.parent/"report-lag-v1"
DESIGN = "ea39b8960863ea1b190c63eb2be969a38ac784e38f680aec52a01e9e559ceba8"
FILES = "f34d3d6015dfc4c83fbfd2e12765aca55a808bbbb3141353df7a96b275459151"
RUNS = "d9fffa82bcf5365567d830eb7cd03b8bbec3170cc4e1cbd76deabbe3ce22d109"
PRIOR = "0d067d39dd8c3037d1e6fa11635f7c980436214fe14b1d75bf05141f3275cec9"
END = meter.CUTOFF
RULES = ("over_6h","no_advance","existing","over_3h","over_12h","over_24h")
TABLES = ("windows","detection")


def inputs(db):
    panel = collect.roster(db)
    core = set(collect.CORE)
    require(meter.digest(panel)==meter.screen.ROSTER and len(core)==6 and
            all(panel[k]["agency"]=="SMN" for k in core) and not core&set(collect.holds(db)),
            "Review station inventory")
    files = [r for r in db.execute("""SELECT key,url,fetched_utc,sha256,info FROM raw
             WHERE key LIKE 'obs/%' AND fetched_utc<? ORDER BY key""",(stamp(END),))
             if r[0].split("/")[1] in core]
    runs = db.execute("""SELECT id,started_utc,finished_utc,outcome,report FROM collection_runs
                       WHERE started_utc<? ORDER BY id""",(stamp(END),)).fetchall()
    require(meter.digest(files)==FILES and meter.digest(runs)==RUNS and len(runs)==30,
            "Changed receipt or run history")
    return panel,files,runs


def window(fetched):
    start = fetched.replace(minute=0,second=0,microsecond=0)+HOUR
    return [start+i*HOUR for i in range(6)]


def follow(fetched,last_receipt,usable):
    slots = window(fetched)
    if last_receipt<slots[-1]+HOUR:
        return "unresolved"
    n = sum(t in usable for t in slots)
    return "empty" if n==0 else "full" if n==6 else "partial"


def usable_hours(events):
    return {valid.replace(minute=0) for valid,versions in events.items()
            if meter.flag(versions,valid)=="usable"}


def packets(db,k,panel,files):
    previous,history,records = {},[],[]
    events = defaultdict(lambda:defaultdict(lambda:defaultdict(set)))
    wanted = {h for _,_,when,_,_ in files for h in window(clocks.timestamp(when))}
    for key,url,when,fingerprint,info in files:
        fetched = clocks.timestamp(when)
        raw = meter.screen.payload(db,key,fingerprint)
        packed, = db.execute("SELECT compressed FROM raw WHERE key=?",(key,)).fetchone()
        # Rebuild the collector's actual health state from its conflict-filtered rows.
        rows,_ = collect.observation_receipt((key,when,url,packed,info),panel,previous,END)
        speeds = {clocks.timestamp(t):v for _,t,v,_,_ in rows}
        require(speeds and max(speeds)<END,"Invalid event range")
        # Use every raw copy for the separate follow-up, including conflicts.
        for _,utc,speed,direction,gust in collect.parse_sivea(raw,k,panel[k]):
            t = clocks.timestamp(utc)
            require(t<END,"Outside historical study")
            if t.replace(minute=0,second=0) in wanted:
                events[t.replace(second=0)][t][fetched].add((speed,direction,gust))
        records.insert(0,(key,when,info))
        result = clocks.inspect_file(records[:2],fetched)
        require(result["state"] in ("within","delayed") and
                result["lag_seconds"]==(fetched-max(speeds)).total_seconds() and
                (not history or history[-1]["fetched"]<fetched),"Check file clock")
        history.append(dict(fetched=fetched,speeds=speeds,clock=result))
    return history,usable_hours(events)


def status(speeds,when):
    good = [t for t,x in speeds.items() if when-48*HOUR<=t<=when and x is not None]
    state = ("no_recent_speed" if not good or max(good)<when-24*HOUR else
             "all_zero" if all(speeds[t]==0 for t in good) else "recent")
    return dict(status=state,last_report=stamp(max(speeds)),speed_samples_48h=len(good))


def replay(k,history,runs):
    """A download superseded before any recorded check has no observed baseline."""
    i,speeds = -1,{}
    checks = []
    for rid,start,end,outcome,body in runs:
        report = json.loads(body)
        when = clocks.timestamp(end)
        require((report["run_id"],report["started_utc"],report["finished_utc"])==(rid,start,end)
                and clocks.timestamp(start)<=when<END and outcome in ("held","ok","incomplete"),
                "Unexpected collection check")
        while i+1<len(history) and history[i+1]["fetched"]<=when:
            i+=1
            speeds.update(history[i]["speeds"])
        require(i>=0,"No receipt at check")
        snapshot = status(speeds,when)
        flagged = snapshot["status"]!="recent"
        require(report["stations"][k]==snapshot and flagged==(k in report["core_flags"]),
                "Reconstructed health differs from the recorded state")
        checks.append(dict(at=when,index=i,existing=flagged,delayed=history[i]["clock"]["state"]=="delayed"))
    return checks


def evidence(k,label,history,usable,checks):
    for i,file in enumerate(history):
        clock = file["clock"]
        first = next((r for r in checks if r["index"]==i),None)
        seconds = clock["lag_seconds"]
        flags = {"over_"+str(n)+"h":seconds>3600*n for n in (3,6,12,24)}
        flags["no_advance"] = None if clock["advance"] is None else clock["advance"]!="later"
        flags["existing"] = first["existing"] if first else None
        require(flags["over_6h"]==(clock["state"]=="delayed"),"Different advisory rule")
        outcome = follow(file["fetched"],history[-1]["fetched"],usable)
        yield dict(station=k,group=label,receipt=stamp(file["fetched"]),seconds=seconds,
                   observed=stamp(first["at"]) if first else None,flags=flags,outcome=outcome)


def count(rows):
    for sample in ("all","same","different","other","without_gap"):
        selected = [r for r in rows if sample=="all" or r["group"]==sample or
                    (sample=="without_gap" and r["group"]!="same")]
        for rule in RULES:
            for flag,name in ((True,"signal"),(False,"quiet"),(None,"unknown")):
                cases = [r for r in selected if r["flags"][rule] is flag]
                yield dict(sample=sample,rule=rule,result=name,downloads=len(cases),
                           stations=len({r["station"] for r in cases}),
                           **{kind:sum(r["outcome"]==kind for r in cases)
                              for kind in ("empty","partial","full","unresolved")},
                           over_six=sum(r["flags"]["over_6h"] for r in cases),
                           existing=sum(r["flags"]["existing"] is True for r in cases))


def detection(checks,rows):
    existing = next(t["at"] for t in checks if t["existing"])
    for rule in RULES:
        flagged = [r for r in rows if r["flags"][rule] and r["observed"]]
        first = min(clocks.timestamp(r["observed"]) for r in flagged)
        file = next(r for r in flagged if clocks.timestamp(r["observed"])==first)
        yield dict(rule=rule,downloads=len(rows),checks=len(checks),lag_seconds=file["seconds"],
                   before=sum(clocks.timestamp(r["observed"])<existing for r in flagged),
                   at_or_after=sum(clocks.timestamp(r["observed"])>=existing for r in flagged),
                   lead_seconds=int((existing-first).total_seconds()))


def run():
    require(digest((HERE/"report_lag_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed report delay design")
    original = delay.study.road.wind.sw.original(delay.ROOT,PRIOR)
    require(original["original"]==delay.ORIGINAL and original["design"]==delay.DESIGN,"Changed prior")
    labels = {k:label for label,(k,_) in delay.references().items()}
    require(labels.keys()<=set(collect.CORE),"Reference outside study")
    rows,detected = [],[]
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        panel,files,runs = inputs(db)
        for k in sorted(collect.CORE):
            station_files = [f for f in files if f[0].split("/")[1]==k]
            require(len(station_files)==7,"Incomplete week")
            history,usable = packets(db,k,panel,station_files)
            checks = replay(k,history,runs)
            label = labels.get(k,"other")
            local = list(evidence(k,label,history,usable,checks))
            if label=="same":
                detected = list(detection(checks,local))
            rows.extend(local)
    scripts = ("report_lag.py","report_clock.py","inspect_archive.py","collect.py","station_delay.py",
               "station_screen.py","meter_networks.py","prospective.py","paired_errors.py")
    return dict(design=DESIGN,prior=PRIOR,files=FILES,runs=RUNS,rows=rows,
                code={f:meter.sha(HERE/f) for f in scripts},windows=list(count(rows)),detection=detected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = run()
    outputs = {HERE/"summary"/("report_lag_"+k+".csv"):table(result[k]) for k in TABLES}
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
    print(table([r for r in result["windows"] if r["sample"]=="all"]),end="")
    print(table(result["detection"]),end="")


if __name__=="__main__":
    main()
