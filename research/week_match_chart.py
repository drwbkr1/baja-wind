"""Render the week comparison from public grouped counts. No private inputs."""
import argparse
import csv
from html import escape
from math import isclose
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
LABELS = {"SANQUINTIN":"San Quintín", "SAN_FELIPE":"San Felipe", "LA_PAZ":"La Paz",
          "CABOPULMO":"Cabo Pulmo", "TODOSSANTOS_EMA":"Todos Santos"}
PAIRS = (("SANQUINTIN","SAN_FELIPE"),("CABOPULMO","TODOSSANTOS_EMA"),
         ("LA_PAZ","TODOSSANTOS_EMA"),("CABOPULMO","LA_PAZ"))


def draw(rows):
    records = [r for r in rows if r["method"]=="raw" and r["omitted"]=="none" and r["donors"]=="all"]
    data = {(r["a"],r["b"]):r for r in records}
    if set(data)!=set(PAIRS) or len(records)!=len(PAIRS):
        raise ValueError("Expected one six-week comparison per pair")
    ink, muted, sea, rust = "#143746","#456473","#06796f","#a94c20"
    shapes, alt = [], []
    def text(x,y,s,size=16,fill=ink,weight=400,anchor="start"):
        shapes.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                      f'font-weight="{weight}" fill="{fill}">{escape(s)}</text>')
    def line(x1,y1,x2,y2,fill,width=1):
        shapes.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                      f'stroke="{fill}" stroke-width="{width}" stroke-linecap="round"/>')
    text(28,31,"BAJA WIND   /   SIX FORECAST WEEKS   /   NOV–DEC 2026",13,sea,700)
    text(28,72,"What did matching each forecast to the right week add?",31,weight=700)
    text(28,104,"Raw IFS predicted the 9 mph threshold better for every pair. The value of moving varied.",20,muted)
    text(28,156,"Station pair",17,weight=700)
    text(295,156,"Lower hourly error",17,weight=700)
    text(572,156,"Change in equivalent hours per start",17,weight=700)
    text(28,180,"12 starts per pair",15,muted)
    text(295,180,"Decrease in Brier score",15,muted)
    text(572,180,"Matched minus other weeks, with gaps bounded",15,muted)
    for i in range(4):
        if i%2==0:
            shapes.append(f'<rect x="16" y="{197+54*i}" width="1028" height="54" rx="6" fill="#eff4f1"/>')
    for tick in (-2,0,2,4,6,8):
        x = 633+tick*30
        line(x,197,x,413,"#607d85" if tick==0 else "#d4dedc",2 if tick==0 else 1)
        text(x,434,str(tick).replace("-","−"),14,muted,anchor="middle")
    for tick in (0,.1,.2):
        x = 295+750*tick
        line(x,197,x,413,"#d4dedc")
        text(x,434,format(tick,".1f"),14,muted,anchor="middle")
    for i,(a,b) in enumerate(PAIRS):
        r = data[a,b]
        skill,lo,hi = (float(r[k]) for k in ("brier_reduction","difference_low","difference_high"))
        if (not 0<skill<=.24 or not -2<=lo<=hi<=8 or int(r["starts"])!=12 or
                not isclose(float(r["wrong_brier"])-float(r["brier"]),skill,abs_tol=.0000011)):
            raise ValueError("Check figure scales or forecast scores")
        y = 224+i*54
        label = LABELS[a]+" and "+LABELS[b]
        text(28,y+6,label,16,weight=600)
        shapes.append(f'<rect x="295" y="{y-7}" width="{skill*750:.2f}" height="14" rx="3" fill="#39759a"/>')
        text(528,y+6,f"{skill:.3f}",16,weight=600,anchor="end")
        color = sea if lo>0 else rust if hi<0 else ink
        line(633+30*lo,y,633+30*hi,y,color,8)
        for end in sorted({lo,hi}):
            line(633+30*end,y-8,633+30*end,y+8,color,2)
        delta = "0.00" if lo==hi==0 else f"{lo:+.2f} to {hi:+.2f}".replace("-","−")
        text(1030,y+6,delta,17,color,700,"end")
        alt.append(f"{label}, hourly error down {skill:.3f}, change in hours {delta}.")
    line(28,450,1030,450,"#cddbd9")
    text(28,476,"The control swaps whole forecast weeks. Ranges allow missing readings to fall on either side of 9 mph.",16,muted)
    text(28,502,"Six passing reports count as one equivalent hour. The screen allows for noon setup and excludes gusts.",16,muted)
    text(28,534,"Baja Wind calculations   ·   Modified ECMWF IFS via Open-Meteo   ·   SMN, CONAGUA station reports",14,muted)
    return "\n".join(['<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="556" viewBox="0 0 1060 556" '
                      'font-family="Arial, sans-serif" role="img" aria-labelledby="title desc">',
                      '<title id="title">The value of matching each raw forecast to its week</title>',
                      '<desc id="desc">'+escape(" ".join(alt))+'</desc>',
                      '<rect width="1060" height="556" fill="#fbfcfa"/>', *shapes, '</svg>', ''])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    with (SUMMARY/"week_match_pairs.csv").open(encoding="utf8") as stream:
        figure = draw(csv.DictReader(stream))
    path = SUMMARY/"week_match.svg"
    if parser.parse_args().verify:
        if path.read_text(encoding="utf8") != figure:
            raise ValueError("Figure differs from table")
    else:
        path.write_text(figure, encoding="utf8", newline="\n")
