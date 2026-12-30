"""Draw the five-day update comparison using only the public table."""
import argparse
import csv
from html import escape
from math import isfinite
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
LABELS = {
    "raw":"Raw IFS", "local_offset":"Station speed correction", "local_rate":"Station hourly rate",
    "donor_rate":"Other region’s hourly rate", "speed":"Speed model", "clock":"+ Time of day and stay",
    "direction":"+ Wind direction", "geography":"+ Terrain and ocean",
    "reverse":"Reversed terrain bearings",
}


def draw(rows):
    data = [r for r in rows if r["issue"] == r["sector"] == r["donors"] == "all"]
    index = {r["method"]:r for r in data}
    if set(index) != set(LABELS) or len(data) != len(index):
        raise ValueError("Expected exactly one pooled row per predictor")
    ink, gray, teal, rust = "#143746", "#445e6d", "#006f63", "#a5431f"
    muted, bg = "#d5e0dc", "#fbfcfa"
    shapes, alt = [], []
    def text(x,y,s,size=16,color=ink,bold=False,anchor="start"):
        shapes.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
                      f'fill="{color}" font-weight="{700 if bold else 400}">{escape(s)}</text>')
    def line(x,y,x2,y2,color=muted,w=1):
        shapes.append(f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" stroke="{color}" '
                      f'stroke-width="{w}" stroke-linecap="round"/>')
    def signed(v,digits=2):
        return (f"{v:+.{digits}f}" if v else "0").replace("-","−")
    def xp(v):
        return round(698 + 233*v, 2)

    text(28,33,"BAJA WIND    /    FIVE HISTORICAL WEEKS    /    NOV–DEC 2026",14,teal,True)
    text(28,77,"Would Tuesday’s forecast improve Monday’s plan?",32,bold=True)
    text(28,110,"The same five days at both stations, with noon setup after a move. Positive changes favor Tuesday.",19,gray)
    text(28,154,"Prediction method",17,bold=True)
    text(28,176,"October model fits held fixed",14,gray)
    text(337,154,"Error reduction",16,bold=True,anchor="middle")
    text(337,176,"Brier score",14,gray,anchor="middle")
    text(454,154,"Changes",16,bold=True,anchor="middle")
    text(454,176,"In 40 starts",14,gray,anchor="middle")
    text(539,154,"Change in equivalent hours per start",17,bold=True)
    for value in (-.6,-.3,0,.3,.6):
        text(xp(value),176,signed(value,1),14,gray,anchor="middle")
    for i in range(0,len(LABELS),2):
        shapes.append(f'<rect x="16" y="{189+44*i}" width="1048" height="44" rx="5" fill="#edf3ef"/>')
    for value in (-.6,-.3,0,.3,.6):
        line(xp(value),189,xp(value),584,muted if value else gray,1 if value else 1.6)

    for i,(key,name) in enumerate(LABELS.items()):
        r = index[key]
        err = float(r["monday_brier"])-float(r["tuesday_brier"])
        n,shared,m = (int(r[k+"_calls"]) for k in ("keep","confirm","replan"))
        changed = n+m-2*shared
        lo,hi = float(r["change_low"]),float(r["change_high"])
        if not (int(r["starts"]) == 40 and int(r["complete"]) == 1180 and 0 <= shared <= min(n,m)
                and n+m-shared <= 40 and isfinite(err) and -.78 <= lo <= hi <= .78):
            raise ValueError("Invalid denominator, decision counts or plot range")
        interval = signed(lo) if lo == hi else signed(lo)+" to "+signed(hi)
        alt.append(f"{name}. Error reduction {signed(err,4)}. {changed} changes. Hours {interval}.")
        y = 211+44*i
        color = teal if lo>0 else rust if hi<0 else gray
        text(28,y+6,name,17,bold=i==0)
        text(337,y+6,signed(err,4),17,teal if err>0 else rust if err<0 else gray,True,"middle")
        text(454,y+6,str(changed),17,ink,True,"middle")
        if lo != hi:
            line(xp(lo),y,xp(hi),y,color,6)
            for v in (lo,hi):
                line(xp(v),y-7,xp(v),y+7,color,2)
        else:
            shapes.append(f'<circle cx="{xp(lo)}" cy="{y}" r="5" fill="{color}"/>')
        text(891,y+6,interval,17,color,True)
    line(28,600,1052,600)
    text(28,628,"Lines show the range allowed by missing readings. Dots mark a single value. Six passing readings equal one hour.",16)
    text(28,653,"Hourly error uses 1,180 complete station hours. The travel comparison keeps every start, including decisions to stay.",16)
    text(28,686,"Baja Wind calculations    ·    Modified ECMWF IFS via Open-Meteo    ·    SMN, CONAGUA station reports",14,gray)
    return "\n".join(['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="708" viewBox="0 0 1080 708" '
                      'font-family="Arial, sans-serif" role="img" aria-labelledby="title desc">',
                      '<title id="title">Tuesday versus Monday for the same five days</title>',
                      '<desc id="desc">'+escape(" ".join(alt))+'</desc>',
                      f'<rect width="1080" height="708" fill="{bg}"/>',*shapes,'</svg>',''])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    with (SUMMARY/"drive_update.csv").open(encoding="utf8") as stream:
        figure = draw(csv.DictReader(stream))
    path = SUMMARY/"drive_update.svg"
    if parser.parse_args().verify:
        if path.read_text(encoding="utf8") != figure:
            raise ValueError("Drive update figure differs from table")
    else:
        path.write_text(figure,encoding="utf8",newline="\n")
