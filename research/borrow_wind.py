"""Offline test of borrowing a wind correction with both ends held out."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from math import fsum, isclose, isfinite
import platform

import first_afternoon as base
from first_afternoon import HERE, RUNS, SUMMARY, lh, prior, require, save, size, table, two, wm

ROOT = base.ROOT.parent/"borrow-wind-v1"
DESIGN = "6fcbffac709dd2ec9a1e132d37ee5220a257e1e400709599b24cfeeced1e825c"
FROZEN = "032defde72a22e3295649a721519fa5bede27c4031649983fa7bf32b0c988215"
MAIN = ("raw","third","opposite","pooled","speed","start","copy","split","end","local_offset")
SINGLE = ("donor1","donor2","donor3")
SHARED = ("third","opposite","pooled","copy",*SINGLE)
REPEAT = ("raw","speed","local_offset")


def donors(route,sectors):
    a,b = route
    require(a!=b and sectors[a]==sectors[b],"Expected two different stations in one sector")
    nearby = tuple(sorted(k for k in sectors if k not in route and sectors[k]==sectors[a]))
    remote = tuple(sorted(k for k in sectors if sectors[k]!=sectors[a]))
    require(len(nearby)==1 and len(remote)==3,"Expected three stations in each sector")
    both = {"third":nearby,"opposite":remote,"pooled":nearby+remote,"copy":(a,)}
    both.update({m:(k,) for m,k in zip(SINGLE,remote,strict=True)})
    require(all(not set(route).intersection(group) for m,group in both.items() if m!="copy"),
            "Endpoint in donor set")
    return dict(raw=((),()),start=((a,),()),end=((),(b,)),local_offset=((a,),(b,)),
                split=((a,),nearby),**{m:(g,g) for m,g in both.items()})


def shift(offsets,group):
    result = fsum(offsets[k] for k in group)/len(group) if group else 0.
    require(isfinite(result),"Non-finite correction")
    return result


def adjust(speed,change):
    require(isfinite(speed) and speed>=0 and isfinite(change),"Invalid speed or correction")
    corrected = max(0.,speed+change)
    return int(corrected<=lh.LIMIT),corrected


def forecast(row,points,issue,offsets):
    route = row["route"]
    groups = donors(route,lh.SECTORS)
    trip = row["weights"]["trip"]
    afternoon = row["weights"]["afternoon"]
    home = {k[1]:points[k]["speed"] for k,s in trip.items() if s<0}
    gains,calls,detail = {},{},{}
    for method in MAIN+SINGLE:
        changes = (0.,0.) if method=="speed" else tuple(shift(offsets,g) for g in groups[method])
        if method in SHARED:
            require(changes[0]==changes[1],"Different shifts on a shared correction")
        probs,destination = {},[]
        flips = [0,0]
        for key,sign in trip.items():
            p = points[key]
            i = int(sign>0)
            x = p["speed"]
            require(key[0]==route[i] and x>=0 and not {"n","passed","mean","y"}.intersection(p),
                    "Unexpected endpoint or observed target")
            if method=="speed":
                prob,speed = p["prob"]["speed"],None
            else:
                prob,speed = adjust(x,changes[i])
                flips[i] += int(prob!=p["prob"]["raw"])
            if i:
                if method in SHARED:
                    y = home[key[1]]
                    require(isclose((x+changes[1])-(y+changes[0]),x-y,abs_tol=1e-10),
                            "Common shift changed speed contrast")
                destination.append((key[1],prob,speed))
            require(isfinite(prob) and 0<=prob<=1,"Invalid probability")
            probs[key] = prob
        estimate = {part:fsum(s*probs[k] for k,s in weights.items())
                    for part,weights in (("trip",trip),("afternoon",afternoon))}
        require(len(home)==40 and len(destination)==37,"Wrong time after setup")
        gains[method] = estimate
        calls[method] = estimate["trip"]>=5-base.TOL
        if method in REPEAT:
            original = row["forecast"][issue][method]
            require(all(abs(v-original[k])<base.TOL for k,v in estimate.items()) and
                    calls[method]==row["calls"][issue][method][0],"Earlier predictions changed")
        detail[method] = dict(flips=flips if method!="speed" else None,slots=destination)
    return gains,calls,detail


def freeze():
    require(sha256((HERE/"borrow_wind_design.md").read_text(encoding="utf8").encode()).hexdigest()
            ==DESIGN,"Design changed")
    old,inputs = base.freeze()
    require(base.fingerprint(old)==base.FROZEN,"Earlier time windows changed")
    fits = inputs[3]["models"]["six"]
    offsets = {k:r["offset"] for k,r in fits["local"].items()}
    require(set(offsets)==set(lh.SECTORS) and max(lh.TRAIN)+7*prior.DAY<min(two.TEST),
            "Wrong training split")
    for sector,info in fits["folds"].items():
        require(set(info["donors"])=={k for k in offsets if lh.SECTORS[k]!=sector},
                "Unexpected speed training stations")
    points = {issue:{(r["station"],r["valid"]):r for r in src}
              for issue,src in zip(RUNS,inputs[:2],strict=True)}
    require(points["monday"].keys()==points["tuesday"].keys() and len(points["monday"])==1200,
            "Different verification times")
    rows = []
    for r in old:
        out = {k:r[k] for k in ("week","route","sector","weights")}
        out.update(forecast={},calls={},detail={})
        for issue,p in points.items():
            gain,chosen,details = forecast(r,p,issue,offsets)
            out["forecast"][issue],out["calls"][issue],out["detail"][issue] = gain,chosen,details
        rows.append(out)
    return rows,old,inputs


def fingerprint(rows):
    return two.digest([base.FROZEN,base.fingerprint(rows)])


def groups(rows):
    yield from size.subsets(rows,True)
    stations = sorted({k for r in rows for k in r["route"]})
    require(len(stations)==5,"Different endpoints")
    for i,k in enumerate(stations,1):
        yield "all","site"+str(i),[r for r in rows if k not in r["route"]]


def signed(rows,part):
    coef = Counter()
    for r in rows:
        coef.update(r["weights"][part])
    return coef


def contrast(added,cancelled,values):
    weights = signed(added,"trip")
    weights.subtract(signed(cancelled,"trip"))
    lo,hi = wm.bounds(weights,values)
    cost = 30*(len(added)-len(cancelled))
    return dict(low6=lo,high6=hi,charged_low6=lo-cost,charged_high6=hi-cost)


def accuracy(sample,issue,method,reports):
    speed_error,prob_error = [],[]
    flipped = [0,0]
    for row in sample:
        record = row["detail"][issue][method]
        if record["flips"] is not None:
            for i,n in enumerate(record["flips"]):
                flipped[i] += n
        for t,p,speed in record["slots"]:
            speeds = reports[row["route"][1],t]
            if None in speeds:
                continue
            y = sum(x<=9 for x in speeds)/6
            prob_error.append(y*(1-p)**2+(1-y)*p**2)
            if speed is not None:
                speed_error.append(abs(speed-fsum(speeds)/6))
    n = len(prob_error)
    require(n>0 and len(speed_error)==(0 if method=="speed" else n),"Different scoring hours")
    return dict(complete=n,mae=fsum(speed_error)/n if speed_error else "",brier=fsum(prob_error)/n,
                start_flips=flipped[0] if speed_error else "",end_flips=flipped[1] if speed_error else "")


def compare(sample,values,issue,method,ref):
    def changed(r,m,b):
        return r["calls"][issue][m] and not r["calls"][issue][b]
    add = [r for r in sample if changed(r,method,ref)]
    drop = [r for r in sample if changed(r,ref,method)]
    scores = {}
    for part in ("trip","afternoon"):
        lo,hi = base.mse_change(sample,values,part,(issue,method),(issue,ref))
        scores[part+"_low"],scores[part+"_high"] = lo,hi
    a,b = base.joint(add,values),base.joint(drop,values)
    return dict(reference=ref,added=len(add),cancelled=len(drop),add_hits=a["hit"],drop_hits=b["hit"],
                add_losses=a["loss"],drop_losses=b["loss"],**contrast(add,drop,values),**scores)


def summarize(rows,values,reports):
    decisions,errors,effects = [],[],[]
    for sector,omit,sample in groups(rows):
        total = base.joint(sample,values)["hit"]
        methods = MAIN if sector=="all" else MAIN+SINGLE
        for issue in RUNS:
            for m in methods:
                label = dict(sector=sector,omit=omit,starts=len(sample),issue=issue,method=m)
                selected = [r for r in sample if r["calls"][issue][m]]
                v = base.joint(selected,values)
                decisions.append(dict(**label,moves=len(selected),hits=v["hit"],open_hits=v["open_hit"],
                                      losses=v["loss"],missed=total-v["hit"],**contrast(selected,[],values)))
                errors.append(dict(**label,**accuracy(sample,issue,m,reports)))
                refs = ["raw"] if m!="raw" else []
                if m in ("copy","split","local_offset"):
                    refs.append("start")
                for ref in refs:
                    effects.append(dict(**label,**compare(sample,values,issue,m,ref)))
    return dict(borrow_calls=decisions,borrow_errors=errors,borrow_changes=effects)


def verify(tables):
    def published(name):
        with (SUMMARY/("afternoon_"+name+".csv")).open(encoding="utf8",newline="") as f:
            return {(r["sector"],r["issue"],r["method"]):r for r in csv.DictReader(f)
                    if r["screen"]=="original" and r["omit"]=="none" and r["method"] in REPEAT
                    and r.get("part","trip")=="trip"}
    calls,hours = published("calls"),published("hours")
    def key(r):
        return r["sector"],r["omit"],r["issue"],r["method"]
    records = {key(r):r for r in tables["borrow_calls"]}
    for (sector,omit,issue,m),r in records.items():
        if omit=="none" and m in REPEAT:
            old = calls.pop((sector,issue,m))|hours.pop((sector,issue,m))
            for k,j in (("moves","moves"),("hits","hit"),("losses","loss"),("open_hits","open_hit"),
                        ("low6","low6"),("high6","high6")):
                require(r[k]==int(old[j]),"Earlier five-day result changed")
    require(not calls and not hours,"Missing benchmark")
    for r in tables["borrow_changes"]:
        a,b = records[key(r)],records[(*key(r)[:3],r["reference"])]
        for col,plus,minus in (("moves","added","cancelled"),("hits","add_hits","drop_hits"),
                               ("losses","add_losses","drop_losses")):
            require(a[col]-b[col]==r[plus]-r[minus],"Switch count changed")
        require(a["low6"]-b["high6"]<=r["low6"]<=r["high6"]<=a["high6"]-b["low6"],
                "Paired bounds outside separate limits")


FOLLOWUP = "f52351be620ebfc512623a2fd2535efb0bdcde35234638a1cd814ddc1ff80028"
FIXED = "e6b3dd68d930c400c07b6f22007ca43cc86ca2ff3cb17a7562faf150cdc02d4f"
SHIFTS = {"minus3":-3,"minus2":-2,"minus1":-1,"plus1":1,"plus2":2,"plus3":3}


def controls(rows,inputs):
    """Post hoc common shifts. Keep the initial forecast freeze and tables intact."""
    require(fingerprint(rows)==FROZEN and
            sha256((HERE/"borrow_wind_followup.md").read_text(encoding="utf8").encode()).hexdigest()
            ==FOLLOWUP,"Changed main comparison or follow-up")
    points = {issue:{(r["station"],r["valid"]):r["speed"] for r in src}
              for issue,src in zip(RUNS,inputs[:2],strict=True)}
    offsets = {k:r["offset"] for k,r in inputs[3]["models"]["six"]["local"].items()}
    extra = []
    for r in rows:
        out = {k:r[k] for k in ("week","route","sector","weights")}
        out.update(forecast={},calls={})
        donor, = donors(r["route"],lh.SECTORS)["third"][0]
        for issue,speed in points.items():
            gains = {}
            for method,delta in dict(SHIFTS,reverse=-offsets[donor],raw=0,third=offsets[donor]).items():
                mask = {k:int(max(0,speed[k]+delta)<=9) for k in r["weights"]["trip"]}
                if method in SHIFTS:
                    require(all(v==int(speed[k]<=9-delta) for k,v in mask.items()),"Cutoff mismatch")
                gains[method] = {p:sum(mask[k]*v for k,v in r["weights"][p].items())
                                 for p in ("trip","afternoon")}
                if method in ("raw","third"):
                    require(gains[method]==r["forecast"][issue][method],"Base choice changed")
            out["forecast"][issue] = gains
            out["calls"][issue] = {m:g["trip"]>=5 for m,g in gains.items()}
        extra.append(out)
    return extra


def diagnostics(extra,values):
    out = []
    for sector,omit,sample in groups(extra):
        for issue in RUNS:
            for m in (*SHIFTS,"reverse"):
                selected = [r for r in sample if r["calls"][issue][m]]
                v = base.joint(selected,values)
                for ref in ("raw","third"):
                    out.append(dict(sector=sector,omit=omit,starts=len(sample),issue=issue,method=m,
                                    moves=len(selected),hits=v["hit"],open_hits=v["open_hit"],losses=v["loss"],
                                    **compare(sample,values,issue,m,ref)))
    return out


def evaluate(rows,old,inputs):
    require(fingerprint(rows)==FROZEN,"Trip predictions changed")
    extra = controls(rows,inputs)
    require(fingerprint(extra)==FIXED,"Changed follow-up predictions")
    values = base.observed(old,inputs)
    readings = prior.matched_hours(*inputs[:2],inputs[3])
    reports = base.read_reports(readings,inputs[3]["pilot"])
    require(all(values[k]==(sum(x is not None and x<=9 for x in rec),rec.count(None))
                for k,rec in reports.items()),"Report mismatch")
    tables = summarize(rows,values,reports)
    verify(tables)
    tables["borrow_controls"] = diagnostics(extra,values)
    require(fingerprint(rows)==FROZEN,"Evaluation changed predictions")
    return tables


def run():
    import numpy
    rows,old,inputs = freeze()
    model = inputs[3]["models"]["six"]
    scripts = ("borrow_wind","first_afternoon","better_days","better_forecasts","drive_update","two_hours",
               "week_match","gain_size","gain_evidence","local_hours","sampling","paired_errors")
    return dict(design=DESIGN,selection=FROZEN,followup=FOLLOWUP,controls=FIXED,
                arrival=base.FROZEN,training=two.TRAINING,
                previous=size.PREVIOUS,history=model["local"],python=platform.python_version(),
                numpy=numpy.__version__,code={k:lh.sha(HERE/(k+".py")) for k in scripts},
                tables=evaluate(rows,old,inputs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = run()
    outputs = {SUMMARY/(k+".csv"):table(rows) for k,rows in result["tables"].items()}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed table "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,result)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as f:
                    f.write(text)
    for k,rows in result["tables"].items():
        print(k,len(rows))
        print(table([r for r in rows if (r["sector"],r["omit"],r["issue"])==("all","none","monday")]),end="")


if __name__=="__main__":
    main()
