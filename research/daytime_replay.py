"""Receipt-aware replay of the travel-day Daytime comparison on December files."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from math import isclose
import subprocess

from collect import require
import daybreak
from daybreak import HERE, HOUR, digest, distance, offset, stamp, stay, table

DESIGN = "af9f2390f26a742b24537342f253e11f97e5f39c88ad14c28ebffc26aed21296"
TIMES = ("10:30","12:00","15:00")
OUTPUT = HERE/"summary"/"daytime_replay.csv"

# Reopen the original saved decision directly at each clock time. Keep all
# intermediate forecasts and plans in memory and use no browser storage.
REPLAY = """
const assert=require('node:assert/strict'),P=require('./planner.js'),W=require('./wind.js');
const S=require('./setup_range.js'),{sites,runs,trips}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const models=new Map();
function model(i,t){
  const k=i+'-'+t;
  if(!models.has(k))models.set(k,W.build(runs[i],sites,t));
  return models.get(k);
}
const checks=trips.map(({origin,target,radius,index,times})=>{
  const issued=Date.parse(runs[index].fetched),home=sites.find(s=>s.id===origin);
  const p=P.issue(sites,model(index,issued),{origin,radius,days:5},issued);
  assert(P.valid(p)&&p.kind==='move'&&p.target===target);
  return times.map(now=>{
    if(now>=Date.parse(runs.at(-1).init)+18*3600000)return {state:'outside'};
    const i=runs.findLastIndex(r=>r&&Date.parse(r.fetched)<=now);
    const live=model(i,now);
    if(live.warning)return {state:'expired',i};
    if(i===index)return {state:'same',i};
    const entry=P.assess({plan:p,checked:p.init},sites,live,now).entry;
    const r=P.checkMove(entry,sites,live,now,undefined,home);
    assert.equal(r.state,'remaining');
    const copy=JSON.stringify([entry,r]);
    const replay=S.morningReplay(entry,sites,runs[i],live,now,r);
    assert.equal(JSON.stringify([entry,r]),copy);
    if(r.review){assert.equal(replay,null);return {state:'warning',i}}
    const early=r.current.high-r.current.stay;
    return {i,early,...(replay||{state:'unavailable'})};
  });
});
process.stdout.write(JSON.stringify(checks));
"""


def warning(before, after, start):
    """The opening can leave only part of the first daytime window ahead."""
    previous = False
    for i in range(start,113):
        severe = before[i]-after[i]>=30 and after[i]<40
        if previous and severe:
            return True
        previous = severe
    for first in range(9,120,24):
        lo,hi = max(start,first),first+8
        if hi-lo<3:
            continue
        a,b = (sum(v[lo:hi])/(hi-lo) for v in (before,after))
        if a-b>=20 and b<60:
            return True
    return False


def remaining(scores, start):
    return sum(scores[i]>=80 for i in range(120) if i>=start and 9<=i%24<17)


def on_dates(run, site, first):
    # A 12 UTC update can start after local midnight. Mark the missing night
    # explicitly and require coverage of every daytime slot on the five dates.
    lead,part = divmod(first+offset(site)-stamp(run["init"]),HOUR)
    require(not part and lead>-9 and lead+120<=run["hours"], "Missing daytime coverage")
    grid = run["data"][site["id"]]
    # Lead zero has no preceding gust interval. It is before dawn in this archive.
    return [None if i<=0 else daybreak.hourly(grid["speed"][i],grid["gust"][i],5,15)
            for i in range(lead,lead+120)]


def verify(original, row, now, pair, runs):
    state = row["state"]
    if now>=stamp(runs[-1]["init"])+18*HOUR:
        require(state=="outside", "Study end")
        return
    i = max(i for i,f in enumerate(runs) if f and stamp(f["fetched"])<=now)
    require(i==row["i"] and i>=original["index"],"Changed receipt order")
    fc = runs[i]
    if now>=stamp(fc["init"])+24*HOUR or i==original["index"]:
        require(state==("same" if now<stamp(fc["init"])+24*HOUR else "expired"),"Wrong issue status")
        return
    date = datetime.strptime(original["date"],"%b %d, %Y")
    grid = tuple((s["state"],stay.point(fc,s["id"])) for s in pair)
    saved = runs[original["index"]]
    require(grid[0][1]!=grid[1][1] and all(stay.point(saved,s["id"])==point
            for s,(_,point) in zip(pair,grid,strict=True)),"Changed weather cells")
    prior = daybreak.hours(saved,pair[1],date)
    home,away = [on_dates(fc,s,date) for s in pair]
    starts = [date+offset(s) for s in pair]
    if warning(prior,away,(now-starts[1])//HOUR):
        require(state=="warning","Missed wind review")
        return
    a,b = [h+bool(part) for h,part in (divmod(now-t,HOUR) for t in starts)]
    require(remaining(away,b)-remaining(home,a)==row["early"],"Wrong available advantage")
    edge = min(starts)+9*HOUR
    require(now>edge,"Expected an opening after the cutoff")
    if stamp(fc["fetched"])>edge:
        require(state=="late","Receipt after first 9 AM")
        return
    if warning(prior,away,(edge-starts[1])//HOUR):
        require(state=="unavailable","Should omit earlier warning")
        return
    require(state=="available" and daybreak.EPOCH+timedelta(milliseconds=row["at"])==edge,"Wrong cutoff")
    expected_clocks = [dict(state=s["state"],hour=(edge-t)//HOUR) for s,t in zip(pair,starts,strict=True)]
    require(row["clocks"]==expected_clocks,"Wrong time zone")
    km = distance(*[(s["lat"],s["lon"]) for s in pair])
    _,expected = daybreak.calculate(home,away,km)
    expected["worstDate"] = (date+timedelta(days=expected.pop("index"))).strftime("%b %d, %Y").replace(" 0"," ")
    m = row["morning"]
    require(set(m)==set(expected) and all(isclose(m[k],v,abs_tol=1e-9) if isinstance(v,float)
            else m[k]==v for k,v in expected.items()),"Daytime comparison changed")
    row["window"] = (i,grid,date)


def summarize(rows):
    c = Counter()
    windows, conflicts = set(),set()
    for original,row in rows:
        c[row["state"]] += 1
        missed = bool(original.get("morning",{}).get("misses"))
        c["prior_short"] += missed
        if row["state"]!="available":
            continue
        windows.add(row["window"])
        short = bool(row["morning"]["misses"])
        c["short"] += short
        c["same_short"] += missed and short and original["update"]==row["i"]
        if short and row["early"]>=5:
            c["with_hours"] += 1
            conflicts.add(row["window"])
    states = ("outside","expired","same","warning","late","unavailable","available")
    require(sum(c[k] for k in states)==len(rows),"Missing decision")
    return dict(moves=len(rows), **{k:c[k] for k in (*states,"short","with_hours","prior_short","same_short")},
                windows=len(windows),conflict_windows=len(conflicts))


def run():
    require(digest((HERE/"daytime_replay_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed later opening design")
    prior = daybreak.run()
    require(table(prior["summary"])==(HERE/"summary/daybreak.csv").read_text(encoding="utf8"),
            "Original morning results changed")
    source,manifest = stay.inputs()
    require(manifest==prior["files"],"Changed forecast files")
    sites = {s["id"]:s for s in source["sites"]}
    trips = []
    for r in prior["cases"]:
        date = datetime.strptime(r["date"],"%b %d, %Y")+offset(sites[r["origin"]])
        times = [date+timedelta(hours=int(t[:2]),minutes=int(t[3:])) for t in TIMES]
        trips.append(dict(times=[(t-daybreak.EPOCH)//timedelta(milliseconds=1) for t in times],
                          **{k:r[k] for k in ("origin","index","target","radius")}))
    output = subprocess.check_output(["node","-e",REPLAY],cwd=HERE,timeout=120,
                                     input=json.dumps(dict(**source,trips=trips),allow_nan=False).encode())
    groups = {(radius,t):[] for radius in stay.RADII for t in TIMES}
    for original,trip,checks in zip(prior["cases"],trips,json.loads(output),strict=True):
        pair = [sites[original[k]] for k in ("origin","target")]
        for t,ms,row in zip(TIMES,trip["times"],checks,strict=True):
            verify(original,row,daybreak.EPOCH+timedelta(milliseconds=ms),pair,source["runs"])
            groups[original["radius"],t].append((original,row))
    return [dict(radius_km=radius,origin_time=t,**summarize(rows)) for (radius,t),rows in groups.items()]


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--save",action="store_true")
    args = parser.parse_args()
    text = table(run())
    if args.verify or args.save and OUTPUT.exists():
        require(text==OUTPUT.read_text(encoding="utf8"),"Changed replay counts")
    elif args.save:
        with OUTPUT.open("x",encoding="utf8",newline="") as f:
            f.write(text)
    print(text,end="")
