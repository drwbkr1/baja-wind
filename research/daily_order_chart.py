"""Draw the public daily station comparison from aggregate CSV files only."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"daily_order.svg"


def read(name):
    with (ROOT/(name+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


def render():
    order = {r["group"]:r for r in read("daily_order") if r["rule"]=="main" and r["slice"]=="all"}
    approaches = {r["method"]:r for r in read("daily_methods") if r["group"]=="all"}
    n = int(order["all"]["n"])
    if int(order["tie"]["n"]) or n!=sum(int(order[k]["n"]) for k in ("agree","switch")):
        raise ValueError("Review forecast ties")
    ink,muted = "#123b42","#455f62"
    colors = ("#12645b","#ffdca2","#a84227")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 906 596" role="img" aria-labelledby="t d">',
           '<title id="t">How often did Tuesday pick the calmer station?</title>',
           '<desc id="d">The newer run more often picked the calmer station when both agreed. '
           'A correction using each station’s own history did better overall.</desc>',
           '<rect width="906" height="596" rx="14" fill="#f5f8f5"/><g font-family="Arial, sans-serif">']

    def text(x,y,label,size=16,weight=400,fill=ink,anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{fill}">{escape(str(label))}</text>')

    def bar(x,y,width,height,fill):
        svg.append(f'<rect x="{x:.3f}" y="{y}" width="{width:.3f}" height="{height}" fill="{fill}"/>')

    text(30,37,"BAJA WIND     /     DAILY STATION COMPARISON",14,700,"#12645b")
    text(875,37,"NOV – DEC 2026",14,700,muted,"end")
    text(30,79,"How often did Tuesday pick the calmer station?",31,700)
    text(30,110,"Each comparison covers one station pair for one day. Bars show shares, labels show counts.",17,400,muted)
    for x,color,label in zip((31,242,538),colors,("Calmer station","Windier by less than 2 mph","Windier by 2 mph or more")):
        bar(x,138,16,16,color)
        text(x+25,152,label)
    for i,(key,label) in enumerate((("agree","Same pick"),("switch","Switched"))):
        row = order[key]
        hit,wrong,adverse,total = (int(row[k]) for k in ("hit","wrong","adverse","n"))
        if hit+wrong!=total or not 0<adverse<wrong:
            raise ValueError("Review matched categories")
        y = 196+i*57
        text(31,y-1,label,18,700)
        text(31,y+18,f"{total} comparisons",14,400,muted)
        x = 183
        for value,color in zip((hit,wrong-adverse,adverse),colors):
            width = 578*value/total
            bar(x,y-19,width,40,color)
            text(round(x+width/2,2),y+7,value,17,700,ink if color==colors[1] else "white","middle")
            x+=width
        text(875,y+8,f"{hit/total:.1%}",23,700,colors[0],"end")
    bar(30,303,845,1,"#bbcfc8")
    text(30,341,"How did simpler choices compare?",23,700)
    text(875,341,f"Correct out of {n}",16,700,muted,"end")
    for j,(key,label) in enumerate((("tuesday","Tuesday forecast"),("sunday","Repeat Sunday’s observations"),
                                   ("monday","Keep Monday’s forecast"),("october","October average by station"),
                                   ("corrected","Tuesday with station corrections"))):
        row = approaches[key]
        if int(row["n"])!=n:
            raise ValueError("Methods need a shared denominator")
        y = 376+32*j
        hit = int(row["hit"])
        text(31,y+5,label,16,700 if j==4 else 400)
        bar(301,y-8,504,16,"#dae5e0")
        bar(301,y-8,504*hit/n,16,colors[0] if j==4 else "#547784")
        text(875,y+6,hit,18,700,ink,"end")
    text(30,554,"Five weeks  ·  Four overlapping pairs  ·  9 AM to 5 PM local  ·  IFS and SMN reports",15,400,muted)
    text(30,578,"Station corrections use October readings from the same instruments. Campsite performance is unknown.",15,400,muted)
    return "\n".join([*svg,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    text = render()
    if parser.parse_args().verify:
        if OUTPUT.read_text(encoding="utf8")!=text:
            raise ValueError("Figure changed")
    else:
        with OUTPUT.open("x",encoding="utf8",newline="") as out:
            out.write(text)
