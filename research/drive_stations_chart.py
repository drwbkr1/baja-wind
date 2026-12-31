"""Show how much of the road sample has a separate wind reference at each end."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"drive_stations.svg"


def render():
    with (ROOT/"drive_stations_distance.csv").open(encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["sample"]=="fit"
                and r["inventory"]=="catalog" and r["radius"]!="any"]
    if [r["radius"] for r in rows]!=["10","25","50"]:
        raise ValueError("Review radius choices")
    ink,muted,teal,red = "#143d42","#405f63","#006b60","#a54324"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 420" role="img" aria-labelledby="t d">',
           '<title id="t">Can we measure the wind at both camps?</title>',
           '<desc id="d">Each mark counts one of 13 routes. The nearest stations belong to separate '
           'groups at both ends of zero routes at 10 km, two at 25 km, and seven at 50 km.</desc>',
           '<rect width="920" height="420" rx="12" fill="#f4f8f6"/>','<g font-family="Arial, sans-serif">']

    def text(x,y,t,size=16,color=ink,bold=False):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'fill="{color}">{escape(str(t))}</text>')

    text(28,45,"Can we measure the wind at both camps?",30,bold=True)
    text(28,79,"139 proposals reduced to 13 routes. Each mark counts one route at that search radius.",18,muted)
    text(28,123,"Radius",17,bold=True)
    text(155,123,"Separate station groups",17,teal,True)
    text(474,123,"Same group",17,red,True)
    text(663,123,"Missing at either end",17,bold=True)
    for i,r in enumerate(rows):
        a,b,c = int(r["paired"]),int(r["both"])-int(r["paired"]),int(r["one"])+int(r["neither"])
        if sum((a,b,c))!=int(r["routes"]) or (a,b,c)!=[(0,1,12),(2,2,9),(7,3,3)][i]:
            raise ValueError("Review labels for changed coverage")
        y = 164+i*58
        text(28,y+7,r["radius"]+" km",21,bold=True)
        for x,n,color in ((155,a,teal),(474,b,red),(663,c,ink)):
            text(x,y+7,n,22,color,True)
        for j in range(a):
            out.append(f'<circle cx="{201+28*j}" cy="{y}" r="10" fill="{teal}"/>')
        for j in range(b):
            x = 523+27*j
            out.append(f'<path d="M{x} {y-11}l11 11 -11 11 -11 -11Z" fill="{red}"/>')
        for j in range(c):
            out.append(f'<rect x="{706+15*j}" y="{y-10}" width="9" height="20" rx="2" fill="#829292"/>')
    out.append('<path d="M28 319H892" stroke="#bbcfc9"/>')
    text(28,350,"The only route with a station near both camps at 10 km used the same one twice.",19,bold=True)
    text(28,378,"Nearest of 33 stations per camp. Groups link stations within 10 km or on the same forecast point.",17,muted)
    text(28,402,"A larger radius can reach more stations, even across a ridge or bay.",16,muted)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    figure = render()
    if args.verify:
        if figure!=OUTPUT.read_text(encoding="utf8"):
            raise ValueError("Changed station coverage figure")
    else:
        OUTPUT.write_text(figure,encoding="utf8",newline="")
