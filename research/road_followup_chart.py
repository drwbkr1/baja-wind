"""Draw paired forecast disagreement counts from public totals."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"road_followup.svg"


def render():
    with (ROOT/"road_followup_prediction.csv").open(encoding="utf8",newline="") as f:
        rows = {(r["unit"],r["method"]):r for r in csv.DictReader(f)}
    ink,blue,orange = "#153f43","#395683","#af451e"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 482" role="img" aria-labelledby="t d">',
           '<title id="t">How often did each prediction disagree with the next forecast?</title>',
           '<desc id="d">Of 99 comparisons, persistence missed 27 lost fits. The one mph example missed four '
           'and gave 57 false warnings. Counting duplicate filter results once leaves the same ordering.</desc>',
           '<rect width="940" height="482" rx="14" fill="#f6f8f6"/>','<g font-family="Arial, sans-serif">']

    def label(x,y,text,n=16,bold=False,colour=ink,align="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{n}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{align}" fill="{colour}">{text}</text>')

    label(26,41,"Which prediction matched the next forecast more often?",28,True)
    label(26,71,"Count the disagreements. Shorter bars mean fewer errors on the same proposals.",18)
    for x,colour,name in ((26,blue,"Missed a loss of road fit"),(333,orange,"Warned when a road estimate still fit")):
        out.append(f'<rect x="{x}" y="94" width="17" height="17" rx="3" fill="{colour}"/>')
        label(x+26,109,name,17,True,colour)

    for j,(unit,title) in enumerate((("cases","All proposals with a fit and full follow-up"),
                                     ("combinations","Counting the same proposal once across filters"))):
        y = 155+135*j
        label(26,y,title,19,True)
        label(901,y,"Errors",16,True,align="end")
        for i,(method,name) in enumerate((("persist","Expect the fit to hold"),("split","Use the 1 mph example"))):
            r = rows[unit,method]
            total,errors = int(r["eligible"]),int(r["errors"])
            if int(r["unresolved"]) or errors!=int(r["missed_loss"])+int(r["false_warning"]):
                raise ValueError("Check denominators before plotting")
            top = y+12+43*i
            label(26,top+23,name,17)
            x = 240
            for category,colour in (("missed_loss",blue),("false_warning",orange)):
                n = int(r[category])
                if n:
                    width = n*9
                    out.append(f'<rect x="{x}" y="{top}" width="{width-1}" height="33" rx="3" fill="{colour}"/>')
                    label(x+width//2,top+23,n,18,True,"white","middle")
                    x += width
            label(901,top+23,f"{errors} of {total}",18,True,align="end")
    label(26,418,"The example lowers wind and gusts here by 1 mph and raises them there by 1 mph.",17)
    label(26,443,"The comparison uses forecast updates. No actual road travel or observed wind was assessed.",16)
    label(26,466,"Baja Wind · Modified ECMWF IFS via Open-Meteo · Fuente: INEGI, Red Nacional de Caminos 2026",15,
          colour="#465e61")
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
