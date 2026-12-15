"""Regenerate the static station comparison from the public error counts."""
import csv
from html import escape
from math import isfinite
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
LABELS = {"CABOPULMO":"Cabo Pulmo","TODOSSANTOS_EMA":"Todos Santos",
          "LA_PAZ":"La Paz","SANQUINTIN":"San Quintín","SAN_FELIPE":"San Felipe"}


def pairs(table):
    data = {}
    for row in table:
        if row["phase"]!="checks":
            continue
        pair = row["a"],row["b"]
        leads = data.setdefault(pair,{})
        if row["lead"] in leads:
            raise ValueError("Repeated pair and lead")
        leads[row["lead"]] = row
    if len(data)!=4:
        raise ValueError("Expected four pairs")
    result = []
    for pair,leads in data.items():
        if set(leads)!={"1-3","4-6"}:
            raise ValueError("Incomplete leads")
        rows = list(leads.values())
        count = sum(int(r["complete"]) for r in rows)
        if not 0<count<=6:
            raise ValueError("Check denominator")
        def weighted(field):
            return sum(float(r[field])*int(r["complete"]) for r in rows if int(r["complete"]))/count
        single,gap = weighted("endpoint_mae_mph"),weighted("gap_mae_mph")
        if not all(isfinite(x) and 0<=x<=6 for x in (single,gap)):
            raise ValueError("Check mph axis")
        result.append((" and ".join(LABELS[k] for k in pair),count,single,gap))
    return sorted(result,key=lambda r:r[3])


def draw(data):
    ink,muted,accent = "#143a3a","#526770","#006a60"
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="402" height="560" viewBox="0 0 402 560" '
             'role="img" aria-labelledby="title desc" font-family="Arial, sans-serif">',
             '<title id="title">Wind errors can cancel or add up</title>',
             '<desc id="desc">Mean absolute errors in mph. '+
             " ".join(f"{escape(pair)}, {n} windows. Stations {s:.2f}, difference {g:.2f}."
                      for pair,n,s,g in data)+'</desc>',
             '<rect width="402" height="560" fill="#fbfcfa"/>']

    def text(x,y,label,size=14,color=ink,bold=False,end=False):
        weight = 700 if bold else 400
        anchor = "end" if end else "start"
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
                     f'text-anchor="{anchor}">{escape(label)}</text>')

    text(18,26,"BAJA WIND   /   NOVEMBER 2026",12,accent,True)
    text(18,56,"Wind errors can cancel or add up",22,ink,True)
    text(18,81,"Mean absolute error in three-day daytime wind, mph",15)
    text(18,101,"Compare single stations with the gap between them.",15)
    for i,(pair,n,single,gap) in enumerate(data):
        y = 122+i*95
        parts.append(f'<path d="M18 {y}H384" stroke="#c8d6d2" stroke-width="1"/>')
        text(18,y+23,pair,16,ink,True)
        text(384,y+23,f"{n} windows",14,muted,end=True)
        for label,offset,value,color in (("Stations",49,single,muted),("Gap",73,gap,accent)):
            width = value*38
            text(18,y+offset,label,15,color,label=="Gap")
            parts.append(f'<rect x="102" y="{y+offset-11}" width="{width:.3f}" height="11" fill="{color}"/>')
            text(round(111+width,2),y+offset,f"{value:.2f}",15,color,True)
    total = sum(n for _,n,_,_ in data)
    text(18,514,f"{total} complete comparisons across three forecast weeks.",14)
    text(18,533,"Several share the same stations and weather.",14)
    text(18,552,"ECMWF IFS via Open-Meteo  ·  SMN, CONAGUA",12,muted)
    return "\n".join(parts+["</svg>",""])


if __name__=="__main__":
    with (SUMMARY/"paired_errors.csv").open(encoding="utf-8") as stream:
        figure = draw(pairs(csv.DictReader(stream)))
    path = SUMMARY/"paired_errors.svg"
    path.write_text(figure,encoding="utf-8",newline="\n")
    print(path.name)
