"""Render a standalone comparison from grouped, public results only."""
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
PROFILES = (("loose","All mapped shortcuts"),("screened","Screened roads"),
            ("motor","Motor network"),("local","Local unpaved links only"),
            ("paved","Paved rural links only"))
COLORS = ("#086b69","#b84c21","#d7dfdf")
LABELS = ("Within cutoff","Over cutoff","Unknown")


def series(row,key):
    within,over = (int(row[key+"_"+k]) for k in ("within","over"))
    missing = (int(row[key+"_missing"]) if key in ("loose","screened") else
               int(row[key+"_endpoint"])+int(row[key+"_disconnected"]))
    if within+over+missing!=int(row["calls"]) or min(within,over,missing)<0:
        raise ValueError("Incomplete graph row")
    return within,over,missing


def chart():
    with (ROOT/"rnc.csv").open(encoding="utf8") as f:
        groups = {r["offer"]:r for r in csv.DictReader(f)
                  if r["sample"]=="all_windows" and r["radius_km"]=="3"}
    ink,muted = "#17383f","#445d62"
    desc,items = [],[]

    def text(x,y,value,size=17,color=ink,bold=False,anchor="start"):
        items.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                     f'fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def box(x,y,w,h,color):
        items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" rx="2"/>')

    box(0,0,1040,625,"#fbfaf5")
    text(33,35,"BAJA WIND    /    15 DEC 2026    /    49 QUALIFYING OPTIONS",14,COLORS[0],True)
    text(32,80,"Would the drive fit the wind gain?",32,ink,True)
    text(33,111,"Each square represents one camp and stay window. The same seven drives recur across windows.",17,muted)
    for j,(color,label) in enumerate(zip(COLORS,LABELS)):
        x = 33+182*j
        box(x,136,15,15,color)
        text(x+23,150,label,16,ink,True)
    text(1003,150,"Unknown includes missing endpoints and disconnected roads.",14,muted,False,"end")
    for y,label in ((235,"OPENSTREETMAP"),(370,"INEGI  /  RNC 2026")):
        text(33,y,label,14,COLORS[0],True)
        box(33,y+9,970,1,"#becfc9")
    for j,(_,name) in enumerate(PROFILES):
        y = (276+43*j if j<2 else 411+43*(j-2))
        text(33,y,name,17,ink,True)
    for group,x,title in (("wider",282,"Wider search"),("local",717,"Local change")):
        row = groups[group]
        text(x,199,title+"  ·  "+row["calls"]+" offers",20,ink,True)
        text(x,224,row["pairs"]+" distinct drives",15,muted)
        desc.append(title+". Counts within, over and unknown.")
        for j,(key,name) in enumerate(PROFILES):
            y = (276+43*j if j<2 else 411+43*(j-2))
            counts = series(row,key)
            desc.append(name+" "+", ".join(map(str,counts))+".")
            for i in range(sum(counts)):
                k = 0 if i<counts[0] else 1 if i<sum(counts[:2]) else 2
                box(x+12*i,y-16,10,17,COLORS[k])
            text(x,y+16,"   ·   ".join(f"{v} {k}" for k,v in zip(("within","over","unknown"),counts) if v),14,muted)
    box(33,533,970,1,"#becfc9")
    text(33,559,"A distance within the cutoff does not verify a route. A missing connection cannot rule out a drive.",16,ink,True)
    text(33,583,"RNC tests allow 3 km around each pin. Urban links can lack pavement data. Analysis by Baja Wind.",15,muted)
    text(33,606,"Fuente: INEGI, Red Nacional de Caminos 2026.  © OpenStreetMap contributors (ODbL).  ECMWF IFS via Open-Meteo.",14,muted)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="625" viewBox="0 0 1040 625" '
            'role="img" aria-labelledby="title desc" font-family="Arial, sans-serif">\n'
            '<title id="title">Distance checks for 49 forecast options on seven drives</title>\n'
            '<desc id="desc">'+escape(" ".join(desc))+'</desc>\n'+"\n".join(items)+'\n</svg>\n')


if __name__=="__main__":
    (ROOT/"rnc.svg").write_bytes(chart().encode())
