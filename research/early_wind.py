"""Replay the pre-check forecast display. Keep per-camp decisions in memory."""
import argparse
from collections import Counter
from datetime import datetime
import json
import subprocess

from beach_change import eligible
from checkins import hourly
from collect import require
from evaluate import distance
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, inputs, offset, stamp

PLAN = "55b7d49f1a773e2895632970d5d64d045889ec341e18c3b6ae247a67aa287653"


def active(files, at):
    available = [f for f in files if f and stamp(f["fetched"]) <= at]
    issue = max(available, key=lambda f: f["init"], default=None)
    return issue if issue and at < stamp(issue["init"])+24*HOUR else None


def first_pair(values):
    return next((a for a,b in zip(values,values[1:]) if max(a["score"],b["score"]) < 80), None)


def compare(row, file, now):
    grid = file["data"][row["target"]]
    cell = grid["lat"], grid["lon"]
    require(tuple(map(float,row["cell"].split(","))) == cell, "Different forecast cell")
    require(row["init"] == file["init"] and row["count"] == 21 and
            stamp(row["until"]) == now+21*HOUR, "Wrong forecast or interval")
    base = stamp(file["init"])
    k = (now-base)//HOUR
    require(0 <= k and k+21 <= file["hours"] and base+k*HOUR == now, "Outside forecast")
    values = []
    for i in range(k,k+21):
        w,g = grid["speed"][i],grid["gust"][i]
        values.append(dict(time=(base+i*HOUR).isoformat()+"Z",speed=w/1.609344,
                           gust=g/1.609344,score=hourly(w,g,5,15)))
    peak = max(values,key=lambda h:h["gust"])
    earlier = values[:5]
    low,daytime = first_pair(values),first_pair(earlier)
    day_max = max(h["gust"] for h in earlier)
    require(peak == row["peak"] and low == row["low"] and daytime == row["daytime"] and
            day_max == row["dayMax"], "Different clock, pair, wind, gust or score")
    return (cell,file["init"],now), (values, bool(daytime), bool(low), peak["gust"] > day_max)


def verify(source, report):
    files = source["runs"]
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    require(len(pool) == 32, "Expected the fixed planning roster")
    rows = {(r["scope"],r["day"],r["origin"]):r for r in report}
    require(len(rows) == len(report), "Duplicate starting scenario")
    for scope in ("free","all"):
        counts,windows = Counter(),{}
        for day in range(18,29):
            for key,origin in pool.items():
                row = rows.pop((scope,day,key))
                at = datetime(2026,12,day,20)+offset(origin)
                require(stamp(row["at"]) == at, "Origin clock mismatch")
                first = active(files,at)
                kind = row["kind"]
                counts[kind] += 1
                if not first:
                    require(kind == "no_plan_wind", "Used a missing or old issue")
                    continue
                require(row["saved"] == first["init"] and kind in ("stay","move","watch"),
                        "Wrong comparison forecast")
                if kind != "move":
                    continue
                target = pool[row["target"]]
                require(target != origin and distance((origin["lat"],origin["lon"]),
                        (target["lat"],target["lon"])) <= 100 and (scope == "all" or
                        target["fee_status"] in ("free_reported","free_verified")), "Wrong scope")
                now = datetime(2026,12,day+1,12)+offset(target)
                require(stamp(row["now"]) == now, "Destination clock mismatch")
                current = active(files,now)
                if not current:
                    require(row["missing"] and "peak" not in row, "Unavailable forecast used")
                    counts["missing"] += 1
                    continue
                identity, result = compare(row,current,now)
                require(windows.setdefault(identity,result) == result, "Different windows on one cell")
        daylight = sum(v[1] for v in windows.values())
        full = sum(v[2] for v in windows.values())
        yield dict(scope=scope,starts=11*len(pool),no_plan_wind=counts["no_plan_wind"],
                   stay=counts["stay"],watch=counts["watch"],move=counts["move"],
                   no_follow_up=counts["missing"],windows=len(windows),day_pair=daylight,
                   full_pair=full,extra=full-daylight,higher_gust=sum(v[3] for v in windows.values()))
    require(not rows, "Unknown scenarios")


def run():
    require(digest((HERE/"early_wind_design.md").read_text(encoding="utf8").encode()) == PLAN,
            "Changed replay design")
    source,_ = inputs()
    result = subprocess.run(["node","early_wind.js"],cwd=HERE,input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=90)
    return table(list(verify(source,json.loads(result.stdout))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text = run()
    if args.verify:
        require((HERE/"summary"/"early_wind.csv").read_text(encoding="utf8") == text,
                "Changed replay counts")
    print(text,end="")
