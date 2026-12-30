"""Render the public timing comparison using only the grouped counts."""
import csv
from html import escape
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
OUTPUT = SUMMARY/"two_hours.svg"


def chart():
    with (SUMMARY/"two_hours_blocks.csv").open(encoding="utf8",newline="") as stream:
        row, = [r for r in csv.DictReader(stream) if r["period"]=="extension" and
                r["method"]=="raw" and r["issue"]==r["sector"]==r["donors"]=="all"]
    n = int(row["offered"])
    ink,teal,rust,gray = "#123840","#11685f","#a34824","#c8d4d5"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="418" viewBox="0 0 920 418" '
           'role="img" aria-labelledby="title desc">',
           '<title id="title">How long did the forecast stretch hold?</title>',
           f'<desc id="desc">Of {n} station days with a forecast stretch, {row["met"]} met the wind limit '
           f'for the first two hours and {row["whole_met"]} for the entire stretch. '
           'Some days had missing reports.</desc>',
           '<rect width="920" height="418" fill="#fbfaf5"/>']

    def label(x,y,text,size=17,color=ink,bold=False,anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-weight="{700 if bold else 400}" '
                   f'font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(text)}</text>')

    def box(x,y,width,height,color):
        svg.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}"/>')

    label(32,35,"BAJA WIND    /    STATION REPLAY    /    30 NOV & 7 DEC 2026",14,teal,True)
    label(32,79,"How long did the forecast stretch hold?",32,ink,True)
    label(32,110,f"IFS suggested two or more hours at 9 mph or less on {n} of {row['days']} station days.")
    for x,color,text in [(32,teal,"All reports passed"),(293,rust,"At least one exceeded 9 mph"),
                         (650,gray,"Missing evidence")]:
        box(x,144,16,16,color)
        label(x+24,158,text,16)
    for y,name,prefix in [(187,"First two hours",""),(253,"Full stretch","whole_")]:
        label(32,y+30,name,18,ink,True)
        x = 218
        for key,color in zip(("met","failed","unknown"),(teal,rust,gray)):
            value = int(row[prefix+key])
            length = 666*value/n
            box(x,y,length,48,color)
            if value:
                label(x+length/2,y+31,str(value),20,ink if color==gray else "#ffffff",True,"middle")
            x += length
        if abs(x-884)>1e-6:
            raise ValueError("Counts do not sum to offered days")
    label(32,343,"Both rows use the same dates. The full stretch can last up to eight hours.",18,ink,True)
    label(32,376,"Six scheduled speed reports per hour. A gap with no observed excess leaves the result unknown.",16)
    label(32,401,"Modified ECMWF IFS via Open-Meteo   ·   SMN, CONAGUA SIVEA   ·   Exploratory station comparison",14,teal)
    return "\n".join(svg+["</svg>",""])


if __name__=="__main__":
    OUTPUT.write_text(chart(),encoding="utf8",newline="")
