"""Display simultaneous station evidence using the grouped public table only."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"gain_evidence.svg"
COLUMNS = ("gains","both_calm","losses","both_windy")
GROUPS = {"both":"Both forecasts","monday":"Monday only","tuesday":"Tuesday only","neither":"Neither"}


def render():
    with (ROOT/"evidence_groups.csv").open(encoding="utf8",newline="") as f:
        groups = [r for r in csv.DictReader(f) if r["sample"]=="moves" and r["view"]=="pooled"]
    if [r["group"] for r in groups]!=list(GROUPS):
        raise ValueError("Review forecast categories")
    ink,muted = "#163e42","#455e62"
    fills = ("#0b665a","#aed8d2","#ffcc96","#d2dbdf")
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 508" role="img" aria-labelledby="t d">',
           '<title id="t">Which station was calm at the same minute?</title>',
           '<desc id="d">When both forecasts favored moving, a calm destination and windy origin occurred '
           'more often than when only one favored moving. Both stations were often calm.</desc>',
           '<rect width="900" height="508" rx="12" fill="#f7f9f6"/>','<g font-family="Arial, sans-serif">']

    def label(x,y,text,size=16,color=ink,bold=False,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{anchor}" fill="{color}">{escape(str(text))}</text>')

    def block(x,y,w,h,color):
        out.append(f'<rect x="{x:.3f}" y="{y}" width="{w:.3f}" height="{h}" fill="{color}"/>')

    label(25,41,"Was the destination calm when the starting point was windy?",26,bold=True)
    label(25,72,"14 Monday move proposals    /    Five autumn weeks    /    9 mph wind threshold",17,muted)
    for x,c,name in zip((25,264,456,690),fills,("Destination only","Both calm","Starting point only","Both windy")):
        block(x,101,18,18,c)
        label(x+27,116,name)
    label(25,167,"Hour favored by",16,bold=True)
    label(203,167,"Share of simultaneous station readings",16,bold=True)
    label(872,167,"Pairs",16,bold=True,anchor="end")
    for j,row in enumerate(groups):
        n = int(row["matched"])
        counts = [int(row[k]) for k in COLUMNS]
        if min(counts)<0 or sum(counts)!=n or n<=0:
            raise ValueError("Review paired counts")
        y = 204+56*j
        label(25,y+6,GROUPS[row["group"]],17,bold=j==0)
        label(872,y+6,f"{n:,}",17,bold=True,anchor="end")
        x = 203
        for i,(c,count) in enumerate(zip(fills,counts)):
            width = 581*count/n
            if width:
                block(x,y-19,width,38,c)
                value = f"{100*count/n:.1f}%"
                label(round(x+width/2),y+6,value,16 if width>=56 else 14,"white" if i==0 else ink,True,"middle")
            x+=width
    label(25,431,"Only dark teal indicates calm wind gained by moving. Light teal means staying was calm too.",16,bold=True)
    label(25,458,"Each pair uses one scheduled ten-minute mark. Missing pairs are excluded here.",16,muted)
    label(25,484,"The same stations and weather recur. These counts describe wind speed at stations.",16,muted)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    body = render()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8")!=body:
            raise ValueError("Station evidence figure changed")
    else:
        OUTPUT.write_text(body,encoding="utf8",newline="")
