"""Render the noon road and wind comparison from the public results."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"wind_distance.svg"


def render():
    with (ROOT/"wind_distance_detours.csv").open(encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r["scope"],r["setup"],r["extra"])==("both","12","25")]
    lookup = {r["example"]:r for r in rows}
    if len(rows)!=3 or len(lookup)!=3:
        raise ValueError("Missing or repeated example")
    ink,muted = "#153c42","#446065"
    colors = ("#006b63","#ffbd61","#d9e3e3")
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 408" role="img" aria-labelledby="t d">',
           '<title id="t">Would a shorter drive be enough?</title>',
           '<desc id="d">Of 157 proposed moves, shortening the drive alone could rescue seven with calmer wind '
           'here, ten with stronger wind there and nine with a change at both camps.</desc>',
           '<rect width="940" height="408" rx="12" fill="#f7faf8"/>','<g font-family="Arial, sans-serif">']

    def text(x,y,label,size=16,color=ink,bold=False,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{anchor}">{escape(str(label))}</text>')

    def rect(x,y,w,h,color):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')

    text(26,42,"Would a shorter drive be enough?",29,bold=True)
    text(26,75,"157 moves still qualify under the original forecast with a hypothetical 25 km detour and noon setup.",18,muted)
    for x,c,label in zip((26,240,509),colors,("Still passes","Shorter drive would work","Shorter drive would still fail")):
        rect(x,105,16,16,c)
        text(x+24,119,label,16,bold=True)
    for i,(key,name) in enumerate((("calmer","2 mph calmer here"),("windier","2 mph windier there"),
                                   ("split","1 mph change at each"))):
        row = lookup[key]
        counts = [int(row[k]) for k in ("pass_road","shorter")]
        counts.append(sum(int(row[k]) for k in ("both","late","other","floor","distance","no_entry")))
        if sum(counts)!=157 or row["proposed"]!="157" or min(counts)<7:
            raise ValueError("Check partition or scale")
        y = 153+i*59
        text(26,y+25,name,17)
        x = 235
        for j,(k,c) in enumerate(zip(counts,colors)):
            width = round(k*4.3,1)
            rect(x,y,width,40,c)
            text(round(x+width/2,2),y+26,k,17,ink if j else "white",True,"middle")
            x = round(x+width,1)
    text(26,351,"A change at each camp means 1 mph calmer here and 1 mph windier there. Each row reuses the same moves.",16,muted)
    text(26,380,"The nine moves in the last orange segment cover four routes. Actual road lengths are unknown.",16,muted)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    figure = render()
    if args.verify:
        if figure!=OUTPUT.read_text(encoding="utf8"):
            raise ValueError("Distance chart changed")
    else:
        OUTPUT.write_text(figure,encoding="utf8",newline="")
