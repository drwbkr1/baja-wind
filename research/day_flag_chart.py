"""Render missed and false flags directly from the public station table."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
NAMES = {"CABOPULMO":"Cabo Pulmo","SAN_FELIPE":"San Felipe","TODOSSANTOS_EMA":"Todos Santos",
         "SANQUINTIN":"San Quintín","PLAYASROSARITO":"Playas de Rosarito","LA_PAZ":"La Paz"}


def render():
    with (ROOT/"day_flag_sampling.csv").open(encoding="utf8",newline="") as file:
        rows = [r for r in csv.DictReader(file) if r["complete_only"]=="0" and r["needed"]=="1"]
    fields = ("days","missed","false_flag","unknown")
    counts = {r["station"]:[int(r[k]) for k in fields] for r in rows}
    total = counts.pop("all")
    if (len(rows)!=7 or set(counts)!=set(NAMES) or any(row[0]!=30 or max(row[1:])>12 for row in counts.values())
            or total!=[sum(v) for v in zip(*counts.values())]):
        raise ValueError("Station counts or axis changed")
    ink,muted,miss,false = "#163b41","#49646a","#b24623","#176a71"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="514" viewBox="0 0 900 514" '
           'role="img" aria-labelledby="title description">',
           '<title id="title">Where the raw speed rule missed or falsely flagged a day</title>',
           '<desc id="description">Counts in 30 days per station. '+
           ' '.join(f"{NAMES[k]} had {m} misses, {f} false flags and {u} unknown."
                    for k,(_,m,f,u) in counts.items())+'</desc>',
           '<rect width="900" height="514" rx="14" fill="#f6f8f5"/>',
           '<g font-family="Segoe UI, Arial, sans-serif">']

    def label(x,y,value,size=16,color=ink,bold=False,anchor="start"):
        weight = 700 if bold else 400
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{color}">{value}</text>')

    label(30,40,"The forecast errors clustered at different stations",26,ink,True)
    label(30,70,"Raw IFS speed rule  ·  30 days per station  ·  November and December 2026",17,muted)
    label(30,116,"Station",17,ink,True)
    label(232,116,"Missed events",17,miss,True)
    label(505,116,"False flags",17,false,True)
    label(814,116,"Unknown",17,muted,True,"middle")
    order = sorted(counts,key=lambda k:(-counts[k][1],counts[k][2],k))
    for i,k in enumerate(order):
        _,m,f,u = counts[k]
        y = 151+44*i
        if not i%2:
            out.append(f'<rect x="20" y="{y-22}" width="860" height="44" fill="#eaf0ec"/>')
        label(30,y+6,NAMES[k],17)
        for x,n,color in [(232,m,miss),(505,f,false)]:
            if n:
                out.append(f'<rect x="{x}" y="{y-9}" width="{n*18}" height="18" rx="3" fill="{color}"/>')
            label(x+n*18+7,y+6,n,17,color,True)
        label(814,y+6,u,17,muted,False,"middle")
    out.append('<path d="M20 397H880" stroke="#abc0b7"/>')
    label(30,424,"All 180 days",17,ink,True)
    for i,x,color in [(1,232,miss),(2,505,false),(3,814,muted)]:
        label(x,424,total[i],18,color,True,"middle" if i==3 else "start")
    label(30,463,"An event means at least one wind reading over 9 mph in each of eight daytime hours.",16)
    label(30,488,"Unknown means missing readings could change the result. Counts exclude gusts.",16,muted)
    return "\n".join(out+["</g>","</svg>",""])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify",action="store_true")
    target = ROOT/"day_flag.svg"
    svg = render()
    if p.parse_args().verify:
        if target.read_text(encoding="utf8")!=svg:
            raise ValueError("Chart changed")
    else:
        target.write_text(svg,encoding="utf8",newline="\n")
