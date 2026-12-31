"""Draw the station comparison from the public counts. No external packages."""
import argparse
import csv
from html import escape
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
NAMES = {"CABOPULMO":"Cabo Pulmo","LA_PAZ":"La Paz","PLAYASROSARITO":"Playas de Rosarito",
         "SANQUINTIN":"San Quintín","SAN_FELIPE":"San Felipe","TODOSSANTOS_EMA":"Todos Santos"}


def series(rows):
    points = {}
    for r in rows:
        if r["group"]!="station" or r["method"]!="raw" or r["screen"]!="both5":
            continue
        key = r["name"]
        n,changes,error = int(r["n"]),int(r["water"]),float(r["mae"])
        if key in points or not (0<=changes<=n<=200 and n and 0<=error<=180):
            raise ValueError("Check station counts")
        points[key] = (error,n,changes)
    if points.keys()!=NAMES.keys():
        raise ValueError("Missing station")
    return sorted((a,NAMES[k],n,c) for k,(a,n,c) in points.items())


def draw(points):
    ink,muted,teal,rust = "#183d42","#465f64","#14746c","#ab482b"
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 856 468" role="img" aria-labelledby="t d">',
             '<title id="t">Forecast direction and mapped ocean share by station</title>',
             '<desc id="d">San Felipe has the smallest mean angle error and the highest rate of large changes in ocean share. San Quintín has no large changes.</desc>',
             '<rect width="856" height="468" rx="12" fill="#f7f9f6"/>',
             '<g font-family="Arial, sans-serif">']
    def text(x,y,s,size=16,color=ink,bold=False,anchor="start"):
        lines.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
                     f'font-weight="{700 if bold else 400}">{escape(str(s))}</text>')
    text(27,39,"A small turn matters more at some shores",26,bold=True)
    text(28,68,"IFS vs. station wind   /   Both speeds at least 5 mph   /   Five autumn forecasts",16,muted)
    text(28,110,"Station",16,bold=True)
    text(240,110,"Hours",16,bold=True,anchor="end")
    text(280,110,"Mean angle error",16,teal,True)
    text(556,110,"Ocean share changed ≥25 pp",16,rust,True)
    for i,(angle,name,n,c) in enumerate(points):
        y = 142+43*i
        text(28,y+5,name)
        text(240,y+5,n,16,muted,anchor="end")
        for x,value,unit,color in [(280,angle,"°",teal),(556,100*c/n,"%",rust)]:
            if value>40:
                raise ValueError("Review chart scales")
            lines.append(f'<rect x="{x}" y="{y-7}" width="190" height="14" rx="3" fill="#e2eae7"/>')
            lines.append(f'<rect x="{x}" y="{y-7}" width="{190*value/40:.2f}" height="14" rx="3" fill="{color}"/>')
            text(x+202,y+5,f"{value:.1f}{unit}",16,color,True)
    lines.append('<path d="M28 389H828" stroke="#c5d6d3"/>')
    text(28,417,"Left bars span 0–40°. Right bars span 0–40% of hours. One pp is one percentage point.",15,muted)
    text(28,442,"Both bearings use the same 10 km shoreline map at each station. Shelter was not measured.",15,muted)
    return "\n".join([*lines,"</g>","</svg>",""])


def render():
    with (SUMMARY/"direction.csv").open(encoding="utf8",newline="") as f:
        return draw(series(csv.DictReader(f)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    path = SUMMARY/"direction.svg"
    body = render()
    if args.verify:
        if path.read_text(encoding="utf8")!=body:
            raise ValueError("Direction figure changed")
    else:
        with path.open("x",encoding="utf8",newline="") as f:
            f.write(body)
