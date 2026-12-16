"""Render the noon comparison from published aggregates. No private data."""
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
NAMES = {"CABOPULMO":"Cabo Pulmo", "LA_PAZ":"La Paz", "TODOSSANTOS_EMA":"Todos Santos",
         "SAN_FELIPE":"San Felipe", "SANQUINTIN":"San Quintín", "all":"All starts"}


def chart():
    with (ROOT/"sensor_sensitivity.csv").open(encoding="utf8") as f:
        rows = {(r["key"],r["method"]):r for r in csv.DictReader(f) if r["group"] in ("origin","all")}
    ink,muted,green,rust = "#14363e","#485d61","#006957","#a24118"
    data = ['<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="570" '
            'viewBox="0 0 1040 570" role="img" aria-labelledby="title desc">',
            '<title id="title">Two days of readings at the starting station</title>',
            '<desc id="desc">At noon, the correction found five extra three-hour gains from Cabo Pulmo, '
            'with ten calls there. It prevented three losing calls from La Paz but missed one gain from San Felipe. '
            'Across all starts, the change versus Thursday forecasts alone was +0.35 to +0.85 hours per start.</desc>',
            '<rect width="1040" height="570" fill="#fbfaf5"/>']

    def text(x,y,value,size=16,color=ink,bold=False,anchor="start"):
        data.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                    f'font-family="Arial, sans-serif" font-weight="{700 if bold else 400}" '
                    f'text-anchor="{anchor}">{escape(value)}</text>')

    def line(x,y,end,v,color,width=1):
        data.append(f'<line x1="{x}" x2="{end}" y1="{y}" y2="{v}" stroke="{color}" stroke-width="{width}"/>')

    def pos(x):
        return round(650+72*x,2)

    def fmt(x):
        return f"{x:+.2f}".replace("-","−") if x else "0"

    def counts(r):
        return r["met"]+" of "+r["calls"] if int(r["calls"]) else "No calls"

    text(34,34,"BAJA WIND    /    NOVEMBER–DECEMBER 2026    /    5 THURSDAYS",14,green,True)
    text(32,80,"Where did two days of local readings help?",32,ink,True)
    text(34,112,"Noon setup   ·   A hit means the move offered at least three extra equivalent hours at or below 9 mph.",17,muted)
    text(34,161,"Start",17,ink,True)
    text(233,161,"Starts",16,ink,True,"middle")
    text(385,149,"Hits among calls",16,ink,True,"middle")
    text(330,175,"IFS only",15,muted,False,"middle")
    text(445,175,"Adjusted",15,muted,False,"middle")
    text(752,149,"Change versus IFS in hours per start",16,ink,True,"middle")
    data.append('<rect x="20" y="413" width="1000" height="46" fill="#dfefe6" rx="5"/>')
    for v in range(-2,4):
        x = pos(v)
        text(x,175,str(v).replace("-","−"),14,muted,False,"middle")
        line(x,185,x,459,muted if v==0 else "#d9dfdb",1.5 if v==0 else 1)
    for i,(k,name) in enumerate(NAMES.items()):
        a,b = rows[k,"thursday"],rows[k,"recent"]
        y = 207+45*i+(4 if k=="all" else 0)
        lo,hi = float(b["delta_low"]),float(b["delta_high"])
        if not -2<=lo<=hi<=3:
            raise ValueError("Result outside chart scale")
        color = green if lo>0 else rust if hi<0 else muted
        text(34,y+6,name,18,ink,k=="all")
        text(233,y+6,b["starts"],17,muted,False,"middle")
        for x,r in ((330,a),(445,b)):
            text(x,y+6,counts(r),17,ink,k=="all","middle")
        line(pos(lo),y,pos(hi),y,color,7)
        for v in sorted({lo,hi}):
            data.append(f'<circle cx="{pos(v)}" cy="{y}" r="5" fill="{color}"/>')
        text(1008,y+6,fmt(lo) if lo==hi else f"{fmt(lo)} to {fmt(hi)}",16,color,True,"end")
    line(34,481,1006,481,"#b5c8c1")
    text(34,508,"The correction adds the recent local speed error only at the starting station. Staying earns zero extra hours.",16)
    text(34,535,"Ranges cover missing reports. Five weeks share stations and wind conditions. Gusts and road costs are excluded.",16,muted)
    return "\n".join(data+["</svg>",""])


if __name__=="__main__":
    (ROOT/"sensor.svg").write_bytes(chart().encode())
