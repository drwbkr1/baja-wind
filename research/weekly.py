"""Collect private, write-once weekly campsite predictions from confirmed builds."""
from datetime import datetime,timedelta
import gzip
import json
from pathlib import Path
import re

import atlas_history as history
from atlas_history import encode,clock,stamp,read_time
from camp_history import publish
from collect import require
import outlook
from outlook import digest
import weekly_rules as rules

HERE = Path(__file__).resolve().parent
HOUR = timedelta(hours=1)
DATES = tuple(datetime(2027,1,11)+timedelta(weeks=i) for i in range(8))
LOCK = DATES[-1]+28*HOUR
SLOTS = ("opening","update")
FIELDS = ("id","state","lat","lon","kind","review","fee_status","shore","precision","coast","forecast_point")
PROFILE = "a53eae490182f2d9cf40a510d82a698c2439e7fe01338956d026d152e141b81f"
SOURCES = {
    "weekly_review.js":"55a365b647543729fec0e98b40cdc439412448113a411914138fdd7187fed8f9",
    "weekly_protocol.md":"4eeb2eb70de3bcd8bc4c9e74d2be3e4fabec6d0bb15faccd3fe6d3fdabb29911",
    "weekly_rules.py":"3c2aa5437e30c37abb5fa6126eca8d489852ef29af231d8502f7a687096391b0",
    "wind.js":"98e58f60cc49bbd0977492277fb4597eb5884e8754aeccc7a40e86799f495290",
    "planner.js":"5abf01f233e9ed30f138f92ad7dd603d59bcf265a92a5eb24820bfd975f9e497",
}


def root(folder):
    return folder.parent/"experiments"/"weekly-camps-v1"


def source(name,folder=HERE):
    data = (folder/name).read_text(encoding="utf8").encode()
    require(digest(data)==SOURCES[name],"Frozen source changed: "+name)
    return data


def once(path,data):
    try:
        publish(path,data)
    except FileExistsError:
        require(path.read_bytes()==data,"Cannot replace an existing weekly record")


def roster(rows):
    return [{k:r.get(k) for k in FIELDS} for r in rows]


def cells(run):
    return {k:[v["lat"],v["lon"]] for k,v in run["data"].items()}


def prepare(folder):
    # Freeze only research inputs. No station feed, HTML, field log or user plan.
    import sites
    import crossing_layer
    import road_gaps_layer
    fixed = root(folder)
    if (fixed/"ready.json").exists():
        profile(folder)
        return
    rows = sites.read_sites(folder/"campsites.csv")
    forecast = outlook.cached_issue(folder,rows,datetime(2026,12,31,12))
    layers = {}
    crossing_layer.attach(layers,folder,rows)
    road_gaps_layer.attach(layers,folder,rows)
    data = encode(dict(sites=roster(rows),cells=cells(forecast),layers=layers))
    require(digest(data)==PROFILE,"December cohort or road measurements changed")
    once(fixed/"profile.json",data)
    for name in SOURCES:
        once(fixed/name,source(name))
    now = clock()
    require(now<DATES[0]-12*HOUR,"Enrollment deadline has passed")
    once(fixed/"ready.json",encode(dict(prepared=stamp(now),profile=PROFILE,sources=SOURCES)))
    profile(folder)


def profile(folder):
    fixed = root(folder)
    ready = json.loads((fixed/"ready.json").read_bytes())
    require(ready["profile"]==PROFILE and ready["sources"]==SOURCES and
            read_time(ready["prepared"])<DATES[0]-12*HOUR,"Invalid enrollment")
    data = (fixed/"profile.json").read_bytes()
    require(digest(data)==PROFILE,"Cohort changed")
    for name in SOURCES:
        source(name,fixed)
    source("weekly_rules.py")
    source("weekly_protocol.md")
    return json.loads(data)


def slot(at):
    for monday in DATES:
        for i,name in enumerate(SLOTS):
            init = monday+12*i*HOUR
            if init+6*HOUR<=at<init+16*HOUR:
                return monday,name
    return None


def init_for(monday,name):
    return monday+12*SLOTS.index(name)*HOUR


def stem(monday,name):
    return monday.strftime("%Y%m%d")+"-"+name


def cache(folder,rows,init):
    targets,points,version = outlook.request_points(rows)
    file = folder/"forecasts"/(init.strftime("%Y%m%d_%H_")+version+".json.gz")
    raw = file.read_bytes()
    saved = json.loads(gzip.decompress(raw))
    grids = outlook.decode(saved,init,points)
    require(all(read_time(b["fetched"])>=init+6*HOUR for b in saved["batches"]),
            "Forecast batch predates release")
    run = outlook.project(rows,targets,saved,grids)
    return run,digest(raw)


def verified_build(folder,key):
    require(re.fullmatch(r"[0-9a-f]{32}",key),"Invalid build key")
    start,end = [history.read_event(folder/"builds"/(key+"."+event+".json"),key,event)
                 for event in ("start","finish")]
    require(end["phase"]=="confirmed" and end["error"] is False and end["page"] and
            read_time(start["started"])<=read_time(end["page"]["confirmed"])<=read_time(end["finished"]),
            "Build did not complete")
    return end


def check_inputs(folder,fixed,monday,name,record):
    """Reopen original batches. The update is never an argument to predict()."""
    init = init_for(monday,name)
    rows = record["sites"]
    require(record["slot"]==stem(monday,name) and record["profile"]==PROFILE and
            record["rules"]==SOURCES["weekly_rules.py"],"Mismatched weekly input")
    end = verified_build(folder,record["key"])
    require(end["page"]==record["page"] and end["version"]==outlook.request_points(rows)[2] and
            end["weather"]==record["weather"],"Mismatched atlas confirmation")
    run,raw = cache(folder,rows,init)
    fetched = read_time(run["fetched"])
    require(run["hours"]==216 and raw==record["cache"] and history.weather(run)==end["weather"] and
            fetched<=read_time(end["page"]["confirmed"])<=read_time(end["finished"])<init+16*HOUR,
            "Invalid or late build evidence")
    ids = {s["id"]:s for s in rows}
    if len(ids)!=len(rows) or any(ids.get(s["id"])!=s for s in fixed["sites"]):
        return "roster",None,None
    def matches(f):
        points = cells(f)
        return all(points.get(k)==v for k,v in fixed["cells"].items())
    if not matches(run):
        return "grid",None,None
    old = None
    if name=="opening" and record["prior"] is not None:
        earlier,d = cache(folder,rows,init-12*HOUR)
        require(record["prior"]==dict(cache=d,weather=history.weather(earlier)) and
                read_time(earlier["fetched"])<fetched,"Invalid previous receipt")
        if matches(earlier):
            old = earlier
    return "ready",old,run


def record_from_page(folder,fixed,monday,name,key):
    end = verified_build(folder,key)
    content = (folder/"index.html").read_bytes()
    require(digest(content)==end["page"]["sha256"],"Page changed before recording")
    text = content.decode("utf8")
    def embedded(marker):
        return json.JSONDecoder().raw_decode(text,text.index(marker)+len(marker))[0]
    atlas,layers = embedded("forecast:fileForecast}="),embedded("const layers=")
    rows = roster(atlas["sites"])
    init = init_for(monday,name)
    actual,raw = cache(folder,rows,init)
    require(actual==atlas["forecast"],"Different forecast on screen")
    prior = None
    if name=="opening" and layers.get("previousIssue"):
        old,d = cache(folder,rows,init-12*HOUR)
        require(old==layers["previousIssue"],"Different previous issue on screen")
        prior = dict(cache=d,weather=history.weather(old))
    same = all(layers.get(k,{}).get(pair)==v for k,links in fixed["layers"].items() for pair,v in links.items())
    record = dict(slot=stem(monday,name),key=key,page=end["page"],profile=PROFILE,sites=rows,
                  weather=end["weather"],cache=raw,prior=prior,map_matches=same,rules=SOURCES["weekly_rules.py"])
    state,old,run = check_inputs(folder,fixed,monday,name,record)
    record["state"] = state
    if name=="opening" and run:
        record["predictions"] = rules.predict(fixed,monday,old,run)
    return record


def seal(folder,monday,name,record):
    # Record the time after durable publication. A crash before the second
    # write cannot promote an orphan to an enrolled prediction.
    base = root(folder)
    raw = encode(record)
    key = digest(raw)
    tag = stem(monday,name)
    once(base/(tag+"-"+key+".json"),raw)
    at = clock()
    require(slot(at)==(monday,name) and read_time(record["page"]["confirmed"])<=at and
            read_time(verified_build(folder,record["key"])["finished"])<=at,
            "Weekly window closed before recording")
    once(base/(tag+".json"),encode(dict(slot=tag,sha256=key,recorded=stamp(at))))


def capture(folder,build):
    when = slot(clock())
    if not when:
        return
    if not (root(folder)/"ready.json").is_file():
        if (root(folder)/"profile.json").exists():
            raise ValueError("Weekly enrollment missing")
        return
    monday,name = when
    if (root(folder)/(stem(monday,name)+".json")).exists():
        receipt(folder,monday,name,clock())
        return
    if not build.forecast or build.forecast["failed"] or read_time(build.forecast["init"])!=init_for(monday,name):
        return
    fixed = profile(folder)
    record = record_from_page(folder,fixed,monday,name,build.key)
    seal(folder,monday,name,record)
    print("Weekly campsite study",monday.date(),name,record["state"])


def receipt(folder,monday,name,at):
    tag = stem(monday,name)
    base = root(folder)
    path = base/(tag+".json")
    if not path.exists():
        if any(base.glob(tag+"-*.json")):
            return "unsealed",None
        return ("pending" if at<init_for(monday,name)+16*HOUR else "missing"),None
    seal_data = json.loads(path.read_bytes())
    key = seal_data["sha256"]
    recorded = read_time(seal_data["recorded"])
    require(seal_data["slot"]==tag and re.fullmatch(r"[0-9a-f]{64}",key) and
            slot(recorded)==(monday,name) and recorded<=at,"Invalid time or receipt identity")
    raw = (base/(tag+"-"+key+".json")).read_bytes()
    require(digest(raw)==key,"Weekly record changed")
    record = json.loads(raw)
    end = verified_build(folder,record["key"])
    require(record["slot"]==tag and read_time(end["finished"])<=recorded and
            record["state"] in ("ready","roster","grid"),"Invalid weekly capture")
    return record["state"],record
