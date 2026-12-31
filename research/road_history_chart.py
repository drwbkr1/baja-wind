"""Render the warning trade-off from the public comparison counts."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"road_history.svg"
LABELS = (("persist","Expect the fit to hold"),("previous_direct","Prior wind checks"),
          ("previous_road","Prior wind and roads"),("split","1 mph example"))


def render():
    with (ROOT/"road_history_prediction.csv").open(encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["unit"]=="combinations"]
    data = {r["method"]:{k:int(v) for k,v in r.items() if k not in ("unit","method")} for r in rows}
    if len(rows)!=4 or set(data)!=dict(LABELS).keys():
        raise ValueError("Expected four distinct rules")
    ink,green,rust = "#183f42","#126956","#9a431e"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 412" role="img" aria-labelledby="t d">',
           '<title id="t">Would the previous forecast have helped?</title>',
           '<desc id="d">For 56 distinct comparisons, count losses caught out of 16, and false warnings '
           'out of 40 retained fits. Each square is one comparison within its row.</desc>',
           '<rect width="940" height="412" rx="14" fill="#f6f8f6"/>','<g font-family="Arial, sans-serif">']

    def text(x,y,value,size=17,bold=False,colour=ink):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'fill="{colour}">{value}</text>')

    text(24,40,"Would the previous forecast have helped?",28,True)
    text(24,69,"Each row covers the same 56 comparisons across 14 routes. Each square counts one.",18)
    text(24,111,"Prediction",18,True)
    text(245,111,"Losses caught",18,True,green)
    text(500,111,"False alarms",18,True,rust)
    text(817,111,"Errors",18,True)
    for j,(method,label) in enumerate(LABELS):
        row = data[method]
        hits,false = row["detected_loss"],row["false_warning"]
        if not (0<=hits<=16 and 0<=false<=40 and hits+row["missed_loss"]==16 and
                false+row["retained"]==40 and row["matched"]==56 and row["errors"]==16-hits+false):
            raise ValueError("Check the matched totals")
        y = 153+j*50
        text(24,y,label,17,method=="previous_road")
        for x,n,total,colour in ((245,hits,16,green),(500,false,40,rust)):
            for i in range(total):
                dx,dy = i%(total//2),i//(total//2)
                fill = colour if i<n else "#d7e0df"
                out.append(f'<rect x="{x+dx*11}" y="{y-17+dy*11}" width="9" height="9" rx="2" fill="{fill}"/>')
            text(x+total//2*11+9,y,f"{n}/{total}",16,True,colour)
        text(818,y,str(row["errors"]),19,True)
    text(24,346,"Errors count missed losses and false alarms equally. A loss means the next forecast no longer",17)
    text(24,368,"justified any of the four road estimates. The comparisons overlap in time.",17)
    text(24,397,"Baja Wind · Modified ECMWF IFS via Open-Meteo · Fuente: INEGI, Red Nacional de Caminos 2026",15)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text = render()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8")!=text:
            raise ValueError("Published figure changed")
    else:
        with OUTPUT.open("x",encoding="utf8",newline="") as out:
            out.write(text)
