"""Check the offline explorer and draw a chart using public results only."""
import argparse
import csv
from html import escape
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE/"transfer_view.html"
OUTPUT = HERE/"summary"/"daily_transfer.svg"
LABELS = {"raw":"Original IFS","constant":"Fixed correction","speed":"Speed","clock":"Speed and time",
          "direction":"Wind direction","hill":"Terrain","sea":"Ocean","both":"Terrain and ocean",
          "reverse":"Opposite bearing"}


def read(name):
    with (HERE/"summary"/(name+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


def build():
    days = {(r["issue"],r["view"],r["method"]):r for r in read("daily_transfer") if r["rule"]=="main"}
    hours = {(r["issue"],r["sector"],r["method"]):r for r in read("transfer_hours")}
    drops = {(r["issue"],r["sector"],r["method"],int(r["omitted"])):r for r in read("transfer_omissions")}
    summary = {}
    for issue in ("tuesday","monday"):
        summary[issue] = {}
        for region in ("all","north","south"):
            view = "all" if region=="all" else "sector_"+region
            base = days[issue,view,"raw"]
            group = dict(total=int(base["possible"]),n=int(base["n"]),
                         hours=int(hours[issue,region,"raw"]["n"]),methods={})
            for method in LABELS:
                row = days[issue,view,method]
                hour = hours[issue,region,method]
                if int(row["n"])!=group["n"] or int(hour["n"])!=group["hours"]:
                    raise ValueError("Unmatched comparison")
                item = dict(hit=int(row["hit"]),fixed=int(row["fix_raw"]),lost=int(row["lose_raw"]),
                            mae=float(hour["mae"]),excess=float(row["excess"]),adverse=int(row["adverse"]))
                if int(base["hit"])+item["fixed"]-item["lost"]!=item["hit"]:
                    raise ValueError("Paired counts changed")
                if region!="all":
                    item["drop"] = []
                    for i in range(1,4):
                        trial = drops[issue,region,method,i]
                        if int(trial["n"])!=group["n"]:
                            raise ValueError("Changed omission denominator")
                        item["drop"].append([int(trial["hit"]),int(trial["changed"])])
                group["methods"][method] = item
            summary[issue][region] = group
    return summary


def populated():
    template = PAGE.read_text(encoding="utf8")
    prefix,first,tail = template.partition("/*RESULTS*/")
    _,end,rest = tail.partition("/*END*/")
    if not (first and end):
        raise ValueError("Explorer data markers missing")
    return prefix+first+json.dumps(build(),separators=(",",":"),allow_nan=False)+end+rest


def chart():
    group = build()["tuesday"]["all"]
    n = group["n"]
    dark,green,muted = "#173f42","#086455","#4c676a"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 910 536" role="img" aria-labelledby="t d">',
           '<title id="t">Which corrections picked the calmer station?</title>',
           '<desc id="d">Speed and time reduced hourly errors but kept all the same choices. Terrain and '
           'ocean combined fixed two choices and lost four compared with the original forecast.</desc>',
           '<rect width="910" height="536" fill="#f6f8f3" rx="12"/><g font-family="Arial, sans-serif">']

    def text(x,y,value,size=16,bold=False,color=dark,align="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{align}" fill="{color}">{escape(str(value))}</text>')

    def bar(x,y,width,color):
        svg.append(f'<rect x="{x:.2f}" y="{y}" width="{width:.2f}" height="19" fill="{color}"/>')

    text(27,37,"When smaller wind errors leave the choice unchanged",28,True)
    text(27,70,"Tuesday forecast   /   Five autumn weeks   /   Each correction trained in the opposite region",17,False,muted)
    text(27,115,"Method",16,True)
    text(308,115,"Hourly error",16,True,align="end")
    text(435,115,"Lost",16,True,"#933f25","end")
    text(588,115,"Fixed",16,True,green)
    text(878,115,f"Correct out of {n}",16,True,align="end")
    svg.append('<path d="M27 126H878 M514 132V448" stroke="#a7bdb6"/>')
    for i,(k,label) in enumerate(LABELS.items()):
        row = group["methods"][k]
        y = 153+i*35
        strong = k in ("raw","clock","both")
        text(27,y,label,17,strong)
        text(308,y,f'{row["mae"]:.2f} mph',17,strong,align="end")
        if k!="raw":
            for side,key,color in ((-1,"lost","#a14425"),(1,"fixed",green)):
                count = row[key]
                w = 11*count
                if w:
                    bar(514-w if side<0 else 514,y-15,w,color)
                text(514+side*(w+9),y,count,16,True,color,"end" if side<0 else "start")
        text(839,y,row["hit"],18,strong,align="middle")
    text(27,480,"Lost and fixed count daily choices that changed compared with the original IFS forecast.",16,True)
    text(27,510,f'Hourly error uses {group["hours"]:,} complete station hours. Each daily choice compares two stations.',16,False,muted)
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
