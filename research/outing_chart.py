"""Render the grouped noon results. No private inputs or third-party packages."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
METHODS = (("raw","Raw forecast"),("clock","Speed and time"),("direction","Add direction"),
           ("geography","Add terrain and water"),("reverse","Reverse the bearings"),
           ("local_offset","Local speed correction"),("local_rate","Local October frequency"))


def draw(rows):
    data = {(r["period"],r["method"]):r for r in rows
            if r["issue"]==r["sector"]=="all" and r["start"]=="12"}
    output = ['<svg xmlns="http://www.w3.org/2000/svg" width="870" height="465" viewBox="0 0 870 465" '
              'font-family="Arial,sans-serif" role="img" aria-labelledby="heading detail">',
              '<title id="heading">Did changing the drive for a noon outing help?</title>',
              '<desc id="detail">Change in usable noon outings per decision. Positive values favor choosing '
              'the destination for noon. Raw forecasts helped in the main weeks and hurt in the earlier weeks. '
              'The local October frequency favored the same three drives every week.</desc>',
              '<rect width="870" height="465" fill="#f6f8f5" rx="12"/>']
    def label(x,y,words,size=15,align="start",weight="normal",color="#143f38"):
        output.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" '
                      f'fill="{color}" font-weight="{weight}">{words}</text>')
    label(24,37,"Did changing the drive for a noon outing help?",25,weight="bold")
    label(24,64,"Extra noon outings per decision when choosing for noon instead of any two hours",17)
    label(24,108,"Forecast method",16,weight="bold")
    for i,(_,name) in enumerate(METHODS):
        label(24,149+38*i,name,16)
    for period,x,n,title in [("extension",367,16,"Main · 16 decisions"),
                              ("development",674,24,"Earlier · 24 decisions")]:
        label(x,108,title,16,"middle","bold")
        output.append(f'<path d="M{x} 120v271" stroke="#98aaa5" stroke-width="1.5"/>')
        for i,(method,_) in enumerate(METHODS):
            r = data[period,method]
            if int(r["starts"])!=n or r["change_low"]!=r["change_high"]:
                raise ValueError("Revisit denominators or show intervals")
            diff = int(r["change_low"])/n
            y = 143+38*i
            w = round(abs(diff)*134,1)
            color = "#99491f" if diff<0 else "#10675c"
            if w:
                output.append(f'<rect x="{x-w if diff<0 else x}" y="{y-9}" width="{w}" height="18" fill="{color}"/>')
            else:
                output.append(f'<circle cx="{x}" cy="{y}" r="3" fill="#45605b"/>')
            value = f"{diff:+.3f}".replace("-","−") if w else "0"
            label(x-w-7 if diff<0 else x+w+7,y+5,value,15,"end" if diff<0 else "start","bold",color)
    label(24,419,"Both rules are scored on the same noon to 2 PM station readings. Setup is at noon on the first day.",15)
    label(24,444,"Main issues · Nov 30 and Dec 7, 2026     Earlier issues · Nov 9, 16 and 23     Repeated station pairs",14)
    return "\n".join(output+["</svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    with (ROOT/"outing.csv").open(encoding="utf8") as stream:
        figure = draw(csv.DictReader(stream))
    path = ROOT/"outing.svg"
    if args.write:
        path.write_text(figure,encoding="utf8",newline="\n")
    elif path.read_text(encoding="utf8") != figure:
        raise ValueError("Outing chart differs")
    print("Noon comparison chart matches the public results.")
