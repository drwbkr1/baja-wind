"""Render the arrival-day explorer and figure from public totals without any field data."""
import argparse
import csv
from html import escape
import json
from math import isfinite

from gain_size_view import HERE, PAGE, METHODS

ROOT = HERE/"summary"
OUTPUT = ROOT/"afternoon.svg"
PARTS = ("morning","afternoon","first","full","later","trip")
BOUNDS = ((-3,0),(-5,5),(-8,5),(-8,8),(-32,32),(-40,37))
SCORED = ("afternoon","first","trip")
CASES = {"all":40,"north":10,"south":30,**{f"pair{i}":30 for i in range(1,5)},
         **{f"week{i}":32 for i in range(1,6)}}
RUNS = ("monday","tuesday")


def check(ok):
    if not ok:
        raise ValueError("Inconsistent arrival study")


def read(name,fields):
    out = {}
    with (ROOT/("afternoon_"+name+".csv")).open(encoding="utf8",newline="") as f:
        for row in csv.DictReader(f):
            case = row["sector"] if row["omit"]=="none" else row["omit"]
            key = (case,*(row[x] for x in fields.split()))
            check((row["omit"]=="none" or row["sector"]=="all") and
                  key not in out and int(row["starts"])==CASES[case])
            out[key] = row
    return out


def series(row,count,bounds):
    a,b = bounds
    check(int(row["moves"])==count)
    vals = [int(row[k]) for k in ("low6","high6","better","worse","tied","unclear")]
    lo,hi,*parts = vals
    check(min(parts)>=0 and sum(parts)==count and a*count*6<=lo<=hi<=b*count*6)
    pred = float(row["predicted"]) if count else None
    check(a<=pred<=b if count else row["predicted"]=="")
    return [pred,*vals]


def build():
    calls = read("calls","issue method screen")
    hours = read("hours","issue method screen part")
    change = read("effects","issue method part")
    skills = read("skill","sample part issue method ref_issue reference")
    result = {}
    for case,n in CASES.items():
        # Omitted weeks and pairs are used in the paper. The page exposes the main sectors.
        display = case in ("all","north","south")
        for issue in RUNS:
            for m in (*METHODS,"planner"):
                if not display and (issue,m)!=("monday","raw"):
                    continue
                key = case,issue,m
                item = {"starts":n}
                for screen in ("original","plus_one"):
                    tag = (*key,screen)
                    r = calls.pop(tag)
                    count = int(r["moves"])
                    check(0<=count<=n)
                    views = {part:series(hours.pop((*tag,part)),count,b)
                             for part,b in zip(PARTS,BOUNDS,strict=True)}
                    v = {k:int(r[k]) for k in ("moves","hit","open_hit","loss","calmer_but_behind",
                                               "setup_flip","hit_after_loss")}
                    check(min(v.values())>=0 and v["hit"]+v["open_hit"]+v["loss"]<=count)
                    check(v["loss"]==views["trip"][4] and v["hit"]<=views["trip"][3])
                    for name,part in (("calmer_but_behind","afternoon"),("setup_flip","full"),("hit_after_loss","trip")):
                        check(v[name]<=min(views["first"][4],views[part][3]))
                    if count:
                        check(views["trip"][0]>=5-.000001 and
                              (screen=="original" or views["afternoon"][0]>=1-.000001))
                        for x,y,z in [("morning","afternoon","first"),("first","later","trip")]:
                            check(abs(views[x][0]+views[y][0]-views[z][0])<2e-6 and
                                  all(views[x][j]+views[y][j]==views[z][j] for j in (1,2)))
                    item[screen] = dict(**v,views=views)
                a,b = item["original"],item["plus_one"]
                changes = {}
                for part in SCORED:
                    r = change.pop((*key,part))
                    for field,k in (("dropped","moves"),("hits_lost","hit"),("open_lost","open_hit"),
                                    ("losses_avoided","loss")):
                        check(0<=int(r[field])==a[k]-b[k])
                    lo,hi = [int(r[k]) for k in ("change_low6","change_high6")]
                    before,after = a["views"][part],b["views"][part]
                    check(after[1]-before[2]<=lo<=hi<=after[2]-before[1])
                    changes[part] = [lo,hi]
                if display:
                    result["_".join(key)] = dict(**item,changes=changes)
        for sample in ("all","fixed"):
            count = n if sample=="all" else None
            for part in SCORED:
                tests = [("tuesday",m,"monday",m) for m in METHODS]
                for issue in RUNS:
                    tests.extend((issue,m,issue,"raw") for m in METHODS if m!="raw")
                    tests.extend((issue,"geography",issue,m) for m in ("direction","reverse","local_rate"))
                for test in tests:
                    r = skills.pop((case,sample,part,*test))
                    if count is None:
                        count = int(r["n"])
                        if display:
                            check(count==result[case+"_monday_raw"]["original"]["moves"])
                    check(0<=int(r["n"])==count<=n)
                    if not count:
                        check(r["mse_low"]==r["mse_high"]=="")
                        continue
                    lo,hi = float(r["mse_low"]),float(r["mse_high"])
                    check(isfinite(lo) and isfinite(hi) and lo<=hi)
                    if display and sample=="all" and part=="afternoon" and test[0]!=test[2]:
                        for day in RUNS:
                            result["_".join((case,day,test[1]))]["revision"] = [lo,hi]
                    if display and sample=="all" and part=="afternoon" and test[1:] == ("geography",test[0],"direction"):
                        result[case+"_"+test[0]+"_geography"]["terrain"] = [lo,hi]
    check(not any((calls,hours,change,skills)) and len(result)==60)
    return result


def populated():
    page = PAGE.read_text(encoding="utf8")
    lead,start,tail = page.partition("/*ARRIVAL*/")
    _,end,rest = tail.partition("/*ARRIVAL_END*/")
    check(start and end)
    return lead+start+json.dumps(build(),separators=(",",":"),allow_nan=False)+end+rest


def chart():
    data = build()
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" width="920" height="514" viewBox="0 0 920 514">',
           '<title id="title">Did the afternoon make up for the morning?</title>',
           '<desc id="desc">For fourteen Monday forecasts, a measured afternoon advantage fell just short of the morning given up. First-day gains were positive in the north and negative in the south.</desc>',
           '<rect width="920" height="514" fill="#f8f7ef"/><g font-family="Arial,sans-serif" fill="#193e3d">']
    def label(x,y,t,size=16,bold=False,anchor="start",color="#193e3d"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}" fill="{color}">{escape(str(t))}</text>')
    label(28,41,"Did the afternoon make up for the morning?",29,True)
    label(28,73,"Mean change in light-wind hours per drive relative to staying. Monday IFS selected 14 five-day moves.")
    label(28,113,"Noon setup",17,True)
    label(717,113,"Forecast",15,True,"end","#345e95")
    label(892,113,"Station reports",15,True,"end")
    x = lambda h:400+52*h
    for h in (-3,-2,-1,0,1,2,3,4):
        label(x(h),114,"0" if not h else f"{h:+}",14,False,"middle")
        svg.append(f'<path d="M{x(h)} 125v277" stroke="{("#577970" if h==0 else "#d2ded5")}"/>')
    def line(case,part,y,name):
        r = data[case+"_monday_raw"]["original"]
        pred,a,b = r["views"][part][:3]
        lo,hi = [n/(6*r["moves"]) for n in (a,b)]
        check(-3<=min(pred,lo)<=max(pred,hi)<=4)
        label(28,y+4,name,16,part=="first")
        color = "#aa522b" if hi<0 else "#126e60" if lo>0 else "#70634d"
        svg.append(f'<path d="M{x(pred)-7:.2f} {y-7}l7 -7 7 7 -7 7z" fill="#345e95"/>')
        svg.append(f'<path d="M{x(lo):.2f} {y+7}H{x(hi):.2f}" stroke="{color}" stroke-width="8" stroke-linecap="round"/>')
        label(717,y+4,f"{pred:+.2f} h",16,False,"end","#345e95")
        label(892,y+4,f"{lo:+.2f} h" if a==b else f"{lo:+.2f} to {hi:+.2f} h",16,True,"end")
    for i,(part,name) in enumerate((("morning","Morning given up"),("afternoon","Afternoon gain"),("first","First day overall"))):
        line("all",part,151+i*49,name)
    svg.append('<rect x="18" y="277" width="884" height="33" fill="#e0ebe4"/>')
    label(28,299,"First day by region",16,True)
    line("north","first",337,"North · 4 drives")
    line("south","first",385,"South · 10 drives")
    label(28,433,"Diamonds show forecasts. Green and rust marks show the ranges allowed by missing reports.")
    label(28,459,"Six ten-minute reports at or below 9 mph count as an hour. The northern trips share one station pair.")
    label(28,492,"Baja Wind  /  November–December 2026  /  SMN, CONAGUA  /  Modified ECMWF IFS via Open-Meteo, CC BY 4.0",14)
    return "\n".join([*svg,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    for path,text in ((PAGE,populated()),(OUTPUT,chart())):
        if args.verify:
            if path.read_text(encoding="utf8")!=text:
                raise ValueError("Refresh "+path.name)
        else:
            path.write_text(text,encoding="utf8",newline="")
