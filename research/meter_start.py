"""How often could a deferred meter reading still line up with a report?"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import sqlite3
import subprocess

import meter_camps as camps
from meter_camps import HERE, HOUR, require, digest, table

DESIGN = "f284cc55ae97af3511072d58c476d3fd2a41581f0edbaa13615924f78b88aa3d"
OUTPUT = HERE/"summary"/"meter_start.csv"
OUTCOMES = {(True, True):"both", (True, False):"earlier_only",
            (False, True):"later_only", (False, False):"neither"}


def check_clock():
    """Compare the actual guide to the earliest possible finish, in milliseconds."""
    scenarios, expected = [], []
    minute = 60_000
    for mark in (40, 45):
        for length in (1, 2, 5, 10, 15, 30):
            start = (mark-length)*minute
            ready = [m*minute for m in (5, 15, 25, 30, 31, 35, 38)]
            for now in [*ready, start, start+minute-1, start+minute]:
                scenarios.append([now, length*60, mark])
                finish = now + length*minute
                delay = 60 if finish >= (mark+1)*minute else 0
                expected.append([start+delay*minute, (mark+delay)*minute])
    script = """
const L=require('./wind_log.js');
const tests=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(tests.map(args=>{
  const {slot,next}=L.meterSchedule(...args);
  const fresh=next||slot;
  return [fresh.from,fresh.end];
})));
"""
    output = subprocess.check_output(["node", "-e", script], cwd=HERE, timeout=30,
                                     input=json.dumps(scenarios).encode())
    require(json.loads(output)==expected, "Changed guide schedule")
    return len(scenarios)


def paired(index, first, group, minute):
    totals = Counter()
    original, deferred = set(), set()
    for station, hour, local_hour in group:
        a = camps.match(index, first, station, hour, minute)
        if local_hour == 16:
            totals["last_hour"] += 1
            totals["last_matched"] += a["matched"]
            continue
        require(9 <= local_hour < 16, "Outside original local hours")
        b = camps.match(index, first, station, hour+HOUR, minute)
        if a["matched"]:
            original.add((station, hour))
        if b["matched"]:
            deferred.add((station, hour+HOUR))
        totals[OUTCOMES[a["matched"], b["matched"]]] += 1
        totals["earlier_by_six"] += a["by_six"]
        totals["later_by_six"] += b["by_six"]
    fields = ("last_hour", "last_matched", "both", "earlier_only", "later_only", "neither",
              "earlier_by_six", "later_by_six")
    return dict(offered=len(group), paired=len(group)-totals["last_hour"],
                **{k:totals[k] for k in fields}, earlier_station_hours=len(original),
                later_station_hours=len(deferred), shared_station_hours=len(original & deferred))


def summarize(roster, panel, rows, index, first):
    calendars = {state:{utc:local.hour for local,utc in camps.calendar(state)}
                 for state in ("BC", "BCS")}
    groups = defaultdict(list)
    for row in rows:
        station, _ = camps.assign(row, 50, "card")
        if not station:
            continue
        hour = row["hour"]
        local = calendars[roster[row["camp"]]["state"]][hour]
        choice = station, hour, local
        groups["reference", camps.clock.PRESET[panel[station]["agency"]]].append(choice)
        groups["auto", row["auto"]].append(choice)
    return [dict(rule=rule, minute=mark, **paired(index, first, group, mark))
            for (rule, mark), group in sorted(groups.items())]


def run():
    for name, expected in [("meter_start", DESIGN), ("meter_camps", camps.DESIGN)]:
        require(digest((HERE/(name+"_design.md")).read_text(encoding="utf8").encode())==expected,
                "Changed timing design")
    roster = [s for s in camps.weekly.profile(camps.weekly.history.ROOT)["sites"]
              if camps.weekly.rules.eligible(s)]
    require(len(roster)==32, "Changed starting camps")
    source = (camps.collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro"
    with closing(sqlite3.connect(source, uri=True)) as db:
        db.execute("BEGIN")
        panel, notes, files, runs = camps.inventory(db)
        rows = camps.references(db, panel, notes, runs, roster)
        index, first = camps.availability(db, panel, files, rows)
    for name, values in camps.summarize(panel, rows, index, first).items():
        prior = HERE/"summary"/("meter_camps_"+name+".csv")
        require(table(values)==prior.read_text(encoding="utf8"), "Original replay changed")
    return summarize(roster, panel, rows, index, first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--save", action="store_true", help="Only create a missing aggregate table")
    args = parser.parse_args()
    print(check_clock(), "guide checks")
    text = table(run())
    if args.verify or args.save and OUTPUT.exists():
        require(text==OUTPUT.read_text(encoding="utf8"), "Changed transition counts")
    elif args.save:
        with OUTPUT.open("x", encoding="utf8", newline="") as f:
            f.write(text)
    print(text, end="")
