"""Rebuild the local-hours comparison from the two public summary tables."""
import csv
from html import escape
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
LABELS = [
    ("raw", "Raw IFS threshold"),
    ("donor_rate", "Other region by hour"),
    ("speed", "Speed"),
    ("clock", "Speed + time"),
    ("direction", "Add wind direction"),
    ("geography", "Add upwind exposure"),
    ("reverse", "Reverse exposure"),
    ("local_rate", "Local rate by hour"),
    ("local_offset", "Local speed offset"),
]


def read(key):
    with (SUMMARY/f"local_hours_{key}.csv").open(encoding="utf8",newline="") as f:
        return {r["method"]:r for r in csv.DictReader(f) if r["period"]=="extension"
                and r["sector"]==r["issue"]==r["donors"]=="all"
                and r.get("window","day")=="day" and r.get("setup","12")=="12"}


def chart():
    skill,travel = read("skill"),read("travel")
    best = min(skill,key=lambda k:float(skill[k]["brier"]))
    n = int(travel["switch"]["opportunities"])
    total = travel["switch"]["starts"]
    hours = skill["raw"]["complete"]
    ink,muted,teal,clay = "#123840","#425e62","#00685f","#963e11"
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="640" '
             'viewBox="0 0 980 640" role="img" aria-labelledby="title desc">',
             '<title id="title">Hourly forecast error and five-hour gains after noon setup</title>',
             f'<desc id="desc">Of {n} definite gains, the model with the lowest hourly error found '
             f'{travel[best]["met"]}. Raw IFS found {travel["raw"]["met"]}. '
             'The last two methods require measurements at the target stations.</desc>',
             '<rect width="980" height="640" fill="#fbfaf5"/>']

    def label(x,y,value,size=16,color=ink,bold=False,anchor="start"):
        weight = 700 if bold else 400
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                     f'font-family="Arial, sans-serif" font-weight="{weight}" '
                     f'text-anchor="{anchor}">{escape(str(value))}</text>')

    def bar(x,y,w,h,fill,r=2):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    label(34,34,"BAJA WIND     /     STATION REPLAY     /     30 NOV & 7 DEC 2026",14,teal,True)
    label(32,77,"Does lower hourly error help us choose a drive?",31,ink,True)
    label(34,108,f"{hours} complete station hours   ·   {total} possible starts   ·   Five days, with the first morning lost to travel",17,muted)
    label(34,154,"Forecast",17,ink,True)
    label(279,154,"Brier error",17,ink,True)
    label(279,176,"Lower is better",14,muted)
    label(592,154,"Gains found",17,ink,True)
    label(592,176,f"Of {n} definite gains",14,muted)
    for x,name,note in [(766,"Calls","All"),(841,"Short","Below 5 h"),(920,"Open","Unclear")]:
        label(x,154,name,17,ink,True,"middle")
        label(x,176,note,14,muted,False,"middle")
    for i,(key,title) in enumerate(LABELS):
        y = 207+i*39+(20 if i>=7 else 0)
        r = travel[key]
        b = float(skill[key]["brier"])
        color = teal if key==best else muted
        if key==best:
            bar(20,y-19,940,37,"#ddf1e7",6)
        if i==7:
            label(34,y-25,"WITH LOCAL TRAINING DATA",12,clay,True)
        label(34,y+6,title,17,ink,key==best)
        bar(279,y-5,196,10,"#e1e7e4")
        bar(279,y-5,round(196*b/.25,2),10,color)
        label(546,y+6,f"{b:.3f}",17,color,True,"end")
        for j in range(n):
            bar(592+22*j,y-8,17,17,teal if j<int(r["met"]) else "#d9e2e0",4)
        label(696,y+6,r["met"],17,teal,True)
        for x,field in [(766,"calls"),(841,"short"),(920,"unresolved")]:
            label(x,y+6,r[field],17,clay if field=="short" and int(r[field]) else ink,False,"middle")
    bar(34,568,912,1,"#c5d2cd",0)
    label(34,596,"A call predicts at least five extra hours at or below 9 mph after setup. Missing reports can leave a call open.",16,ink)
    label(34,620,"Two related sets of station comparisons. No gusts, route limits or campsite observations.",15,muted)
    return "\n".join(parts+["</svg>",""])


if __name__=="__main__":
    (SUMMARY/"local_hours.svg").write_bytes(chart().encode("utf8"))
