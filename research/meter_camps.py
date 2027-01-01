"""Camp meter timing from historical station availability. No meter readings or wind outcomes."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import subprocess

import collect
from collect import require, stamp
from evaluate import distance
import meter_networks as clock
from outlook import digest
from paired_errors import table
import sites
import station_context as layer
import station_screen as screen
import weekly

HERE = Path(__file__).resolve().parent
DESIGN = "2df5df30501c68cfe521dfb76127b8f56984945a6cdd2fda1eced37909133066"
MANIFEST = "d689939d9fd7542a8658b2d11fc4685d05edabd9c5c33d9b4958d313e4c2ad01"
RESERVED = "PRESAEMILIOLOPEZZAMORAENSENADA"
SKIP = {RESERVED, "CABOS", "STA_ROSALIA_SEM"}
START = datetime(2026,12,15)
END = datetime(2026,12,21)
HOUR = timedelta(hours=1)
MINUTE = timedelta(minutes=1)
RULES = ("auto","fixed40","fixed45","reference")


def inventory(db):
    panel = collect.roster(db)
    require(set(collect.holds(db)) == {"CABOS"} and clock.digest(panel) == screen.ROSTER,
            "Changed geography")
    notes = layer.coastal_notes(panel)
    require(set(notes) == panel.keys()-{"CABOS"}, "Changed coastal screen")
    files = [r for r in db.execute("""SELECT key,url,fetched_utc,sha256,info FROM raw
             WHERE key LIKE 'obs/%' AND fetched_utc<? ORDER BY key""",(stamp(END),))
             if r[0].split("/")[1] not in SKIP]
    runs = db.execute("""SELECT id,started_utc,finished_utc,outcome,report FROM collection_runs
                         WHERE finished_utc<? ORDER BY id""",(stamp(END),)).fetchall()
    require(len(files) == 182 and len(runs) == 30 and digest(weekly.encode([files,runs])) == MANIFEST,
            "Changed observation receipts or collection checks")
    return panel, notes, files, runs


def calendar(state):
    require(state in ("BC","BCS"), "Camp clock missing")
    for day in range(5):
        for h in range(9,17):
            local = START+timedelta(days=day,hours=h)
            yield local, local+(8 if state=="BC" else 7)*HOUR


def snapshot(db, panel, notes, run):
    rid,start,end,state,raw = run
    r = json.loads(raw)
    require((rid,start,end)==(r["run_id"],r["started_utc"],r["finished_utc"])
            and start<=end and state in ("held","incomplete","ok") and set(r["stations"])==set(panel)
            and set(r["identity_holds"])=={"CABOS"}, "Changed station check")
    active = {k for k,v in r["stations"].items() if v["status"]=="recent"}
    mapped = {}
    for key in sorted(active-SKIP):
        timing = layer.last_speed(db,key,panel[key],datetime.fromisoformat(end))
        if timing:
            mapped[key] = {**panel[key], **timing, "siting":notes[key]}
    require(mapped, "Missing map layer")
    return mapped, RESERVED in active


# Replay the shipped assignment without exposing the station archive to the JavaScript.
BROWSER = """
const assert=require('node:assert/strict'),P=require('./planner.js'),W=require('./wind.js');
const L=require('./wind_log.js'),S=require('./station_time.js');
const {maps,plans}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const rows=plans.map(([end,i,utc,date,h])=>{
 const {pins,stations}=maps[end],site=pins[i],now=Date.parse(utc)+300000;
 const ref=L.meterReference(site,stations,end,now,P.distance);
 assert(ref&&ref.name===stations[site.nearest_recent].name);
 const other=S.alternative(site,stations,end,now,P.distance);
 for(const m of [40,45]){
  const slot=L.meterTarget(now,1800,m);
  const parts=W.local(slot.end,site.state);
  assert.equal(slot.end,Date.parse(utc)+m*60000);
  assert.equal(parts.hour,h);
  assert.equal(new Date(parts.date+' 00:00 UTC').toISOString().slice(0,10),date);
 }
 return [ref.minute,other?.id??null];
});
process.stdout.write(JSON.stringify(rows));
"""


def references(db, panel, notes, runs, roster):
    maps, plans = {}, []
    for i,s in enumerate(roster):
        for local,t in calendar(s["state"]):
            at = stamp(t+5*MINUTE)
            run = max((r for r in runs if r[2]<at),key=lambda r:(r[2],r[0]))
            end = run[2]
            if end not in maps:
                stations, held = snapshot(db,panel,notes,run)
                pins = [dict(camp) for camp in roster]
                sites.map_stations(pins,stations,end,None)
                maps[end] = dict(stations=stations,pins=pins,held=held)
            plans.append((end,i,stamp(t)+"Z",str(local.date()),local.hour))
    result = subprocess.run(["node","-e",BROWSER],cwd=HERE,check=True,timeout=60,
                            input=json.dumps(dict(maps=maps,plans=plans)).encode(),stdout=subprocess.PIPE)
    rows = []
    for (end,i,utc,_,_), (mark,other) in zip(plans,json.loads(result.stdout),strict=True):
        m = maps[end]
        s = m["pins"][i]
        def km(k):
            return distance((s["lat"],s["lon"]),(panel[k]["lat"],panel[k]["lon"]))
        first = s["nearest_recent"]
        blocked = m["held"] and km(RESERVED)<=max(50,km(first))
        require(mark==clock.PRESET[panel[first]["agency"]] and first not in SKIP, "Auto changed")
        if other:
            require(other not in SKIP and other!=first and notes[other]==["pass"] and km(other)<=50,
                    "Invalid extra reference")
        rows.append(dict(camp=i, hour=datetime.fromisoformat(utc[:-1]), auto=mark,
                         blocked=blocked, first=first, km=km(first), coastal=notes[first]==["pass"],
                         other=other, other_km=km(other) if other else None))
    require(len(rows)==1280 and len({(r["camp"],r["hour"]) for r in rows})==1280, "Changed targets")
    return rows


def availability(db,panel,files,rows):
    hours = {r["hour"] for r in rows}
    copies = defaultdict(lambda:defaultdict(lambda:defaultdict(set)))
    previous = {}
    for key,url,fetched,sha,info in files:
        raw = screen.payload(db,key,sha)
        packed, = db.execute("SELECT compressed FROM raw WHERE key=?",(key,)).fetchone()
        parsed,conflicts = collect.observation_receipt((key,fetched,url,packed,info),panel,previous,END)
        require(not conflicts and raw, "Conflicting reports in receipt")
        when = datetime.fromisoformat(fetched)
        for k,utc,speed,direction,gust in parsed:
            valid = datetime.fromisoformat(utc)
            hour = valid.replace(minute=0,second=0,microsecond=0)
            if hour in hours:
                require(k not in SKIP and valid<=when<END, "Check source or receipt clock")
                copies[k,hour,valid.minute][valid][when].add((speed,direction,gust))
    index, first = defaultdict(dict), {}
    for (k,h,m),versions in copies.items():
        state = clock.flag(versions,h+m*MINUTE)
        index[k,h][m] = state
        if state=="usable":
            receipts, = versions.values()
            require(len(set.union(*receipts.values()))==1, "Revised report needs separate review")
            first[k,h,m] = min(receipts)
    return index, first


def assign(r, radius, mode):
    if r["blocked"]:
        return None, "reserved"
    extra = r["other"] and r["other_km"]<=radius
    if mode=="extra" and not extra:
        return None,"not_offered"
    if extra and mode!="nearest":
        return r["other"], "alternative"
    if r["km"]>radius:
        return None,"distant"
    if not r["coastal"]:
        return None,"flagged"
    return r["first"],"nearest"


def match(index, first, k, hour, minute):
    event = hour+minute*MINUTE
    t = clock.trial(index.get((k,hour),{}),minute)
    selected = t["minute"]
    got = first[k,hour,selected] if selected is not None else None
    day = event+24*HOUR<END
    require(event+6*HOUR<END, "Incomplete six-hour follow-up")
    return dict(matched=got is not None, exact=t["exact"], stable=t["stable"], strict=t["strict"],
                by_six=got is not None and got<=event+6*HOUR, full_day=day,
                by_day=day and got is not None and got<=event+24*HOUR,
                **{reason:t["reason"]==reason for reason in clock.REASONS[1:]})


def summarize(panel, rows, index, first):
    choices, counts = [], []
    for radius in (10,25,50):
        for mode in ("nearest","card","extra"):
            eligible, losses = [], Counter()
            for r in rows:
                k,kind = assign(r,radius,mode)
                losses[kind] += 1
                if k:
                    eligible.append((r,k,clock.PRESET[panel[k]["agency"]]))
            basis = dict(radius_km=radius, mode=mode)
            choices.append(dict(**basis, planned=len(rows),
                **{k:losses[k] for k in ("reserved","not_offered","distant","flagged","nearest","alternative")},
                offered=len(eligible), camps=len({r["camp"] for r,k,m in eligible}),
                stations=len({k for r,k,m in eligible}),
                station_hours=len({(k,r["hour"]) for r,k,m in eligible}),
                minute_changed=sum(m!=r["auto"] for r,k,m in eligible)))
            for rule in RULES:
                totals = Counter()
                matched, places = set(), set()
                for r,k,m in eligible:
                    minute = dict(auto=r["auto"],fixed40=40,fixed45=45,reference=m)[rule]
                    outcome = match(index,first,k,r["hour"],minute)
                    baseline = match(index,first,k,r["hour"],r["auto"])
                    totals.update(outcome)
                    totals["gained"] += outcome["matched"] and not baseline["matched"]
                    totals["lost"] += baseline["matched"] and not outcome["matched"]
                    if outcome["matched"]:
                        matched.add((k,r["hour"]))
                        places.add(r["camp"])
                fields = ("matched","exact","strict","stable",*clock.REASONS[1:],
                          "by_six","full_day","by_day","gained","lost")
                counts.append(dict(**basis,rule=rule,offered=len(eligible),
                                   **{k:totals[k] for k in fields},
                                   matched_camps=len(places),matched_station_hours=len(matched)))
    return dict(choices=choices, matches=counts)


def run():
    require(digest((HERE/"meter_camps_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed design")
    roster = [s for s in weekly.profile(weekly.history.ROOT)["sites"] if weekly.rules.eligible(s)]
    require(len(roster)==32, "Changed starting camps")
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        panel,notes,files,runs = inventory(db)
        rows = references(db,panel,notes,runs,roster)
        index,first = availability(db,panel,files,rows)
    return summarize(panel,rows,index,first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--save",action="store_true",help="Only create missing aggregate tables")
    args = parser.parse_args()
    for name,rows in run().items():
        text = table(rows)
        path = HERE/"summary"/("meter_camps_"+name+".csv")
        if args.verify or args.save and path.exists():
            require(text==path.read_text(encoding="utf8"),"Changed "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(text)
        if name=="choices":
            print(text,end="")
