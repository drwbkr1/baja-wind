"""Offline circular wind-direction comparison on the frozen autumn station panel."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
from hashlib import sha256
from io import StringIO
from itertools import islice
from math import atan2, cos, degrees, fsum, hypot, radians, sin
import platform
from statistics import mean, median

from collect import require
from evaluate import KMH, number
from exposure import sector
import local_hours as base
from paired_errors import table
from stability import save

HERE = base.HERE
ROOT = base.ROOT.parent/"direction-v1"
SUMMARY = HERE/"summary"/"direction.csv"
DESIGN = "d49e570bf92fdb494a6780004e4d0d56aa1e374755775ace5c77249116d2dda2"
TEST = base.ISSUES+base.EXTENSION
SCREENS = ("both5","both2","moving","forecast5","omit_north_codes")
METHODS = ("ifs","typical","rotate")


def read_reports(handle, targets):
    """Match UTC minute 00. Keep a repeated minute unusable even after a third row."""
    rows = csv.reader(handle)
    fields = [s.strip().lower() for s in next(islice(rows,9,10),[])]
    clock,speed,angle = "fecha utc","rapidez de viento (km/h)","dirección del viento"
    directions = [s for s in fields if s.startswith(angle)]
    require(fields.count(clock)==fields.count(speed)==len(directions)==1 and
            directions[0] in (angle,angle+" (grados)"),"Ambiguous clock, speed or bearing")
    ti,si,di = map(fields.index,(clock,speed,directions[0]))
    found = {}
    for row in rows:
        t = datetime.fromisoformat(row[ti]).replace(second=0,microsecond=0)
        require(t.tzinfo is None,"Expected UTC column with naive timestamps")
        if t not in targets:
            continue
        if t in found:
            found[t] = ("duplicate",None,None)
            continue
        v = number(row[si],150) if si<len(row) else None
        d = number(row[di],360) if di<len(row) else None
        status = "speed" if v is None else "bearing" if d is None else "ok"
        found[t] = (status,v/KMH if v is not None else None,d)
    return ("degrees" if directions[0]!=angle else "unspecified"),found


def match(rows, receipts):
    out = []
    for station in base.SECTORS:
        subset = [r for r in rows if r["station"]==station]
        targets = {r["valid"] for r in subset}
        path = base.study.PILOT/(station+".csv")
        body = path.read_bytes()
        require(sha256(body).hexdigest()==receipts[path.name]["sha256"],"Station file changed")
        text = body.decode("utf-8-sig")
        label,reports = read_reports(StringIO(text),targets)
        speeds = base.read_minutes(StringIO(text),targets)
        for r in subset:
            status,v,d = reports.get(r["valid"],("missing",None,None))
            require(speeds.get(r["valid"])==v,"Speed match changed")
            out.append(dict(**r,status=status,observed=v,bearing=d,label=label))
    return out


def usable(r,screen):
    require(screen in SCREENS,"Unknown eligibility rule")
    if r["status"]!="ok" or min(r["speed"],r["observed"])<=0:
        return False
    if screen=="moving":
        return True
    if screen=="forecast5":
        return r["speed"]>=5
    if screen=="omit_north_codes" and r["bearing"] in (0,360):
        return False
    return min(r["speed"],r["observed"])>=(2 if screen=="both2" else 5)


def circular(values):
    n = len(values)
    x = fsum(cos(radians(d)) for d in values)
    y = fsum(sin(radians(d)) for d in values)
    length = hypot(x,y)/n if n else 0
    value = degrees(atan2(y,x))%360 if n>=5 and length>1e-8 else None
    return dict(n=n,length=length,angle=value)


def fit(train):
    typical,delta = defaultdict(list),defaultdict(list)
    for r in train:
        require(r["init"] in base.TRAIN and r["valid"]<TEST[0],"Training calendar changed")
        if usable(r,"moving"):
            k = r["station"]
            typical[k,r["hour"]].append(r["bearing"])
            delta[k].append(r["bearing"]-r["angle"])
    return {k:dict(rotate=circular(delta[k]),typical={h:circular(typical[k,h]) for h in base.HOURS})
            for k in base.SECTORS}


def predict(r,models):
    require(r["init"] in TEST and "bearing" not in r,"Expected an unmatched evaluation hour")
    m = models[r["station"]]
    d = m["rotate"]["angle"]
    return dict(ifs=r["angle"],typical=m["typical"][r["hour"]]["angle"],
                rotate=None if d is None else (r["angle"]+d)%360)


def score(pred,obs,ocean):
    a,b = sector(pred),sector(obs)
    gap = abs((pred-obs+180)%360-180)
    shift = abs(round(120*ocean[a])-round(120*ocean[b]))
    return dict(error=gap,within=gap<=22.5,exact=a==b,near=(a-b)%16 in (0,1,15),
                large=gap>=90,water=shift>=30)


def groups(rows):
    yield "all","all",rows
    for key in ("station","label","init","day"):
        for value in sorted({r[key] for r in rows}):
            name = value.date().isoformat() if key=="init" else value
            yield key,name,[r for r in rows if r[key]==value]
            if key=="init":
                yield "omit_issue",name,[r for r in rows if r[key]!=value]


def summarize(rows):
    for group,name,subset in groups(rows):
        flow = Counter(r["status"] for r in subset)
        for screen in SCREENS if group=="all" else SCREENS[:1]:
            selected = [r for r in subset if usable(r,screen)]
            common = [r for r in selected if len(r["scores"])==len(METHODS)]
            for method,batch in [("raw",selected)]+[(key,common) for key in METHODS]:
                scores = [r["scores"]["ifs" if method=="raw" else method] for r in batch]
                errors = [s["error"] for s in scores]
                excluded = {k:flow[k] for k in ("missing","duplicate","speed","bearing")}
                counts = {k:sum(s[k] for s in scores) for k in ("within","exact","near","large","water")}
                yield dict(group=group,name=name,screen=screen,method=method,scheduled=len(subset),
                           **excluded,screened=flow["ok"]-len(selected),unsupported=len(selected)-len(batch),
                           n=len(batch),mae=mean(errors) if errors else None,
                           median=median(errors) if errors else None,**counts)

def run():
    require(sha256((HERE/"direction_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Direction plan changed")
    panel,receipts,terrain,_,extension,version = base.forecast_panel()
    for k in base.SECTORS:
        values = terrain[k]["ocean"]
        require(len(values)==16 and all(0<=x<=1 and abs(x*120-round(x*120))<1e-8 for x in values),
                "Expected 120 ocean samples per sector")
    train = match([r for r in panel if r["init"] in base.TRAIN],receipts)
    models = fit(train)
    test = [dict(**r,pred=predict(r,models)) for r in panel if r["init"] in TEST]
    require(len(test)==1200 and len(train)==960,"Missing autumn hours")
    rows = match(test,receipts)
    for r in rows:
        ocean = terrain[r["station"]]["ocean"]
        r["scores"] = {key:score(angle,r["bearing"],ocean) for key,angle in r["pred"].items()
                       if angle is not None and r["status"]=="ok"}
    counts = list(summarize(rows))
    for r in train+rows:
        for key in ("valid","init"):
            r[key] = r[key].isoformat()
    files = ("direction_study.py","local_hours.py","sampling.py","evaluate.py","exposure_study.py",
             "exposure.py","move_study.py","paired_errors.py","wind.js")
    return dict(design=DESIGN,terrain=base.TERRAIN,receipts=receipts,extension=extension,
                python=platform.python_version(),clock=version,code={f:base.sha(HERE/f) for f in files},
                models=models,train=train,test=rows,counts=counts)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    text = table(report["counts"])
    if args.verify or args.save and SUMMARY.exists():
        require(text==SUMMARY.read_text(encoding="utf8"),"Unexpected direction counts")
    if args.save:
        if not SUMMARY.exists():
            with SUMMARY.open("x",encoding="utf8",newline="") as out:
                out.write(text)
        ROOT.mkdir(exist_ok=True,parents=True)
        save(ROOT,report)
    print(text,end="")
