"""What survives another forecast when two consecutive runs agree? No observations."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from math import isclose
import subprocess

from beach_change import eligible
from collect import require
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, SLOTS, gulf, inputs, offset, stamp
from sites import DATA
from stability import save

PLAN = "8be1eda3a711d451605f8dc02563a057eb37febed0479d698e0cfc5e048968bd"
EPOCH = datetime(1970, 1, 1)
DAY = timedelta(days=1)


def pairs(runs):
    return [i for i in range(1,len(runs)) if runs[i-1] and runs[i]]


def scores(fc, key, start):
    """Eight daytime values. Use the exact common UTC clock of the selected date."""
    delta = start-stamp(fc["init"])
    lead = delta//HOUR
    require(delta==lead*HOUR and 0 < lead <= fc["hours"]-8, "Missing hours")
    g = fc["data"][key]
    result = []
    for h in range(lead,lead+8):
        wind, gust = g["speed"][h]/1.609344, g["gust"][h]/1.609344
        result.append(100-min(75,5*max(0,wind-5))-min(25,max(0,gust-15)))
    return result


def choose(values):
    """Enumerate all qualifying intervals, longest then earliest."""
    for length in range(8,1,-1):
        for i in range(9-length):
            if min(values[i:i+length])>=80:
                return dict(start=i+9,end=i+9+length)


def cases(source, decisions):
    """Lock and check the selections before examining the next issue."""
    runs = source["runs"]
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    require(len(pool)==32, "Check roster")
    missing = {(i,k,d) for i in pairs(runs) for k in pool for d in range(1,6)}
    unique = {}
    for item in decisions:
        i,k,d = item["index"],item["id"],item["day"]
        require((i,k,d) in missing, "Duplicate or unexpected choice")
        missing.remove((i,k,d))
        previous, current = runs[i-1:i+1]
        old, new = (run["data"][k] for run in (previous,current))
        point = new["lat"],new["lon"]
        require(point==(old["lat"],old["lon"]) and previous["fetched"]<current["fetched"]
                and stamp(current["init"])-stamp(previous["init"])==12*HOUR, "Changed point or clock")
        shift = offset(pool[k])
        local = stamp(current["fetched"])-shift
        start = datetime.combine(local.date()+d*DAY,datetime.min.time())+9*HOUR+shift
        a,b = (scores(run,k,start) for run in (previous,current))
        for j,row in zip(range(8),item["rows"],strict=True):
            require(row["hour"]==9+j and EPOCH+timedelta(milliseconds=row["utc"])==start+j*HOUR
                    and isclose(row["before"],a[j],abs_tol=1e-9)
                    and isclose(row["now"],b[j],abs_tol=1e-9), "Wrong score or date")
        single, shared = choose(b), choose(list(map(min,a,b)))
        require(item["single"]==single and item["shared"]==shared, "Different interval")
        unit = i,point,pool[k]["state"],d
        record = dict(index=i,id=k,day=d,point=point,start=start,before=a,now=b,single=single,shared=shared)
        # Equal grid coordinates and clock must give the same sample.
        prior = unique.setdefault(unit,record)
        require(prior==dict(record,id=prior["id"]), "Inconsistent shared point")
    require(not missing, "Missing selection")
    return list(unique.values())


def horizon(lead):
    return "hourly" if lead<=90 else "entering" if lead<=102 else "coarser"


def transitions(rows):
    groups = {}
    for r in rows:
        lead = (r["start"]-SLOTS[r["index"]-1])//HOUR
        for j,(old,new) in enumerate(zip(r["before"],r["now"],strict=True)):
            key = horizon(lead+j), "near" if 75<=old<85 else "other"
            c = groups.setdefault(key, Counter())
            c["hours"] += 1
            c["prior_pass"] += old>=80
            c["lost"] += old>=80>new
            c["gained"] += old<80<=new
    return [dict(previous_lead=group,score_band=band,**c)
            for (group,band),c in sorted(groups.items())]


def follow(r, runs):
    i, k = r["index"], r["id"]
    if i+1 >= len(runs):
        return "outside", None
    fc = runs[i+1]
    if not fc:
        return "missing", None
    require(fc["fetched"]>runs[i]["fetched"] and
            stamp(fc["init"])-stamp(runs[i]["init"])==12*HOUR, "Wrong follow-up issue")
    if stamp(fc["fetched"])>=r["start"]:
        return "late", None
    a,b = (run["data"][k] for run in (runs[i],fc))
    require((a["lat"],a["lon"])==(b["lat"],b["lon"]), "Changed follow-up point")
    return "paired", scores(fc,k,r["start"])


def passes(values, pick):
    if pick is None:
        return False
    j = pick["start"]-9
    require(0<=j<=6 and len(values)==8,"Bad follow-up hours")
    return min(values[j:j+2])>=80


def tally(group):
    keys = ("dates paired missing outside late none keep shift drop "
            "paired_none paired_keep paired_shift paired_drop single_pass shared_pass "
            "shift_gain shift_loss shift_both shift_neither drop_pass drop_fail").split()
    c = Counter(dict.fromkeys(keys,0))
    for r in group:
        single, shared = r["single"], r["shared"]
        require(single or not shared, "Impossible shared time")
        kind = "none" if not single else "drop" if not shared else (
            "keep" if single["start"]==shared["start"] else "shift")
        status, values = r["follow"]
        c["dates"] += 1
        c[status] += 1
        c[kind] += 1
        if status!="paired":
            continue
        c["paired_"+kind] += 1
        if not single:
            continue
        a, b = passes(values,single), passes(values,shared)
        c["single_pass"] += a
        c["shared_pass"] += b
        if kind=="drop":
            c["drop_pass" if a else "drop_fail"] += 1
        if kind=="shift":
            c["shift_"+("both" if a and b else "loss" if a else "gain" if b else "neither")] += 1
    require(c["shared_pass"]-c["single_pass"]==c["shift_gain"]-c["shift_loss"]-c["drop_pass"],
            "Unbalanced change")
    return dict(c)


def run():
    require(digest((HERE/"hour_agreement_design.md").read_text(encoding="utf8").encode())==PLAN,
            "Design changed")
    source, manifest = inputs()
    result = subprocess.run(["node","check_hour_agreement.js","--replay"],cwd=HERE,
                            input=json.dumps(source).encode(),stdout=subprocess.PIPE,check=True,timeout=90)
    rows = cases(source,json.loads(result.stdout))
    changes = transitions(rows)
    runs = source["runs"]
    for r in rows:
        r["follow"] = follow(r,runs)
    # Post hoc overlap check. A second decision about the same point on
    # the same target date is not a second independent weather episode.
    gains = {(r["point"],r["start"]) for r in rows if r["follow"][0]=="paired"
             and passes(r["follow"][1],r["shared"]) and not passes(r["follow"][1],r["single"])}
    choices = [dict(current_utc="all",day="all",**tally(rows))]
    for d in range(1,6):
        choices.append(dict(current_utc="all",day=d,**tally(r for r in rows if r["day"]==d)))
    for i in pairs(runs):
        choices.append(dict(current_utc=runs[i]["init"],day="all",
                            **tally(r for r in rows if r["index"]==i)))
    return dict(plan=PLAN,roster=gulf.NEW[0],files=manifest,receipts=[r and r["fetched"] for r in runs],
                pairs=pairs(runs),triplets=source["centers"],choices=choices,changes=changes,
                gain_point_dates=len(gains))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--csv",choices=("choices","changes"))
    args = parser.parse_args()
    report = run()
    if not args.csv:
        print(len(report["pairs"]),"pairs",len(report["triplets"]),"triplets")
        print("Gains from shifting covered",report["gain_point_dates"],"distinct point and date combinations")
    for key in ("changes","choices"):
        if args.verify:
            require((HERE/"summary"/f"hour_agreement_{key}.csv").read_text(encoding="utf8")==table(report[key]),
                    "Counts changed")
        if not args.csv or key==args.csv:
            print(table(report[key] if args.csv else report[key][:6]),end="")
    if args.save:
        folder = DATA/"experiments"/"hour-agreement-v1"
        folder.mkdir(exist_ok=True,parents=True)
        save(folder,report)
