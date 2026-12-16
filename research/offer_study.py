"""Audit the two single-setting changes after an empty beach comparison."""
import argparse
from datetime import datetime, timedelta
import json
from math import floor, isclose
from pathlib import Path
import subprocess

import beach_change as beach
from collect import require
from evaluate import distance
from outlook import digest
from paired_errors import table
import sites

HERE = Path(__file__).resolve().parent
DESIGN = "201a91b734a523b25c18bfd7c37ce6600d813f01e3cf68c8b9a0fc877606acd0"


def scores(site, run):
    """Reconstruct each complete date from the December UTC offsets."""
    init = datetime.fromisoformat(run["init"][:-1])
    midnight = datetime(2026,12,16,8 if site["state"]=="BC" else 7)
    first = (midnight-init)//timedelta(hours=1)
    g = run["data"][site["id"]]
    days = []
    for day in range(7):
        start = first+day*24
        values = []
        for i in range(start,start+24):
            wind,gust = g["speed"][i]/1.609344,g["gust"][i]/1.609344
            values.append(100-min(75,5*max(0,wind-5))-min(25,max(0,gust-15)))
        daytime = sum(values[9:17])/8
        general = .75*daytime+.25*sum(values[:9]+values[17:])/16
        slots = [h for h in range(9,17) if values[h]>=80]
        days.append((daytime,general,slots))
    return days


def compare(here, away, km, *, backtrack=False):
    n = len(here)
    avg = lambda dates,k: sum(d[k] for d in dates)/n
    day = avg(away,0)
    changes = [b[0]-a[0] for a,b in zip(here,away,strict=True)]
    gain = day-avg(here,0)
    general = avg(away,1)-avg(here,1)
    hours = sum(len(b[2])-len(a[2]) for a,b in zip(here,away,strict=True))
    cost = .05*km+(5 if backtrack else 0)
    passes = (avg(here,0)<80 and day>=60 and gain>=15+cost and general>=10 and
              hours>=n and sum(x>=10 for x in changes)>n/2 and min(changes)>=-10)
    def lost(hour):
        return sum(h<hour for h in away[0][2]) if passes else 0
    def at(hour):
        return passes and hours-lost(hour)>=n
    return dict(km=km,gain=gain,general=general,hours=hours,wind=passes,noon=at(12),
                afternoon=at(15),lost_noon=lost(12),lost_afternoon=lost(15),rank=floor(day-cost+.5))


def check(rows, roster, run):
    by_id = {s["id"]:s for s in roster if beach.eligible(s)}
    cells = {k:(g["lat"],g["lon"]) for k,g in run["data"].items()}
    daily = {k:scores(s,run) for k,s in by_id.items()}
    expected = {(k,i,j) for k in by_id for i in range(1,7) for j in range(i+1,8)}
    require(len(by_id)==30 and len(rows)==len(expected), "Missing starts")
    free = {k for k,s in by_id.items() if s["fee_status"] in ("free_reported","free_verified")}
    beaches = {k for k in free if by_id[k]["shore"]=="beach"}
    xy = lambda s:(s["lat"],s["lon"])
    for row in rows:
        key,i,j = row["origin"],row["start"],row["end"]
        expected.remove((key,i,j))
        origin = by_id[key]
        km = {k:distance(xy(origin),xy(s)) for k,s in by_id.items() if cells[k]!=cells[key]}
        local = {k for k,d in km.items() if d<=100}
        require(row["watch"]==local.isdisjoint(beaches), "Incorrect empty search")
        if not row["watch"]:
            require("wider" not in row and "local" not in row,"Unexpected offer")
            continue
        groups = {}
        for radius in (150,200,300):
            distant = {k for k,d in km.items() if k in beaches and d<=radius}
            if distant:
                groups["wider"] = radius,distant
                break
        if local:
            groups["local"] = ("free",local & free) if local & free else ("all",local)
        require(set(groups)=={"wider","local"} & set(row),"Missing or extra offer")
        for side,(change,group) in groups.items():
            offer = row[side]
            require((offer["change"],offer["count"])==(change,len(group)), "Changed search")
            estimates = {k:compare(daily[key][i-1:j],daily[k][i-1:j],km[k]) for k in group}
            lead = min(group,key=lambda k:(not estimates[k]["wind"],-estimates[k]["rank"],
                                            k not in free,km[k],k))
            require(lead==offer["id"], "Different leader")
            for name,value in estimates[lead].items():
                if name!="rank":
                    require(isclose(value,offer[name],abs_tol=1e-8), "Different "+name)
            offer["across"] = {origin["coast"],by_id[lead]["coast"]}=={"Pacific","Gulf"}
    require(not expected, "Incomplete sample")


def summarize(rows):
    for label,group in (("first_five",[r for r in rows if (r["start"],r["end"])==(1,5)]),
                        ("all_windows",rows)):
        empty = [r for r in group if r["watch"]]
        for setting in ("wind","noon","afternoon"):
            result = dict(sample=label,setup=setting,searches=len(group),empty=len(empty),
                          no_wider=sum("wider" not in r for r in empty),
                          no_local=sum("local" not in r for r in empty),
                          opposite=sum(r.get("wider",{}).get("across",False) for r in empty),
                          open_fees=sum(r.get("local",{}).get("change")=="all" for r in empty),
                          wider_only=0,local_only=0,both=0,neither=0,unpaired=0)
            for r in empty:
                if "local" not in r or "wider" not in r:
                    result["unpaired"]+=1
                    continue
                a,b = r["wider"][setting],r["local"][setting]
                result["both" if a and b else "wider_only" if a else "local_only" if b else "neither"]+=1
            # Follow-up after seeing identical decisions at all three times.
            moves = [(r["origin"],r[k]) for r in empty for k in ("wider","local")
                     if k in r and r[k]["wind"]]
            result.update(wind_leads=len(moves),
                          unique_drives=len({(origin,a["id"]) for origin,a in moves}),
                          leads_losing_hours=sum(a.get("lost_"+setting,0)>0 for _,a in moves),
                          local_only_starts=len({r["origin"] for r in empty if "wider" in r and
                                                "local" in r and r["local"][setting] and not r["wider"][setting]}))
            yield result


def report():
    design = (HERE/"offer_design.md").read_text(encoding="utf8")
    require(digest(design.encode())==DESIGN,"Changed comparison plan")
    roster,run = beach.verified_run("after",sites.ROOT)
    replay = subprocess.run(["node","offer_study.js"],cwd=HERE,check=True,stdout=subprocess.PIPE,
                            input=json.dumps(dict(sites=roster,run=run)).encode(),timeout=60)
    rows = json.loads(replay.stdout)
    check(rows,roster,run)
    return table(list(summarize(rows)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    output = report()
    if parser.parse_args().verify:
        require((HERE/"summary"/"offers.csv").read_text(encoding="utf8")==output,"Different counts")
    print(output,end="")
