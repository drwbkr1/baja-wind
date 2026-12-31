"""Simultaneous wind evidence for a forecast gain. Offline autumn development panel only."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json
from math import fsum
import platform
import sqlite3

from collect import HOME, require
import drive_update as parent
from drive_update import HERE, lh, table, two
from stability import save

ROOT = parent.ROOT.parent/"gain-evidence-v1"
DESIGN = "624d86ffc5cbc8cb212269c3ce4a0c4ee86c1af38f68c00cc9b2a2479543b203"
PREVIOUS = "423c85ee20e4294fc79512bd5a72b5eff0622f0b9be650c7655b2a1095049919"
TABLES = ("groups","checks","models")
GROUPS = ("both","monday","tuesday","neither")
MINUTES = tuple(timedelta(minutes=m) for m in range(0,60,10))


def gain(a,b):
    return a>9 and b<=9


def near(a,b):
    return min(abs(a-9),abs(b-9))<=1


def label(old,new):
    return ("both" if new else "monday") if old else ("tuesday" if new else "neither")


def classify(original,updated,cases):
    """Group each ordered drive before opening evaluation reports."""
    calendar = {(d,h) for d in range(1,6) for h in lh.HOURS if d>1 or h>=12}
    require(len(calendar)==37 and len(cases)==40 and lh.LIMIT==9,"Wrong travel support")
    def index(rows):
        result = {}
        for r in rows:
            key = r["init"],r["station"],r["day"],r["hour"]
            require(key not in result and not {"n","mean","passed","y"}.intersection(r),
                    "Duplicate forecast or evaluation label")
            result[key] = r
        require(len(result)==1200,"Missing forecast")
        return result
    old, new = index(original),index(updated)
    require(old.keys()==new.keys(),"Changed targets")
    rows = []
    for i,c in enumerate(cases):
        init,a,b = c["init"],c["origin"],c["target"]
        require(init in two.TEST and lh.SECTORS[a]==lh.SECTORS[b] and a!=b,"Unexpected pair")
        move = c["decisions"]["prob"]["raw"]["keep"]
        for day,hour in sorted(calendar):
            left,right = (init,a,day,hour),(init,b,day,hour)
            x,y,u,v = old[left],old[right],new[left],new[right]
            require(x["valid"]==y["valid"]==u["valid"]==v["valid"] and
                    u["wind_init"]==v["wind_init"]==init+parent.DAY,"Misaligned forecasts")
            group = label(gain(x["speed"],y["speed"]),gain(u["speed"],v["speed"]))
            rows.append(dict(drive=i,week=init.date().isoformat(),origin=a,target=b,valid=x["valid"],
                             move=move,group=group,near=near(x["speed"],y["speed"])))
    require(sum(r["move"] for r in rows)==14*37,"Monday selections changed")
    return rows


def read_reports(hours,manifest):
    reports = {}
    for k in lh.SECTORS:
        site = [r for r in hours if r["station"]==k]
        targets = {r["valid"]+m for r in site for m in MINUTES}
        path = lh.study.PILOT/(k+".csv")
        require(len(targets)==1200 and lh.sha(path)==manifest[path.name]["sha256"],"Station inputs changed")
        with path.open(encoding="utf-8-sig",newline="") as src:
            data = lh.read_minutes(src,targets)
        for r in site:
            t = r["valid"]
            values = tuple(data.get(t+m) for m in MINUTES)
            known = [v for v in values if v is not None]
            require(len(known)==r["n"] and sum(v<=9 for v in known)==r["passed"],"Hourly totals differ")
            reports[k,t] = values
    return reports


def evidence(a,b):
    # A known calm origin or a windy destination already rules out a gain.
    if a is None or b is None:
        return "open" if (a is None or a>9) and (b is None or b<=9) else "ruled_out"
    if gain(a,b):
        return "gain"
    if gain(b,a):
        return "loss"
    return "calm" if a<=9 else "windy"


def match(rows,reports):
    matched = []
    for r in rows:
        left,right = (reports[r[k],r["valid"]] for k in ("origin","target"))
        require(len(left)==len(right)==6,"Scheduled minutes missing")
        pairs = list(zip(left,right))
        counts = Counter(evidence(a,b) for a,b in pairs)
        far = Counter(evidence(a,b) for a,b in pairs if a is not None and b is not None and not near(a,b))
        matched.append(dict(**r,counts=counts,far=far))
    return matched


def rate(a,b):
    return a/b if b else ""


def totals(rows,field="counts"):
    c = Counter()
    for r in rows:
        c.update(r[field])
    matched = c["gain"]+c["loss"]+c["calm"]+c["windy"]
    n = c.total()
    require(field=="far" or n==len(rows)*6,"Lost scheduled minutes")
    return dict(hours=len(rows),slots=n,matched=matched,gains=c["gain"],losses=c["loss"],
                both_calm=c["calm"],both_windy=c["windy"],unknown=c["open"],ruled_out=c["ruled_out"],
                gain_rate=rate(c["gain"],matched),calm_rate=rate(c["gain"]+c["calm"],matched),
                net=rate(c["gain"]-c["loss"],matched),low=rate(c["gain"],n),high=rate(c["gain"]+c["open"],n))


def comparisons(rows):
    for sample,subset in (("moves", [r for r in rows if r["move"]]),("all",rows)):
        for view in (("pooled","near","far","clear_reports") if sample=="moves" else ("pooled",)):
            for group in GROUPS:
                chosen = [r for r in subset if r["group"]==group and
                          (view not in ("near","far") or r["near"]==(view=="near"))]
                field = "far" if view=="clear_reports" else "counts"
                yield dict(sample=sample,view=view,group=group,**totals(chosen,field))


def contrast(rows,other,equal=False):
    pieces = defaultdict(list)
    for r in rows:
        if r["group"] in ("both",other):
            pieces[r["drive"] if equal else "pooled"].append(r)
    pairs = []
    for part in pieces.values():
        a,b = (totals([r for r in part if r["group"]==key]) for key in ("both",other))
        if a["matched"] and b["matched"]:
            pairs.append((a,b))
    def avg(i):
        return rate(fsum(p[i]["gain_rate"] for p in pairs),len(pairs))
    a,b = avg(0),avg(1)
    return dict(used=len(pairs),both=a,single=b,difference=a-b if pairs else "")


def checks(rows):
    moves = [r for r in rows if r["move"]]
    stations = sorted({r[k] for r in moves for k in ("origin","target")})
    for other in ("monday","tuesday"):
        yield dict(single_issue=other,view="pooled",omitted="",**contrast(moves,other))
        yield dict(single_issue=other,view="equal_drive",omitted="",**contrast(moves,other,True))
        for k in stations:
            subset = [r for r in moves if k not in (r["origin"],r["target"])]
            yield dict(single_issue=other,view="omit_station",omitted=k,**contrast(subset,other))
        for w in sorted({r["week"] for r in rows}):
            subset = [r for r in moves if r["week"]!=w]
            yield dict(single_issue=other,view="omit_week",omitted=w,**contrast(subset,other))


def squared(counts,diff):
    return (counts["gain"]*(diff-1)**2 + counts["loss"]*(diff+1)**2 +
            (counts["calm"]+counts["windy"])*diff**2)


def models(rows,hours):
    lookup = {(r["station"],r["valid"]):r for r in hours}
    for sample,subset in (("moves",[r for r in rows if r["move"]]),("all",rows)):
        n = totals(subset)["matched"]
        for donors,key in (("all","prob"),("omit","omit")):
            for method in lh.METHODS:
                def error(row,later):
                    a,b = (lookup[row[k],row["valid"]] for k in ("origin","target"))
                    if later:
                        a,b = a["update"],b["update"]
                    return squared(row["counts"],b[key][method]-a[key][method])
                scores = [fsum(error(r,later) for r in subset)/n for later in (False,True)]
                if method in ("local_rate","donor_rate"):
                    require(scores[0]==scores[1],"Fixed reference changed")
                yield dict(sample=sample,donors=donors,method=method,matched=n,monday=scores[0],tuesday=scores[1])


def run():
    import numpy
    require(sha256((HERE/"gain_evidence_design.md").read_text(encoding="utf8").encode()).hexdigest()
            ==DESIGN,"Changed gain comparison")
    with closing(sqlite3.connect((HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        original,updated,cases,meta = parent.prepare(db)
    require(two.digest([original,updated,cases])==parent.FROZEN,"Predictions changed before scoring")
    rows = classify(original,updated,cases)
    frozen = two.digest(rows)
    hours = parent.matched_hours(original,updated,meta)
    previous = parent.ROOT/("replay-"+PREVIOUS[:20]+".json")
    require(lh.sha(previous)==PREVIOUS,"Earlier report changed")
    old = json.loads(previous.read_bytes())
    require(old["updated_digest"]==parent.FROZEN and old["update_design"]==parent.DESIGN
            and two.digest(hours)==two.digest(old["hours"]) and two.digest(cases)==two.digest(old["cases"]),
            "Forecast or hourly evidence changed")
    result = match(rows,read_reports(hours,meta["pilot"]))
    require(two.digest(rows)==frozen and two.digest([original,updated,cases])==parent.FROZEN,
            "Selection changed during comparison")
    files = ("gain_evidence.py","drive_update.py","week_match.py","local_hours.py","sampling.py","paired_errors.py")
    return dict(design=DESIGN,previous=PREVIOUS,selection=frozen,python=platform.python_version(),
                numpy=numpy.__version__,code={k:lh.sha(HERE/k) for k in files},
                rows=json.loads(json.dumps(result,default=two.encode)),groups=list(comparisons(result)),
                checks=list(checks(result)),models=list(models(result,hours)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("evidence_"+k+".csv"):table(report[k]) for k in TABLES}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(text==path.read_text(encoding="utf8"),"Changed "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
    for text in outputs.values():
        print(text,end="")


if __name__=="__main__":
    main()
