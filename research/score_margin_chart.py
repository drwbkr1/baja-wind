"""Draw the two selections from public counts with one square per opening card."""
import argparse
import csv
from html import escape
from pathlib import Path

FOLDER = Path(__file__).resolve().parent/"summary"
OUTPUT = FOLDER/"score_margin.svg"


def chart():
    with (FOLDER/"score_margin.csv").open(encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["group"]=="all" and r["first"]=="0"]
    fields = ("n","measured","lost","retained")
    groups = {r["view"]:{k:int(r[k]) for k in fields} for r in rows}
    if len(rows)!=len(groups) or groups["flag"]["n"]!=groups["smallest"]["n"]:
        raise ValueError("Expected equal selections")
    for total,only in (("flag","flag_only"),("smallest","smallest_only")):
        if any(groups[total][k]!=groups["both"][k]+groups[only][k] for k in fields):
            raise ValueError("Overlap does not balance")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="940" height="426" viewBox="0 0 940 426" role="img" aria-labelledby="title desc">',
           '<title id="title">Did the next forecast still offer five extra hours?</title>',
           '<desc id="desc">Each square is one card. Rows separate shared selections from those unique to either method. Shortfalls are counted only among timely updates.</desc>',
           '<rect width="940" height="426" fill="#f8f7ef"/><g font-family="Arial, sans-serif" fill="#153e3c">']
    def text(x,y,label,size=17,weight=400,anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(label)}</text>')
    def square(x,y,color):
        svg.append(f'<rect x="{x}" y="{y}" width="16" height="16" rx="3" fill="{color}"/>')
    colors = ("#ac4b26","#137362","#c4d2ce")
    text(28,45,"Did the next forecast still offer five extra hours?",31,700)
    text(28,78,"Five days, noon setup   /   December 2026   /   Each square represents one comparison",18)
    for x,label,color in zip((29,193,368),("Fell short","Kept 5+ hours","No timely update"),colors):
        square(x,109,color)
        text(x+24,123,label)
    text(910,123,"Shortfalls / updates",16,700,"end")
    for i,(key,name) in enumerate((("both","Both methods"),("flag_only","Cutoff check only"),
                                   ("smallest_only","Small gain only"))):
        r = groups[key]
        counts = (r["lost"],r["retained"],r["n"]-r["measured"])
        if min(counts)<0 or sum(counts)!=r["n"] or r["n"]>26:
            raise ValueError("Check the chart scale and outcome partitions")
        y = 172+58*i
        text(28,y,name,18,700)
        x = 220
        for n,color in zip(counts,colors):
            for _ in range(n):
                square(x,y-14,color)
                x += 20
        text(910,y,f'{r["lost"]} / {r["measured"]}',20,700,"end")
    text(28,341,"The cutoff check flagged a shortfall at 75 or 85. The other method picked the smallest gains at 80.")
    text(28,369,"Both picked the same number per forecast. The last two rows show where their choices differed.")
    text(28,405,"Forecast revisions only   /   Modified ECMWF IFS via Open-Meteo   /   CC BY 4.0",14)
    return "\n".join([*svg,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    if parser.parse_args().verify:
        if chart()!=OUTPUT.read_text(encoding="utf8"):
            raise ValueError("Chart differs from public table")
    else:
        OUTPUT.write_text(chart(),encoding="utf8",newline="")
