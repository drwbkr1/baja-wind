"""Draw the four-day comparison from the three portable public tables."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"stay_time.svg"


def read(name,fields):
    with (ROOT/("stay_"+name+".csv")).open(encoding="utf8",newline="") as f:
        data = {}
        for row in csv.DictReader(f):
            if row["first"]!="0" or row["days"]!="4":
                continue
            k = tuple(row[t] for t in fields)
            if k in data:
                raise ValueError("Repeated comparison")
            data[k] = {t:int(v) for t,v in row.items() if t not in ("rule","omit_low","omit_high")}
    return data


def cases():
    counts = read("time",["setup"])
    rules = read("checks",["rule"])
    changes = read("changes",["rule","setup"])
    values = []
    for hour,label in [("9","9 AM"),("12","Noon"),("15","3 PM"),("17","5 PM")]:
        row = counts[hour,]
        r = changes["consistency",hour]
        k = rules["consistency",]
        n = row["tie"]
        other,late,clear = row["tie_other"],row["tie_setup"],row["tie_clear"]
        if not (row["stay"]==k["stays"]==r["stays"] and n==90 and other+late+clear==n
                and min(other,late,clear)>=0 and k["alone"]==late+clear
                and r["changed"]-r["lower_rank"]==clear):
            raise ValueError("Inconsistent counts of two-day improvements")
        values.append((label,other,late,clear))
    return values


def chart():
    data = cases()
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 450" width="920" height="450" role="img" aria-labelledby="title desc">',
           '<title id="title">Two better days out of four</title>',
           '<desc id="desc">Out of 90 leading alternatives, 78 failed at least one other check. Twelve had enough hours at noon and nine still did at 3 PM. All remained stays.</desc>',
           '<rect width="920" height="450" fill="#f8f7ef"/><g fill="#193e3d" font-family="Arial,sans-serif">']
    def text(x,y,t,size=16,bold=False,anchor="start",color="#193e3d"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}" fill="{color}">{escape(str(t))}</text>')
    def bar(x,y,w,color):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="32" rx="4" fill="{color}"/>')
    text(28,42,"When only two of four days looked better",28,True)
    text(28,73,"90 stay decisions had a leading alternative with a Daytime gain of at least ten points on exactly two days.")
    text(28,105,"78 also failed another check. The same 12 remaining drives are shown at four possible setup times.",17,True)
    for x,label in [(28,"Set up by"),(151,"Still gain 4+ hours"),(655,"Now short"),(887,"Total")]:
        text(x,156,label,15,True,"end" if x==887 else "start")
    for i,(label,_,late,clear) in enumerate(data):
        y = 172+44*i
        text(28,y+22,label,18,True)
        for j in range(clear+late):
            bar(151+j*36,y,32,"#126f60" if j<clear else "#ad572d")
        text(604,y+22,clear,18,True)
        text(690,y+22,late,18,True,"middle","#8b3f1b")
        text(887,y+22,late+clear,18,False,"end")
    text(28,377,"Green squares still meet the hours test. Rust squares fall short after setup. Every row uses the same trips.")
    text(28,405,"These are forecasts. None of the twelve drives passed the requirement for three better days.")
    text(28,432,"Baja Wind   /   December 2026   /   Modified ECMWF IFS via Open-Meteo, CC BY 4.0",14)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    image = chart()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8")!=image:
            raise ValueError("Refresh stay_time.svg")
    else:
        OUTPUT.write_text(image,encoding="utf8",newline="")
