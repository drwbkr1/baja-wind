"""Offline availability checks for the CICESE coastal minute archive. No scoring."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
from hashlib import sha256
import io
import json
from math import isfinite
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import NamedTemporaryFile
from time import sleep
from urllib.request import Request, urlopen

import collect
from collect import require
from evaluate import distance
import station_screen

ROOT = collect.HOME.parent/"experiments"/"coastal-minutes-v1"
BASE = "https://redmar.cicese.mx"
CATALOG = BASE+"/meteoro/graph/datos_emmc_goes.php"
DOCUMENTATION = "51514c0d8827aab4e3490226465019f1b09533cede1b9f677735ad10da77f9a4"
DESIGN = "a71dc7f9f7afce6c8c5985525be3989d9b63eeb5b8b155b1572a8acf7046030c"
DAILY = "89e0e27a3b11d13c58e5e3d1374a31509c0ca3945895f4f275edf2a71e5aa07f"
# Data page labels and archive keys differ. Use the minute links on that page.
CHANNELS = ("BLAN","CSLB","ENSB","GROL","ICDN","LPAZ","LTON","SNFL","SNFV","SNQL","STRB")
INACTIVE = {"ICDN","LPAZ","LTON"}
PAIR = {"ENSB":"101","SNQL":"112"}
POSITIONS = {"ENSB":(31+50.894/60, -(116+37.067/60)),
             "SNQL":(30+29/60+4.23/3600, -(115+58/60+38.95/3600))}
DAYS = tuple(date(2026,10,5)+timedelta(days=n) for n in range(56))
WINDOWS = tuple(DAYS[i:i+3] for i in range(56) if i%7 in (0,3))
SLOTS = range(16*60,24*60)


def digest(raw):
    return sha256(raw).hexdigest()


def urls(key):
    require(key in CHANNELS and key not in INACTIVE, "Unexpected channel")
    base = BASE+"/DATOS/"+key+"/"
    years = {"BLAN":"2026","ENSB":"2023_2024_2025_2026"}.get(key,"2025_2026")
    return base+"Readme_"+key+"_"+years+".txt", base+"MIN/2026/"


def filename(key, day):
    return key+"-"+day.strftime("%y%m%d")+".dat"


def daily_url(key, day):
    require(key in PAIR and day in DAYS and day.weekday()<6, "Outside the minute study")
    return urls(key)[1]+filename(key, day)


def files():
    yield "catalog", CATALOG
    for key in CHANNELS:
        if key in INACTIVE:
            continue
        note, directory = urls(key)
        yield key+"-fields", note
        yield key+"-index", directory
    for mode in ("land","nearest"):
        yield "grid-"+mode,grid_url(mode)
    for window in WINDOWS:
        for day in window:
            for key in PAIR:
                yield filename(key, day), daily_url(key, day)


def listed(raw, key):
    names = re.findall(rb'href="([^"]+\.dat)"', raw)
    require(names and len(set(names))==len(names), "Missing or repeated file links for "+key)
    names = {s.decode("ascii") for s in names}
    require(all(re.fullmatch(key+r"-26[0-9]{4}\.dat",s) for s in names), "Unexpected archive key")
    return {day for day in DAYS if filename(key,day) in names}


def unpack(path, url):
    record = json.loads(gzip.decompress(path.read_bytes()))
    when = datetime.fromisoformat(record["received_utc"])
    require(when.tzinfo==timezone.utc and datetime(2026,11,30,tzinfo=timezone.utc)<=when<=datetime.now(timezone.utc)
            and record["url"]==url, "Unexpected URL or receipt clock")
    raw = record.pop("text").encode("latin-1")
    require(len(raw)==record["bytes"] and digest(raw)==record["sha256"], "Source digest mismatch")
    return raw,record


def capture(path, url):
    sleep(1)
    request = Request(url, headers={"User-Agent":"BajaWind/1.0 (private research availability study)"})
    with urlopen(request,timeout=35) as response:
        require(response.status==200 and response.geturl()==url, "Unexpected provider response")
        raw = response.read(1000001)
        require(0<len(raw)<=1000000 and int(response.headers.get("Content-Length",len(raw)))==len(raw),
                "Unexpected report size")
    record = dict(url=url,received_utc=datetime.now(timezone.utc).isoformat(),bytes=len(raw),
                  sha256=digest(raw),text=raw.decode("latin-1"))
    publish(path,gzip.compress(json.dumps(record).encode(),mtime=0))


def publish(path, data):
    # Publish only a complete file. Hard links fail if another acquisition won the race.
    handle = NamedTemporaryFile(dir=path.parent,delete=False)
    tmp = Path(handle.name)
    try:
        with handle:
            handle.write(data)
        path.hardlink_to(tmp)
    finally:
        tmp.unlink()


def source(folder, fetch=False, coverage_only=False):
    plan = Path(__file__).with_name("coastal_minutes_design.md").read_text(encoding="utf-8")
    require(digest(plan.encode())==DESIGN, "Study design changed")
    if fetch:
        folder.mkdir(exist_ok=True,parents=True)
    receipts, payloads = {}, {}
    for name,url in files():
        if name=="grid-land":
            docs = [payloads[k] for k in sorted(payloads) if k=="catalog" or k.endswith("-fields")]
            require(digest(b"\x00".join(docs))==DOCUMENTATION, "Review changed catalog or instrument notes")
        if coverage_only and name.startswith("grid-"):
            continue
        path = folder/(name+".json.gz")
        if fetch and not path.exists():
            capture(path,url)
        raw,record = unpack(path,url)
        if name=="catalog":
            require(all((b"/DATOS/"+k.encode()+b"/") in raw for k in CHANNELS)
                    and b"Datos en GMT" in raw, "Check catalog and time reference")
        elif name.endswith("-index"):
            key = name[:4]
            days = listed(raw,key)
            if key in PAIR:
                require(len(days)==len(DAYS), "Review new gaps before sampling")
        elif name.endswith("-fields"):
            require(b"16." in raw and b"17." in raw and b"viento" in raw.lower(),
                    "Check channel documentation")
        elif name.endswith(".dat"):
            require(b"<html" not in raw.lower(), "Unexpected daily file")
        receipts[name],payloads[name] = record,raw
        if fetch and len(receipts)%10==0:
            print("Private receipts checked",len(receipts),file=sys.stderr,flush=True)
    daily = {k:v["sha256"] for k,v in receipts.items() if k.endswith(".dat")}
    require(digest(json.dumps(daily,sort_keys=True).encode())==DAILY, "Review changed daily reports")
    return payloads,receipts


def number(raw, limit, inclusive=False):
    value = float(raw)
    if value != value:
        return None,"missing"
    if not isfinite(value) or value < 0 or value > limit or (not inclusive and value==limit):
        return None,"range"
    return value,None


def minutes(raw, key, day):
    """Return time masks only. No mean speeds, unit conversions or forecast matching."""
    expected = PAIR[key]
    seen, conflicts, stats = {}, set(), Counter()
    for line in raw.decode("ascii").splitlines():
        if not line.strip():
            continue
        cells = line.split()
        require(len(cells)==26 and cells[6]==expected, "Unexpected schema or instrument")
        stamp = datetime(*map(int,cells[:6]))
        require(stamp.date()==day and stamp.second==0, "Unexpected day or seconds")
        minute = stamp.hour*60+stamp.minute
        stats["rows"] += 1
        if minute not in SLOTS:
            continue
        speed, reason = number(cells[16],100)
        direction, flag = number(cells[15],360,True)
        if reason:
            stats["speed_"+reason] += 1
        if flag:
            stats["direction_"+flag] += 1
        value = speed, direction
        if minute in seen:
            stats["repeats"] += 1
            if seen[minute]!=value:
                conflicts.add(minute)
        else:
            seen[minute] = value
    require(stats["rows"]>0, "Empty daily file")
    valid = {t:v for t,v in seen.items() if t not in conflicts and v[0] is not None}
    stats.update(slots_seen=len(seen), conflicts=len(conflicts), zeros=sum(v[0]==0 for v in valid.values()))
    if len(valid)>=60 and len({v[0] for v in valid.values()})==1:
        stats["flat"] = 1
        valid.clear()
    return dict(speed=set(valid), both={t for t,v in valid.items() if v[1] is not None}, stats=stats)


def hours(mask, cutoff):
    if cutoff=="minute_zero":
        return sum(t in mask for t in SLOTS if t%60==0)
    counts = Counter(t//60 for t in mask)
    return sum(n>=cutoff for n in counts.values())


def counts(days, field, cutoff):
    rows = []
    for window in WINDOWS:
        common_minutes = 0
        shared, by_site = [], {k:[] for k in PAIR}
        for day in window:
            masks = {k:days[k,day][field] for k in PAIR}
            for k,mask in masks.items():
                by_site[k].append(hours(mask,cutoff))
            common = set.intersection(*masks.values())
            common_minutes += len(common)
            shared.append(hours(common,cutoff))
        rows.append(dict(start=window[0].isoformat(),field=field,rule=cutoff,
                         individual=by_site,common=shared,common_minutes=common_minutes,passed=min(shared)>=6))
    return rows


def support_table(results):
    for field in ("speed","both"):
        for cutoff in (45,30,60,"minute_zero"):
            rows = [r for r in results if r["field"]==field and r["rule"]==cutoff]
            require([r["start"] for r in rows]==[w[0].isoformat() for w in WINDOWS], "Incomplete windows")
            yield dict(field=field,rule=cutoff,available_minutes=sum(r["common_minutes"] for r in rows),
                       possible_minutes=len(SLOTS)*3*len(rows),possible_hours=8*3*len(rows),
                       **{k+"_hours":sum(sum(r["individual"][k]) for r in rows) for k in PAIR},
                       simultaneous_hours=sum(sum(r["common"]) for r in rows),
                       days_at_least_six=sum(n>=6 for r in rows for n in r["common"]),
                       windows=sum(r["passed"] for r in rows),possible=len(rows),
                       without_first_week=sum(r["passed"] for r in rows[2:]),
                       possible_without_first_week=len(rows)-2)


def index_table(payloads):
    for key in CHANNELS:
        status = "inactive" if key in INACTIVE else "wind_inactive" if key=="SNFL" else (
            "check_fields" if key=="GROL" else "minute_screen" if key in PAIR else "partial_listing")
        days = None if key in INACTIVE else listed(payloads[key+"-index"],key)
        yield dict(channel=key,screen=status,listed_dates="" if days is None else len(days),
                   listed_windows="" if days is None else sum(set(w)<=days for w in WINDOWS))


def grid_url(mode):
    from urllib.parse import urlencode
    require(mode in ("land","nearest"), "Unexpected selection")
    # Public catalog positions only. No weather fields requested.
    return collect.RUNS+"?"+urlencode(dict(
        latitude=",".join(str(round(p[0],7)) for p in POSITIONS.values()),
        longitude=",".join(str(round(p[1],7)) for p in POSITIONS.values()),
        models="ecmwf_ifs", run="2026-12-14T12:00", forecast_hours=1,cell_selection=mode,timezone="GMT"))


def geography(payloads):
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        panel,held,old = station_screen.inputs(db)
        _,cells = station_screen.positions(db,panel,held,old)
    mapped = {}
    for mode in ("land","nearest"):
        records = json.loads(payloads["grid-"+mode])
        for i,((k,xy),r) in enumerate(zip(POSITIONS.items(),records,strict=True)):
            loc = r["latitude"],r["longitude"]
            require(r.get("location_id",0)==i and distance(xy,loc)<40 and "hourly" not in r,
                    "Unexpected metadata response")
            mapped.setdefault(k,{})[mode] = loc
    for k,xy in POSITIONS.items():
        km,neighbor = min((distance(xy,(panel[s]["lat"],panel[s]["lon"])),s) for s in cells)
        mapped[k].update(closest=neighbor,km=km,land_matches=sorted(s for s in cells if cells[s]==mapped[k]["land"]))
    return dict(positions=mapped, separation_km=distance(*POSITIONS.values()),
                archive_receipts=station_screen.RECEIPTS,held=sorted(held))


def table(rows):
    rows = list(rows)
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def analyze(folder=ROOT, fetch=False, coverage_only=False):
    payloads,receipts = source(folder,fetch,coverage_only)
    days,stats = {},{k:Counter() for k in PAIR}
    for window in WINDOWS:
        for day in window:
            for k in PAIR:
                name = filename(k,day)
                try:
                    result = minutes(payloads[name],k,day)
                except (ValueError,IndexError) as exc:
                    raise ValueError("Review schema or values in "+name) from exc
                days[k,day] = result
                stats[k].update(result["stats"])
    results = [r for field in ("speed","both") for cutoff in (45,30,60,"minute_zero")
               for r in counts(days,field,cutoff)]
    code = ("coastal_minutes.py","station_screen.py","collect.py","quality.py","evaluate.py",
            "acquire.py","prospective.py")
    return dict(design_sha256=DESIGN,code_sha256={f:digest(Path(__file__).with_name(f).read_bytes()) for f in code},
                receipts=receipts,geography=None if coverage_only else geography(payloads),
                diagnostics=stats,windows=results,
                inventory=list(index_table(payloads)),support=list(support_table(results)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="Fetch missing files for the fixed private screen")
    parser.add_argument("--coverage-only",action="store_true",help="Skip grid requests and local station archive")
    parser.add_argument("--save",action="store_true",help="Save a private receipt and coverage report")
    parser.add_argument("--csv",choices=("inventory","support"),help="Print only an aggregate CSV")
    args = parser.parse_args()
    result = analyze(ROOT,args.fetch,args.coverage_only)
    if args.save:
        raw = json.dumps(result,sort_keys=True,allow_nan=False,indent=2).encode()
        path = ROOT/("review-"+digest(raw)[:16]+".json")
        if not path.exists():
            publish(path,raw)
        require(path.read_bytes()==raw,"Report differs from saved copy")
    if args.csv:
        print(table(result[args.csv]),end="")
    else:
        print("Listing upper bounds. Empty fields are inactive channels.")
        print(table(result["inventory"]),end="")
        print("Common GMT minutes. Availability only, without scoring wind.")
        print(table(result["support"]),end="")


if __name__=="__main__":
    main()
