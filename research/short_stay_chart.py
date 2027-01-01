"""Render the fixed-drive patterns using the public counts alone."""
import argparse
import csv
from html import escape
from pathlib import Path

FOLDER = Path(__file__).resolve().parent/"summary"
OUTPUT = FOLDER/"short_stay.svg"


def chart():
    def read(name):
        with (FOLDER/(name+".csv")).open(encoding="utf8",newline="") as f:
            return [r for r in csv.DictReader(f) if r["first"]=="0"]

    paths = [(tuple(int(r[k]) for k in ("two","three","four","five")),int(r["n"]))
             for r in read("short_patterns")]
    totals = read("short_stay")
    if len(paths)!=len({p for p,n in paths}) or len(paths)!=6 or len(totals)!=4:
        raise ValueError("Check the layout and length groups")
    for i,r in enumerate(totals):
        if int(r["days"])!=2+i or sum(n for p,n in paths)!=int(r["n"]) or \
           sum(p[i]*n for p,n in paths)!=int(r["passed"]):
            raise ValueError("Counts disagree")
    changed = sum(n for p,n in paths if p[1] and not p[2])
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="574" viewBox="0 0 900 574" role="img" aria-labelledby="title desc">',
           '<title id="title">Would the same drive work for fewer days?</title>',
           '<desc id="desc">Each row groups trips with the same sequence of forecast decisions. Read across to follow each group from two through five days.</desc>',
           '<rect width="900" height="574" fill="#f8f7ef"/><g font-family="Arial, sans-serif">']

    def text(x,y,label,size=17,bold=False,color="#173f3a",anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}" text-anchor="{anchor}">{escape(str(label))}</text>')

    text(32,48,"Would the same drive work for fewer days?",32,True)
    text(32,82,"Each row follows the same trips. Only the last date changes.",19)
    text(34,130,"Trips",18,True)
    for i,r in enumerate(totals):
        text(330+151*i,130,r["days"]+" days",18,True,anchor="middle")
    for j,(pattern,n) in enumerate(sorted(paths,reverse=True)):
        y = 145+45*j
        text(57,y+25,n,20,True,anchor="end")
        svg.append(f'<rect x="72" y="{y+9}" rx="3" width="{n*11}" height="18" fill="#809b92"/>')
        for i,ok in enumerate(pattern):
            x = 330+151*i
            color = "#14695d" if ok else "#f4ded0"
            svg.append(f'<rect x="{x-71}" y="{y}" width="142" height="37" rx="5" fill="{color}"/>')
            text(x,y+25,"Pass" if ok else "Falls short",17,True,"white" if ok else "#853714","middle")
    text(34,451,"Passing trips",19,True)
    for i,r in enumerate(totals):
        text(330+151*i,451,r["passed"]+" of "+r["n"],19,True,anchor="middle")
    text(32,495,f"{changed} trips passed at three days, fell short at four and passed again at five.",20,True)
    text(32,527,"December 2026   /   Noon setup   /   Direct distance   /   All selected trips passed at five days",16)
    text(32,554,"Forecast replay only   /   Modified ECMWF IFS via Open-Meteo   /   CC BY 4.0",14)
    return "\n".join([*svg,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    if parser.parse_args().verify:
        if chart()!=OUTPUT.read_text(encoding="utf8"):
            raise ValueError("Chart differs from public counts")
    else:
        OUTPUT.write_text(chart(),encoding="utf8",newline="")
