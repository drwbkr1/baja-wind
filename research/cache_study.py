"""Which forecast changes did the live campsite cache miss? Read-only inputs, no station outcomes."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta
import json
import sqlite3
import subprocess

from beach_change import eligible
from camp_history import read_late
from collect import require
from outlook import digest
from paired_errors import table
import repeat_study as replay
import sites
from stability import save

HERE = replay.HERE
PLAN = "b71fc2b5c681ef116215e95fe6e8eb42c3bd0f083d5fb91a87af40893ec2b383"
RECOVERED = "ff8ad84a46a4e41f437b583dbdaa899f480debf61bcf5f66db30278d3f11ad86"
HOUR = timedelta(hours=1)
SLOTS = replay.SLOTS


def gaps(start, end, intervals):
    """Complement of the union of receipt-to-expiry windows within [start, end)."""
    require(end>start,"Empty coverage interval")
    cursor = start
    result = []
    for a,b in sorted(intervals):
        require(a<b,"Invalid forecast window")
        if a>=end:
            break
        if a>cursor:
            result.append((cursor,a))
        cursor = max(cursor,b)
        if cursor>=end:
            break
    if cursor<end:
        result.append((cursor,end))
    return result


def continuity(live):
    start = SLOTS[0]+6*HOUR
    end = replay.stamp(live[-1]["fetched"])
    intervals = [(replay.stamp(run["fetched"]),t+24*HOUR)
                 for t,run in zip(SLOTS,live,strict=True) if run]
    missing = gaps(start,end,intervals)
    duration = [int((b-a).total_seconds()) for a,b in missing]
    db_path = (sites.DATA/"archive"/"wind.sqlite3").resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(db_path,uri=True)) as conn:
        conn.execute("BEGIN")
        starts = [datetime.fromisoformat(s) for s, in conn.execute(
            "SELECT started_utc FROM collection_runs WHERE started_utc>=? AND started_utc<? ORDER BY started_utc",
            (start.isoformat(),end.isoformat()))]
        station = {datetime.fromisoformat(k[4:]):datetime.fromisoformat(receipt)
                   for k,receipt in conn.execute("SELECT key,fetched_utc FROM raw WHERE key LIKE 'ifs/%'")}
    absent = [t for t,f in zip(SLOTS,live,strict=True) if not f]
    no_start = [t for t in absent if not any(t+6*HOUR<=s<t+18*HOUR for s in starts)]
    station_late = [t for t in absent if t in station and t+18*HOUR<=station[t]<=end]
    summary = dict(issues=len(live),original=len(intervals),absent=len(absent),
                   absent_without_station_start=len(no_start),absent_station_fetched_later=len(station_late),
                   interval_seconds=int((end-start).total_seconds()),gaps=len(duration),
                   uncovered_seconds=sum(duration),longest_seconds=max(duration,default=0))
    return summary,[(a.isoformat(),b.isoformat()) for a,b in missing]


def inputs():
    require(digest((HERE/"cache_design.md").read_text(encoding="utf8").encode())==PLAN,"Changed plan")
    source,manifest = replay.inputs()
    runs,late = [],{}
    for t,run in zip(SLOTS,source["runs"],strict=True):
        if run:
            runs.append(dict(init=run["init"],grids=run["data"],original=True))
            continue
        record = read_late(sites.ROOT,source["sites"],t)
        if record:
            late[record["init"]] = record["receipts"]
            runs.append(dict(init=record["init"],grids=record["grids"],original=False))
        else:
            runs.append(None)
    return source,manifest,runs,late


def daily(grid,start):
    require(0<=start and start+120<=len(grid["speed"]),"Outside forecast horizon")
    result = []
    for k in range(start,start+120,24):
        scores = []
        for j in range(k+9,k+17):
            speed,gust = grid["speed"][j]/1.609344,grid["gust"][j]/1.609344
            scores.append(100-min(75,5*max(0,speed-5))-min(25,max(0,gust-15)))
        result.append((sum(scores)/8,sum(s>=80 for s in scores)))
    return result


def paired(index,pool,left,right):
    """The same forecast point and local date can represent several camps."""
    seen = set()
    later = SLOTS[index]
    date = later.replace(hour=0)+timedelta(days=2)
    for site in pool:
        key = site["id"]
        grids = [r["grids"][key] for r in (left,right)]
        a,b = [(g["lat"],g["lon"]) for g in grids]
        require(a==b,"Inspect a changed model point before comparing")
        group = (site["state"],a)
        if group in seen:
            continue
        seen.add(group)
        midnight = date+replay.offset(site)
        days = [daily(g,(midnight-t)//HOUR) for g,t in zip(grids,(SLOTS[index-1],later))]
        yield dict(index=index,id=key,state=site["state"],first=midnight.isoformat()+"Z",days=days)


def changes(row):
    before,after = row["days"]
    score = abs(sum(d[0] for d in before)-sum(d[0] for d in after))/5
    hours = abs(sum(d[1] for d in before)-sum(d[1] for d in after))
    drop = any(a[0]-b[0]>=20 and b[0]<60 for a,b in zip(before,after,strict=True))
    return score,hours,drop


def summarize(runs,cases):
    for hour in (None,0,12):
        expected = [i for i in range(1,len(SLOTS)) if hour is None or SLOTS[i].hour==hour]
        available = [i for i in expected if runs[i] and runs[i-1]]
        live = {i for i in available if runs[i]["original"] and runs[i-1]["original"]}
        for label,indices in (("original",live),("historical",set(available)-live),("combined",set(available))):
            values = [changes(r) for r in cases if r["index"] in indices]
            def mean(k):
                return sum(v[k] for v in values)/len(values) if values else ""
            yield dict(later_utc="all" if hour is None else f"{hour:02}",sample=label,
                       expected=len(expected),unavailable=len(expected)-len(available),
                       pairs=len(indices),point_windows=len(values),mean_abs_daytime=mean(0),
                       mean_abs_hours=mean(1),daily_drops=sum(v[2] for v in values))


def timeline(stats,missing,runs):
    """Only aggregate coverage and issue times, no site or decision information."""
    start = SLOTS[0]+6*HOUR
    x = lambda t: 56+930*(t-start).total_seconds()/stats["interval_seconds"]
    intervals = [(datetime.fromisoformat(a),datetime.fromisoformat(b)) for a,b in missing]
    longest = max(intervals,key=lambda ab:ab[1]-ab[0])
    def length(seconds):
        hours,minutes = divmod(seconds//60,60)
        return f"{hours} h {minutes} min"
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1042 380" role="img" aria-labelledby="title desc">',
             '<title id="title">Campsite forecast coverage in December 2026</title>',
             f'<desc id="desc">{stats["original"]} of {stats["issues"]} runs in the original cache. '
             f'{stats["gaps"]} gaps totaling {length(stats["uncovered_seconds"])} with no current file. '
             f'Longest gap {length(stats["longest_seconds"])}.</desc>',
             '<defs><pattern id="gap" width="9" height="9" patternUnits="userSpaceOnUse">',
             '<rect width="9" height="9" fill="#fbe5c7"/><path d="M0 9L9 0" stroke="#cc7938" stroke-width="2"/>',
             '</pattern></defs><rect width="1042" height="380" rx="14" fill="#fbfaf4"/>',
             '<g font-family="Arial, sans-serif" fill="#153e3c">',
             '<text x="44" y="43" font-weight="bold" font-size="26">When could the cache support new plans?</text>',
             '<text x="44" y="73" font-size="17">December 2026 · UTC · One mark per run at its scheduled eligibility time</text>',
             '<g font-size="16"><circle cx="55" cy="111" r="7" fill="#116b64"/>',
             '<text x="72" y="117">Original file</text><circle cx="233" cy="111" r="7" fill="none" stroke="#a94e16" stroke-width="2.5"/>',
             '<text x="250" y="117">Recovered later</text><rect x="466" y="103" width="30" height="16" fill="#116b64"/>',
             '<text x="505" y="117">Usable file</text><rect x="700" y="103" width="30" height="16" fill="url(#gap)"/>',
             '<text x="740" y="117">No current file</text></g>']
    for day in range(18,30):
        pos = x(datetime(2026,12,day))
        parts.append(f'<path d="M{pos:.2f} 140v97" stroke="#b6c9c3"/>'
                     f'<text x="{pos:.2f}" y="259" text-anchor="middle" font-size="16">{day}</text>')
    for t,r in zip(SLOTS,runs,strict=True):
        color = '#116b64' if r else '#a94e16'
        parts.append(f'<circle cx="{x(t+6*HOUR):.2f}" cy="158" r="7" stroke="{color}" '
                     f'stroke-width="2.5" fill="{color if r else "#fbfaf4"}"/>')
    parts.append('<rect x="56" y="184" width="930" height="40" fill="#116b64"/>')
    for a,b in intervals:
        parts.append(f'<rect x="{x(a):.2f}" y="184" width="{x(b)-x(a):.2f}" height="40" fill="url(#gap)"/>')
    mid = sum(x(t) for t in longest)/2
    parts.extend([f'<rect x="{mid-102:.2f}" y="188" width="204" height="32" rx="5" fill="#fff7eb"/>',
                  f'<text x="{mid:.2f}" y="210" font-size="16" text-anchor="middle" fill="#723512" font-weight="bold">'
                  f'{length(stats["longest_seconds"])} gap</text>',
                  f'<text x="44" y="304" font-size="20" font-weight="bold">{stats["gaps"]} gaps · '
                  f'{length(stats["uncovered_seconds"])} without a current forecast</text>',
                  '<text x="44" y="334" font-size="16">Coverage starts when the final batch arrives and ends 24 hours after model initialization.</text>',
                  '<text x="44" y="358" font-size="16">This assumes immediate use. A late reload or a failed update could extend the interruption.</text>',
                  '</g></svg>'])
    return "\n".join(parts)+"\n"


def run():
    source,manifest,runs,late = inputs()
    stats,missing = continuity(source["runs"])
    stats["research_only"] = len(late)
    pool = [s for s in source["sites"] if eligible(s)]
    require(len(pool)==32,"Unexpected eligibility")
    cases = [r for i in range(1,len(runs)) if runs[i] and runs[i-1]
             for r in paired(i,pool,runs[i-1],runs[i])]
    result = subprocess.run(["node","cache_study.js"],cwd=HERE,check=True,timeout=120,
                            input=json.dumps(dict(runs=runs,cases=cases)).encode(),stdout=subprocess.PIPE)
    require(int(result.stdout)==len(cases)*10,"Incomplete score verification")
    tables = {"cache_coverage.csv":table([stats]),"cache_changes.csv":table(list(summarize(runs,cases))),
              "cache_timeline.svg":timeline(stats,missing,source["runs"])}
    record = dict(plan=PLAN,roster=replay.gulf.NEW[0],original=manifest,late=late,coverage=stats,
                  missing=missing,cases=cases,verified_days=int(result.stdout))
    return tables,record


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    tables,record = run()
    if args.verify:
        require(digest(json.dumps(record["late"],sort_keys=True).encode())==RECOVERED,
                "Different historical receipts")
    for name,content in tables.items():
        if args.verify:
            require((HERE/"summary"/name).read_text(encoding="utf8")==content,"Changed "+name)
        if name.endswith(".csv"):
            print(content,end="")
    if args.save:
        folder = sites.DATA/"experiments"/"cache-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private evidence",save(folder,record).name,record["verified_days"],"daily checks")
