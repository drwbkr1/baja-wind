"""Offline delayed storage replay. Publish counts only, never check-in records."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
import subprocess

from beach_change import eligible
from checkins import meter_timing, unique_reports, utc, validate
from checkin_coverage import expected, values
from collect import require
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, inputs, stamp

DESIGN = "537b191d1f7f94d90e163f27d65070218365a7b81b3002161875e8a4caf9d80d"
OUTPUT = HERE/"summary"/"log_recovery.csv"
MINUTE = timedelta(minutes=1)


def verify_row(files,site,when,row):
    t = validate(row).replace(tzinfo=None)
    require(t==when and row["camp"]=={k:site[k] for k in ("id","name","state","precision")},
            "Wrong save clock or camp")
    kind,chosen,_ = expected(files,when)
    require(row["match"]==kind,"Wrong issue classification")
    if chosen is None:
        require(row["wind"] is None,"Missing report filled later")
    else:
        f = row["wind"]
        wanted = values(chosen,site["id"],when)
        require((f["init"],f["fetched"])==(chosen["init"],chosen["fetched"]) and
                all(f[k]==v for k,v in wanted.items()),"Wrong forecast")
    return row["wind"]


def compare(before,after,end):
    if not before or not after:
        return ("original_only" if before else "later_only" if after else "neither",),0
    conditions = ["both"]
    if after["target"]!=before["target"]:
        conditions.append("other_hour")
    if after["init"]!=before["init"]:
        conditions.append("other_run")
    if stamp(after["fetched"])>end:
        conditions.append("received_after_reading")
    return tuple(conditions),int((before["score"]>=80)!=(after["score"]>=80))


def verify(source,trials):
    files = [r for r in source["runs"] if r]
    require([r["fetched"] for r in files]==sorted(r["fetched"] for r in files),"Receipt order")
    unique = unique_reports([dict(version=1,rows=[r[key] for r in trials]) for key in ("copy","saved")])
    require(len(unique)==len(trials) and all(r["copy"]==r["saved"] for r in trials),"Changed tab copy")
    by = {}
    for r in trials:
        s = r["saved"]
        meter = s["meter"]
        end = utc(meter["observed"]).replace(tzinfo=None)
        later = utc(r["later"]["recorded"]).replace(tzinfo=None)
        require(s["shelter"]=="sheltered" and s["meterExposure"]=="open" and s["reason"]=="planned"
                and s["feel"]=="comfortable" and meter["seconds"]==600 and meter["speed"]==4
                and meter["unit"]=="m/s" and meter["heightM"]==2 and "meter" not in r["later"],
                "Different synthetic conditions")
        key = s["camp"]["id"],end,later
        require(key not in by,"Repeated case")
        by[key] = s,r["later"]
    results = []
    for state,offset in (("BC",8),("BCS",7)):
        camps = [s for s in source["sites"] if s["state"]==state and eligible(s)]
        require(camps,"Missing camps")
        for mark in (40,45):
            for delay in (90,15):
                stats = Counter()
                changed = 0
                for day in range(18,29):
                    for h in range(9,17):
                        end = datetime(2026,12,day,h,mark)+offset*HOUR
                        first = end+2*MINUTE
                        later = first+delay*MINUTE
                        groups = set()
                        for site in camps:
                            a,b = by.pop((site["id"],end,later))
                            before = verify_row(files,site,first,a)
                            after = verify_row(files,site,later,b)
                            require(meter_timing(a)==("within_hour" if before else "unmatched"),
                                    "Wrong meter window")
                            group,flip = compare(before,after,end)
                            groups.add(group)
                            changed += flip
                        require(len(groups)==1,"Shared hours disagree")
                        stats.update(groups.pop())
                hours = sum(stats[k] for k in ("both","original_only","later_only","neither"))
                require(hours==88,"Missing state hour")
                counts = {k:stats[k] for k in ("both","original_only","later_only","neither",
                          "other_hour","other_run","received_after_reading")}
                results.append(dict(state=state,minute=mark,delay=delay,hours=hours,camps=len(camps),
                                    recovered=hours*len(camps),**counts,
                                    paired=stats["both"]*len(camps),changed_band=changed))
    require(not by,"Unscheduled trial")
    return results


def run():
    require(digest((HERE/"log_recovery_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed recovery design")
    source,_ = inputs()
    result = subprocess.run(["node","log_recovery.js"],cwd=HERE,input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=150)
    return table(verify(source,json.loads(result.stdout)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--save",action="store_true")
    args = parser.parse_args()
    text = run()
    if args.verify or args.save and OUTPUT.exists():
        require(OUTPUT.read_text(encoding="utf8")==text,"Changed recovery results")
    elif args.save:
        with OUTPUT.open("x",encoding="utf8",newline="") as stream:
            stream.write(text)
    print(text,end="")
