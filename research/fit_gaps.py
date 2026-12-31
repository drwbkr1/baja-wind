"""Diagnose missing training hours from original timestamps. Offline, read-only, no test phase."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from contextlib import closing
import csv
from datetime import datetime, timedelta
import gzip
import hashlib
import io
import sqlite3
from urllib.parse import parse_qs, urlsplit

import fit_coverage as fit
from collect import HOME, now, require, stamp
from paired_errors import table
import prospective as study
from stability import save

HERE = fit.HERE
ROOT = HOME.parent/"experiments"/"fit-gaps-v1"
DESIGN = "e1f97072aebb33e67e300e8366d283b2d4d0e4f45a296c1c8cf0cf8dd3d9858f"
SNAPSHOT = datetime(2026,12,31,0,10)
FROZEN = "bd4d45947df2798aa781692707c402dd8a4bb78f604a32d69b0b2c114d75caa7"
END = fit.FIT[-1]+study.WEEK
MINUTE = timedelta(minutes=1)
HOUR = 60*MINUTE
FOCUS = "LA_PAZ"


def read_csv(body):
    """Read original UTC text independently of the collector and compressed observation table."""
    rows = csv.reader(io.StringIO(body.decode("utf-8-sig")))
    for _ in range(9):
        next(rows)
    header = [s.lower() for s in next(rows)]
    require(header[1]=="fecha utc" and header.count("rapidez de viento (km/h)")==1,
            "Expected UTC records with speed in km/h")
    col = header.index("rapidez de viento (km/h)")
    for row in rows:
        if not row:
            continue
        t = datetime.fromisoformat(row[1])
        require(t.tzinfo is None and not t.microsecond,"Unexpected timestamp precision or offset")
        if not study.FIRST<=t<END:
            continue
        try:
            speed = float(row[col])
        except ValueError:
            speed = None
        yield t,speed if speed is not None and 0<=speed<=150 else None


def packets(db,base):
    """Restrict the second reading to observation receipts verified by the fitting audit."""
    seen = set()
    for receipt in base["receipts"]:
        key = receipt["key"]
        if not key.startswith("obs/"):
            continue
        station = key.split("/")[1]
        require(station in study.SECTORS and station not in base["holds"] and key not in seen,
                "Unexpected file or held station")
        seen.add(key)
        fetched,packed,url = db.execute("SELECT fetched_utc,compressed,url FROM raw WHERE key=?",(key,)).fetchone()
        body = gzip.decompress(packed)
        require(fetched==receipt["received"] and fetched<base["cutoff"] and
                hashlib.sha256(body).hexdigest()==receipt["sha256"],"Receipt mismatch")
        mode = parse_qs(urlsplit(url).query).get("tipo")
        require(mode in (["2"],["3"]),"Unknown station request")
        yield station,datetime.fromisoformat(fetched),list(read_csv(body)),mode==["3"]


def history(files):
    """Separate all first-minute reports from timestamps usable as neighbors."""
    stamps,spans = set(),[]
    minutes = defaultdict(lambda:defaultdict(list))
    for fetched,records in files:
        available = set()
        for valid,speed in records:
            if valid<=fetched:
                available.add(valid)
            if valid.minute==0:
                slot = valid.replace(second=0)
                minutes[slot][valid].append((fetched,speed))
        if available:
            stamps.update(available)
            spans.append((min(available),max(available),fetched))
    return sorted(stamps),spans,minutes


def status(records):
    if not records:
        return "absent"
    if len(records)>1:
        return "ambiguous"
    valid,entries = next(iter(records.items()))
    latest = max(at for at,_ in entries)
    values = {v for at,v in entries if at==latest}
    if len(values)>1:
        return "ambiguous"
    if min(at for at,_ in entries)<valid:
        return "early_receipt"
    return "missing_speed" if None in values else "matched"


def diagnose(t,reason,index):
    """One target counts once even when overlapping station responses repeat it."""
    times,spans,minutes = index
    reports = minutes.get(t,{})
    evidence = status(reports)
    expected = "absent" if reason in ("gap","uncovered","awaiting") else reason
    require(evidence==expected,"Raw minute and training audit disagree at "+stamp(t))
    covered = [received for lo,hi,received in spans if lo<t and hi>=t+MINUTE]
    n_dates = len({r.date() for r in covered})
    found = min((at for entries in reports.values() for at,_ in entries),default=None)
    late = bool(found and covered and min(covered)<found)
    row = dict(valid=stamp(t),reason=reason,files=len(covered),receipt_days=n_dates,late=late)
    if reason!="gap":
        return row
    pos = bisect_left(times,t)
    require(covered and 0<pos<len(times) and times[pos]>=t+MINUTE,
            "Gap lacks surrounding reports in a single receipt")
    a,b = times[pos-1:pos+1]
    return dict(row,left=stamp(a),right=stamp(b),span_seconds=int((b-a).total_seconds()),
                adjacent=t-a<=10*MINUTE and b-t<=10*MINUTE)


def days(station,index,results):
    """Supplementary check of complete UTC dates, including gaps outside the study hours."""
    dates = defaultdict(dict)
    for row in results:
        t = datetime.fromisoformat(row["valid"])
        dates[t.date()][t.hour] = row["reason"]
    stamps = index[0]
    long = defaultdict(list)
    for a,b in zip(stamps,stamps[1:]):
        if a.date()==b.date() and b-a>HOUR:
            long[a.date()].append(int((b-a).total_seconds()))
    for d,values in sorted(dates.items()):
        if set(values)!=set(fit.HOURS):
            continue
        yield dict(station=station,date=d.isoformat(),breaks=len(long[d]),
                   longest_min=(max(long[d],default=0)+30)//60,
                   matched=sum(v=="matched" for v in values.values()),
                   gaps=sum(v=="gap" for v in values.values()),
                   **{"h"+str(h):values[h] for h in fit.HOURS})


def summarize(station,entries,day_rows,overlap,files):
    gaps = [e for e in entries if e["reason"]=="gap"]
    count = Counter(e["reason"] for e in entries)
    repeats = [e["receipt_days"] for e in gaps]
    return dict(station=station,files=files,elapsed=len(entries),matched=count["matched"],
                gap=len(gaps),awaiting=count["awaiting"],uncovered=count["uncovered"],
                excluded=sum(count[k] for k in ("ambiguous","early_receipt","missing_speed")),
                appeared_later=sum(e["late"] for e in entries),
                same_file=sum(e["files"]>0 for e in gaps),repeat_days=sum(n>1 for n in repeats),
                min_days=min(repeats,default=0),max_days=max(repeats,default=0),
                near_both=sum(e["adjacent"] for e in gaps),
                over_hour=sum(e["span_seconds"]>3600 for e in gaps),
                intervals=len({(e["left"],e["right"]) for e in gaps}),
                simultaneous=sum(overlap[e["valid"]]>1 for e in gaps),
                dates=len(day_rows),dates_with_break=sum(r["breaks"]>0 for r in day_rows),
                dates_with_gap=sum(r["gaps"]>0 for r in day_rows))


def trace(base,packets_in,check):
    by_station = defaultdict(list)
    for k,at,samples,long_request in packets_in:
        by_station[k].append((at,samples))
        if long_request and at>=SNAPSHOT:
            trace_long(check,k,at,samples)
    included = {"gap","awaiting","uncovered","matched","missing_speed","ambiguous","early_receipt"}
    results = defaultdict(list)
    daily = []
    for k in sorted(study.SECTORS):
        index = history(by_station[k])
        for slot in base["slots"]:
            if slot["station"]!=k or slot["reason"] not in included:
                continue
            t = datetime.fromisoformat(slot["valid"])
            require(study.FIRST<=t<END and t+MINUTE<=datetime.fromisoformat(base["cutoff"]),
                    "Target falls outside the fitting window")
            results[k].append(diagnose(t,slot["reason"],index))
        daily.extend(days(k,index,results[k]))
    overlap = Counter(e["valid"] for entries in results.values() for e in entries if e["reason"]=="gap")
    summary = [summarize(k,rows,[r for r in daily if r["station"]==k],overlap,len(by_station[k]))
               for k,rows in results.items()]
    return dict(details=dict(results),daily=daily,summary=summary)

def follow(original,current):
    """Follow the original gaps by station and timestamp, even if later reports move them."""
    keys = {(s["station"],s["valid"]) for s in original if s["reason"]=="gap"}
    states = {(s["station"],s["valid"]):s["reason"] for s in current}
    require(len(states)==len(current) and keys<=states.keys(),"Cannot trace earlier fitting gaps")
    return [dict(station=k,valid=t,now=states[k,t],long_files=0,spanned=0,present=0) for k,t in sorted(keys)]


def trace_long(check,station,at,records):
    """Count same-station follow-up requests separately from whether a speed qualifies."""
    times = sorted({t for t,_ in records if t<=at})
    for row in check:
        if row["station"]!=station:
            continue
        row["long_files"] += 1
        t = datetime.fromisoformat(row["valid"])
        if times and times[0]<t and times[-1]>=t+MINUTE:
            row["spanned"] += 1
        pos = bisect_left(times,t)
        if pos<len(times) and times[pos]<t+MINUTE:
            row["present"] += 1


def coverage(base,pairs):
    """Vary only losses at La Paz at 16 UTC, assuming every other open hour matches."""
    rows = base["hours"]
    first = next(r for r in rows if r["station"]==FOCUS and r["hour_utc"]==16)
    out = []
    for losses in range(min(2,first["remaining"])+1):
        modified = [dict(r,margin=r["margin"]-losses if r is first else r["margin"]) for r in rows]
        for row in fit.capacity(modified,pairs,base["holds"]):
            if row["scenario"]=="open_dates_match":
                out.append(dict(losses=losses,maximum=first["matched"]+first["remaining"]-losses,
                                **{k:v for k,v in row.items() if k!="scenario"}))
    return out


def audit(db,cutoff):
    require(cutoff.tzinfo is None and not cutoff.microsecond and SNAPSHOT<=cutoff<=study.FIT_LOCK,
            "Use whole UTC seconds from the December 31 snapshot through the fitting cutoff")
    plan = (HERE/"fit_gaps_design.md").read_text(encoding="utf8").encode()
    require(hashlib.sha256(plan).hexdigest()==DESIGN,"Diagnostic design changed")
    original = fit.audit(db,SNAPSHOT)
    require(fit.fingerprint(original)==FROZEN,"Fitting history or current identity holds changed")
    current = original if cutoff==SNAPSHOT else fit.audit(db,cutoff)
    check = follow(original["slots"],current["slots"])
    rows = trace(current,packets(db,current),check)
    pairs = study.pairs(study.locations(db))
    files = {n:hashlib.sha256((HERE/n).read_bytes()).hexdigest()
             for n in ("fit_gaps.py","fit_gaps_chart.py","fit_gaps_design.md")}
    return dict(**rows,baseline=FROZEN,inputs=fit.fingerprint(current),follow=check,
                cutoff=current["cutoff"],receipts=current["receipts"],holds=current["holds"],
                previous_receipts=current["previous_receipts"],schedule=current["schedule"],
                hours=current["hours"],capacity=coverage(current,pairs),files={**current["files"],**files})


def artifacts(report):
    """Only grouped counts and the December La Paz availability calendar are public."""
    from fit_gaps_chart import draw
    require(report["cutoff"]==stamp(SNAPSHOT) and report["inputs"]==FROZEN,
            "Only publish the frozen fitting snapshot")
    daily = [d for d in report["daily"] if d["station"]==FOCUS]
    return {"fit_gaps.csv":table(report["summary"]),"fit_lapaz.csv":table(daily),
            "fit_lapaz.svg":draw(daily)}


def show(report):
    print("Training timestamps only. Receipts strictly before",report["cutoff"],"UTC.")
    print("Station           Matched   Gaps  Intervals  Repeated gaps  Awaiting")
    for row in report["summary"]:
        print("{station:17} {matched:3}/{elapsed:<3} {gap:6} {intervals:10} {repeat_days:14} {awaiting:9}".format(**row))
        if row["uncovered"] or row["excluded"]:
            print("  Uncovered",row["uncovered"]," First-minute exclusions",row["excluded"])
    print("Repeated gaps span multiple receipt dates. Awaiting hours may still arrive.")
    print("Gaps in the Dec 31 snapshot, by current status",dict(Counter(r["now"] for r in report["follow"])))
    follow = report["follow"]
    if any(r["long_files"] for r in follow):
        print("Subsequent long requests. Original gaps at a station with a file, spanned, timestamp present",
              *(sum(r[k]>0 for r in follow) for k in ("long_files","spanned","present")))
    else:
        print("No later long station response yet for the original gaps.")
    first = next(r for r in report["hours"] if r["station"]==FOCUS and r["hour_utc"]==16)
    print("La Paz at 16 UTC   {matched} matched   {remaining} open   {needed} needed   "
          "margin {margin:+d}".format(**first))
    if report["holds"]:
        print("Current identity holds",*sorted(report["holds"]))
    print("If every other open hour matches, with additional losses at La Paz at 16 UTC")
    for row in report["capacity"]:
        print("  Lost {losses}   {maximum} matches   {radius_km:3} km   "
              "{all_methods}/{pairs} pairs with all methods   {transfer} with transfer".format(**row))
    print("No test outcomes, wind scores or changes to training rules.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify",action="store_true",help="Reproduce the December 31 snapshot")
    mode.add_argument("--cutoff",type=datetime.fromisoformat,help="Exclusive UTC receipt cutoff")
    parser.add_argument("--save",action="store_true",help="Save a private record, leaving earlier records intact")
    args = parser.parse_args()
    clock = now()
    t = SNAPSHOT if args.verify else args.cutoff or min(clock,study.FIT_LOCK)
    require(t.tzinfo is None and t<=clock,"Use a past UTC cutoff without a time zone suffix")
    with closing(sqlite3.connect((HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        result = audit(db,t)
    if args.verify:
        for name,value in artifacts(result).items():
            require((HERE/"summary"/name).read_text(encoding="utf8")==value,
                    "Published evidence differs for "+name)
    show(result)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        print("Private gap audit",save(ROOT,result).name)


if __name__=="__main__":
    main()
