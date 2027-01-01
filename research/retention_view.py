"""Rebuild the offline comparison from public counts. No campsite archive required."""
import argparse
import csv
from html import escape
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE/"retention_view.html"
OUTPUT = HERE/"summary"/"drive_retention.svg"
FIELDS = "n end missing grid late full morning measured retained small tie loss full_retained full_pass lower upper".split()
GROUPS = ("passed","other","largest","both","all","passed_only","largest_only")
VIEWS = ("all","first","5-7","8-11","12-40")


def read(name):
    with (HERE/"summary"/(name+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


def build():
    rows = {}
    for r in read("drive_retention"):
        key = r["group"]+"_"+r["view"]
        if key in rows:
            raise ValueError("Duplicate result")
        v = {k:int(r[k]) for k in FIELDS}
        if (min(v.values())<0 or v["full"]+v["morning"]!=v["measured"] or
            v["n"]!=sum(v[k] for k in FIELDS[1:7]) or
            v["measured"]!=v["retained"]+v["small"]+v["tie"]+v["loss"] or
            not v["full_pass"]<=v["full_retained"]<=min(v["full"],v["retained"]) or
            v["lower"]!=v["retained"] or v["upper"]!=v["n"]-v["measured"]+v["lower"]):
            raise ValueError("Inconsistent follow-up counts")
        rows[key] = dict(**v,median=float(r["opening_median"]) if r["opening_median"] else None)
    if set(rows)!={g+"_"+v for g in GROUPS for v in (VIEWS if g in GROUPS[:2] else ("all",))}:
        raise ValueError("Expected one result per comparison")
    for whole,parts in (("all_all",["passed_all","other_all"]),
                        ("passed_all",["both_all","passed_only_all"]),
                        ("largest_all",["both_all","largest_only_all"]),
                        *((g+"_all",[g+"_"+v for v in VIEWS[2:]]) for g in GROUPS[:2])):
        if any(rows[whole][k]!=sum(rows[p][k] for p in parts) for k in FIELDS):
            raise ValueError("Unbalanced groups")
    if rows["passed_all"]["n"]!=rows["largest_all"]["n"]:
        raise ValueError("Opening counts differ")
    return rows


def populated():
    prefix,start,tail = PAGE.read_text(encoding="utf8").partition("/*COUNTS*/")
    _,end,rest = tail.partition("/*END*/")
    if not start or not end:
        raise ValueError("Missing public result markers")
    return prefix+start+json.dumps(build(),separators=(",",":"),allow_nan=False)+end+rest


def chart():
    data = build()
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 452" width="940" height="452" role="img" aria-labelledby="title desc">',
           '<title id="title">Did the next forecast keep the five-hour gain?</title>',
           '<desc id="desc">Bars show shares of all opening cards. Unavailable updates are included. Counts on the right show retained gains among timely updates.</desc>',
           '<rect width="940" height="452" fill="#f7f7f0"/>',
           '<g font-family="Segoe UI,Arial,sans-serif" fill="#193f3d">']
    def label(x,y,value,size=17,bold=False,align="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{align}">{escape(value)}</text>')

    def rect(x,y,w,h,color):
        svg.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}"/>')

    colors = ["#107263","#bc532e","#ccd6d4"]
    label(28,44,"Did the next forecast keep the five-hour gain?",30,True)
    label(28,76,"Five days, noon setup  /  December 2026  /  All higher nearby picks gaining at least five hours",18)
    for x,color,title in zip((30,266,477),colors,("Kept five hours","Fell short","No timely update")):
        rect(x,105,16,16,color)
        label(x+25,120,title)
    label(908,120,"Kept / measured",16,True,"end")
    for i,(key,name) in enumerate((("passed","Planner tests"),("largest","Largest gains"),("other","Other cards"))):
        r = data[key+"_all"]
        y = 148+66*i
        label(28,y+23,name,19,True)
        x = 213
        for count,color in zip((r["retained"],r["measured"]-r["retained"],r["n"]-r["measured"]),colors):
            w = 528*count/r["n"]
            if w:
                rect(x,y,w,32,color)
            x += w
        label(908,y+24,f'{r["retained"]} / {r["measured"]}',21,True,"end")
    label(28,355,"Each bar includes all opening cards in that group. Other cards missed at least one planner test.")
    label(28,385,"Largest gains selects the same number per forecast as the planner. The two groups overlap.")
    label(28,425,"Forecast persistence only  /  Modified ECMWF IFS via Open-Meteo  /  CC BY 4.0",15)
    return "\n".join([*svg,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    verify = parser.parse_args().verify
    for path,content in ((PAGE,populated()),(OUTPUT,chart())):
        if verify:
            if path.read_text(encoding="utf8")!=content:
                raise ValueError("Refresh "+path.name)
        else:
            path.write_text(content,encoding="utf8",newline="")
