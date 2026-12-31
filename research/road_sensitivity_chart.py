"""Draw the mixed-road sensitivity comparison from public counts alone."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"road_sensitivity.svg"


def render():
    with (ROOT/"road_sensitivity.csv").open(encoding="utf8",newline="") as f:
        values = {(r["example"],r["category"]):int(r["cases"])
                  for r in csv.DictReader(f) if r["group"]=="mixed"}
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 924 438" role="img" aria-labelledby="t d">',
           '<title id="t">Do any road estimates still fit when wind changes?</title>',
           '<desc id="d">Of 19 proposals with mixed surface results, three retain at least one fit '
           'when the wind changes by one mph at each end. Twelve fail at direct distance and '
           'four more exceed the new limit on all four tests.</desc>',
           '<rect width="924" height="438" rx="14" fill="#f5f8f5"/>',
           '<g font-family="Arial, sans-serif" fill="#173d40">']

    def label(x,y,text,size=16,bold=False,colour="#173d40",align="start"):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" '
                   f'font-weight="{700 if bold else 400}" fill="{colour}">{text}</text>')

    label(26,44,"Do any road estimates still fit when wind changes?",29,True)
    label(26,75,"19 five-day proposals on five routes. Initially, only tests allowing more unpaved roads fit.",18)
    keys = ("direct","over","any_fit")
    colours = ("#465b70","#a44522","#006b61")
    for x,text,colour in zip((26,311,586),("Fails at direct distance","All four estimates over","At least one estimate fits"),
                             colours,strict=True):
        out.append(f'<rect x="{x}" y="105" width="16" height="16" rx="3" fill="{colour}"/>')
        label(x+24,119,text,16,True,colour)
    labels = (("forecast","Original forecast"),("split","1 mph change at each camp"),
              ("calmer","2 mph calmer here"),("windier","2 mph windier there"))
    for i,(key,name) in enumerate(labels):
        y,x = 148+50*i,296
        label(26,y+24,name,17,i==1)
        for k,colour in zip(keys,colours,strict=True):
            n = values[key,k]
            if n:
                width = 31*n
                out.append(f'<rect x="{x}" y="{y}" width="{width-2}" height="35" rx="4" fill="{colour}"/>')
                label(x+width//2,y+24,n,18,True,"white","middle")
                x += width
        if x!=885 or values[key,"missing"] or values[key,"within"]:
            raise ValueError("Unexpected road categories or sample")
    label(26,371,"The two-camp example lowers wind and gusts here and raises them at the destination.",17)
    label(26,397,"Same proposals in every row, assuming setup by 9 AM. These examples do not give odds.",17)
    label(26,422,"Baja Wind · Modified ECMWF IFS via Open-Meteo · Fuente: INEGI, Red Nacional de Caminos 2026",15,
          colour="#466461")
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    svg = render()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8")!=svg:
            raise ValueError("Published figure changed")
    else:
        with OUTPUT.open("x",encoding="utf8",newline="") as f:
            f.write(svg)
