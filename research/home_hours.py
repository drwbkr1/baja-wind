"""Replay the saved-drive home screen on a fixed travel-day issue."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
import subprocess

from collect import require
import departure_study as study
from departure_study import HERE, digest, local, warn
from evaluate import distance
from paired_errors import table

DESIGN = "aa1fbfce56d66c053f3849f7bd36877d6fb4019608b045eb3579fd9affb2dedb"
TIMES = ("08:00","10:30","12:00","12:01","15:00")
OUTPUT = HERE/"summary"/"home_hours.csv"
HOUR = timedelta(hours=1)

# Plans and site identifiers stay in memory. Only send the 28 original moves.
REPLAY = """
const P=require('./planner.js'), W=require('./wind.js'), S=require('./setup_range.js');
const {frame}=require('./stability.js'),assert=require('node:assert/strict');
const {sites,weeks,moves}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const results=moves.map(({week,offset,origin,target,times})=>{
  const runs=weeks[week].slice(offset,offset+7);
  const frames=runs.map(r=>frame(sites,r,10));
  const p=P.issue(sites,frames[0].model,{origin,days:5,wait:2},frames[0].clock);
  assert.equal(p.kind,'move');
  assert.equal(p.target,target);
  const home=sites.find(s=>s.id===origin),dest=sites.find(s=>s.id===target);
  let entry={plan:p,checked:p.init};
  for(const {model,clock} of frames)entry=P.assess(entry,sites,model,clock).entry;
  const before=JSON.stringify(entry);
  let morning;
  const checks=times.map(when=>{
    const now=Date.parse(when), last=runs[6];
    const {model,clock}=frame(sites,last,10,(now-Date.parse(last.init))/3600000);
    assert.equal(clock,now);
    assert.equal(W.local(now,dest.state).date,p.dates[2]);
    const status=P.assess(entry,sites,model,now);
    const saved=P.savedTrip(status,model,now,home);
    assert(saved.checkDrive);
    const r=P.checkMove(entry,sites,model,now,undefined,home);
    const hint=S.departureHours(r);
    const forecast={...last,fetched:new Date(model.fetched).toISOString()};
    const replay=S.morningReplay(entry,sites,forecast,model,now,r);
    if(when===times[0]){
      morning=r.morning;
      assert.equal(replay,null);
      assert.equal(!!morning,!!hint);
    }else if(hint){
      assert.equal(replay.state,'available');
      assert.deepEqual(replay.morning,morning);
    }else assert.equal(replay,null);
    assert.equal(r.state,'remaining');
    assert.equal(!!hint,!saved.reference);
    assert.equal(JSON.stringify(entry),before);
    if(!hint){assert.equal(status.state,'worse');return null}
    return {stay:r.current.stay,counts:r.setups.map(t=>[t.hour,t.latest]),hint};
  });
  return checks;
});
process.stdout.write(JSON.stringify(results));
"""


def verify(check, run, pair, now):
    """Recompute both endpoints, including the exact cutoff, from raw hourly winds."""
    init = datetime.fromisoformat(run["init"])
    require(init+10*HOUR <= now < init+24*HOUR, "Issue unavailable")
    dates = [init.date()+timedelta(days=i) for i in range(3)]
    totals, daily, calendars = [], [], []
    for site in pair:
        grid = run["data"][site["id"]]
        points = {}
        for lead in range(96):
            utc = init+lead*HOUR
            t = local(utc,site)
            if t.date() in dates and 9 <= t.hour < 17:
                points[t.date(),t.hour] = utc,warn.score(grid,lead)
        require(len(points)==24, "Missing daytime slot")
        calendars.append(points)
        daily.append([sum(points[d,h][1] for h in range(9,17))/8 for d in dates])
        totals.append([(d,h) for (d,h),(utc,v) in points.items() if utc>=now and v>=80])
    stay = len(totals[0])
    available = [[h,sum(d!=dates[0] or slot>=h for d,slot in totals[1])]
                 for h in range(9,18) if h==17 or calendars[1][dates[0],h][0]>=now]
    require(check["stay"]==stay and check["counts"]==available,"Wrong remaining hours")
    verdict = classify(stay, available)
    morning = all(c[dates[0],9][0]>=now for c in calendars)
    require(morning==(local(now,pair[1]).hour==8), "Wrong morning coverage")
    if morning:
        a,b = daily
        changes = [y-x for x,y in zip(a,b)]
        km = distance(*[(s["lat"],s["lon"]) for s in pair])
        if (sum(a)/3>=80 or sum(b)/3<60 or sum(changes)/3<15+km/20 or
                sum(x>=10 for x in changes)<2 or min(changes)<-10):
            verdict["state"] = "daytime"
    require(verdict==check["hint"], "Wrong home message")
    return verdict


def classify(stay, counts):
    passes = [h for h,n in counts if n-stay >= 3]
    state = "short" if not passes else "enough" if 17 in passes else "conditional"
    return dict(state=state, need=3, least=counts[-1][1]-stay, best=counts[0][1]-stay,
                **({"cutoff":max(passes)} if state=="conditional" else {}))


def summarize(records):
    rows = []
    for i,label in enumerate(TIMES):
        counts = Counter()
        for row in records:
            if row is None:
                counts["warnings"] += 1
                continue
            r = row[i]
            counts["short" if r["best"]<3 else "conditional" if r["least"]<3 else "enough"] += 1
            counts["daytime_short"] += r["state"]=="daytime"
            counts["daytime_short_with_hours"] += r["state"]=="daytime" and r["best"]>=3
            if i:
                prev = row[i-1]
                counts["lost"] += prev["best"]>=3>r["best"]
                counts["gained"] += prev["best"]<3<=r["best"]
                counts["rose"] += r["best"]>prev["best"]
                counts["fell"] += r["best"]<prev["best"]
        rows.append(dict(local_time=label, moves=len(records),
                         **{k:counts[k] for k in ("warnings","short","conditional","enough")},
                         **{k:None if i else counts[k] for k in ("daytime_short","daytime_short_with_hours")},
                         **{k:counts[k] if i else None for k in ("lost","gained","rose","fell")}))
    return rows


def run():
    require(digest((HERE/"home_hours_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed home hours design")
    report = study.run()
    require(warn.table(report["counts"])==study.REPORT.read_text(encoding="utf8"),"Departure study changed")
    _, data, _ = warn.inputs()
    warn.load_extra(data)
    weeks = [week[0]["init"][:10] for week in data["weeks"]]
    sites = {s["id"]:s for s in data["sites"]}
    plans, expected = [], []
    for row in report["rows"]:
        if row["kind"]!="move":
            continue
        week, offset = weeks.index(row["week"]), study.DAYS.index(row["opening"])*2
        pair = [sites[row[k]] for k in ("origin","target")]
        run = data["weeks"][week][offset+6]
        init = datetime.fromisoformat(run["init"])
        times = []
        for label in TIMES:
            hour,minute = map(int,label.split(":"))
            possible = [init+k*HOUR+timedelta(minutes=minute) for k in range(14,24)]
            matches = [t for t in possible if local(t,pair[1]).hour==hour]
            require(len(matches)==1,"Ambiguous trip clock")
            times.append(matches[0])
        expected.append((row["alarm"],run,pair,times))
        plans.append(dict(week=week,offset=offset,origin=row["origin"],target=row["target"],
                          times=[t.isoformat() for t in times]))
    require(len(plans)==28 and len({(p["origin"],p["target"]) for p in plans})==11,"Changed routes")
    result = subprocess.check_output(["node","-e",REPLAY],cwd=HERE,timeout=120,
                                     input=json.dumps(dict(**data,moves=plans),allow_nan=False).encode())
    records = []
    for checks,(alarm,run,pair,times) in zip(json.loads(result),expected,strict=True):
        require(len(checks)==len(times) and all((c is None)==bool(alarm) for c in checks),"Warning mismatch")
        records.append(None if alarm else [verify(c,run,pair,t) for c,t in zip(checks,times,strict=True)])
    return summarize(records)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--save",action="store_true")
    args = parser.parse_args()
    text = table(run())
    if args.verify or args.save and OUTPUT.exists():
        require(text==OUTPUT.read_text(encoding="utf8"),"Changed home hours table")
    elif args.save:
        with OUTPUT.open("x",encoding="utf8",newline="") as f:
            f.write(text)
    print(text,end="")
