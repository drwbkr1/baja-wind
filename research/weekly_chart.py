"""Render the December receipt rehearsal using public counts only."""
import argparse
import csv
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"weekly_rehearsal.svg"
KEY = {"triple":("3","#116354","All three files"),
       "late_opening":("L","#985017","Opening late"),
       "missing_opening":("–","#63747a","Opening missing"),
       "missing_update":("U","#485487","Update missing")}


def render():
    with (ROOT/"weekly_rehearsal.csv").open(encoding="utf8",newline="") as f:
        rows = list(csv.DictReader(f))
    if [date.fromisoformat(r["issue"]) for r in rows]!=[date(2026,12,d) for d in range(18,31)]:
        raise ValueError("Incorrect rehearsal calendar")
    counts = [sum(r[k]=="triple" for r in rows) for k in ("by_12h","by_16h")]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 344" role="img" aria-labelledby="t d">',
           '<title id="t">Which forecasts arrived in time?</title>',
           f'<desc id="d">All three files were timely for {counts[0]} of 13 dates at a 12-hour cutoff '
           f'and {counts[1]} at a 16-hour cutoff. Each column represents one December date.</desc>',
           '<rect width="940" height="344" rx="14" fill="#f6f8f6"/>','<g font-family="Arial, sans-serif">']

    def label(x,y,value,size=16,weight=400,anchor="start",color="#183f42"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{value}</text>')

    label(24,40,"Which forecasts arrived in time?",28,700)
    label(24,69,"December 2026 rehearsal · Both deadlines move four hours later in the second row.",18)
    label(24,110,"UTC checks",15,700)
    label(866,110,"Complete",15,700,"middle")
    for i,r in enumerate(rows):
        label(175+50*i,110,r["issue"][-2:],16,600,"middle")
    for j,(key,times) in enumerate((("by_12h","12 and 00"),("by_16h","16 and 04"))):
        top = 122+53*j
        label(24,top+28,times,18,700)
        for i,r in enumerate(rows):
            code,color,_ = KEY[r[key]]
            x = 175+50*i
            out.append(f'<rect x="{x-22}" y="{top}" width="44" height="43" rx="6" fill="{color}"/>')
            label(x,top+28,code,18,700,"middle","white")
        label(866,top+28,f"{counts[j]} of 13",19,700,"middle")
    for i,(code,color,meaning) in enumerate(KEY.values()):
        x = 24+i*220
        out.append(f'<rect x="{x}" y="245" width="24" height="24" rx="4" fill="{color}"/>')
        label(x+12,263,code,16,700,"middle","white")
        label(x+33,263,meaning,16,600)
    label(24,302,"Each date needs the previous, opening and update files. The second check is on the next UTC date.",16)
    label(24,327,"These counts describe file receipt only. The weekly study also requires evidence of the installed atlas.",16)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    text = render()
    if parser.parse_args().verify:
        if OUTPUT.read_text(encoding="utf8")!=text:
            raise ValueError("Published rehearsal figure changed")
    else:
        with OUTPUT.open("x",encoding="utf8",newline="") as out:
            out.write(text)
