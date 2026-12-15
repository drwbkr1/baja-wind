"""Render the public synthetic comparison without geographic files or fitted models."""
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).with_name("summary")
STEPS = [("same_sign", "Both models favor the same site"),
         ("positions", "Still agree after shifting either site"),
         ("joint", "Also agree for nearby wind directions"),
         ("joint_in_range", "Both features stay in training range throughout"),
         ("joint_2mph_in_range", "Gap also stays at least 2 mph throughout")]


def validate(rows):
    if [r["speed_mph"] for r in rows] != [5, 10, 15]:
        raise ValueError("Expected one row for each common wind speed")
    for r in rows:
        if not (r["sectors"] == r["raw_ties"] == r["direction_ties"] == 16 and
                r["port_calmer"]+r["dam_calmer"] == r["same_sign"] and
                0 <= r["joint_2mph_in_range"] <= r["joint_in_range"] <= r["joint"] <=
                min(r["positions"],r["directions"]) <= max(r["positions"],r["directions"]) <=
                r["same_sign"] <= 16 and
                r["joint_in_range"] <= r["nominal_in_range"] <= r["same_sign"] and
                r["joint_2mph_in_range"] <= r["nominal_2mph"] <= r["same_sign"]):
            raise ValueError("Inconsistent sensitivity counts")


def build():
    with (ROOT/"contrast_summary.csv").open(encoding="utf-8") as source:
        rows = [{k:int(v) for k,v in row.items()} for row in csv.DictReader(source)]
    validate(rows)
    ink, muted = "#173a37", "#405f60"
    labels = [label+". "+", ".join(str(row[key])+" of 16 at "+str(row["speed_mph"])+" mph"
              for row in rows)+"." for key,label in STEPS]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 470 496" width="470" height="496" '
           'role="img" aria-labelledby="title desc" font-family="Arial,sans-serif">',
           '<title id="title">Ensenada port and dam, simulated winds</title>',
           '<desc id="desc">'+escape(" ".join(labels))+'</desc>',
           '<rect width="470" height="496" fill="#fafaf6"/>']

    def text(x, y, label, size=15, color=ink, weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{weight}">{escape(str(label))}</text>')

    text(18,26,"ENSENADA    /    PORT AND DAM    /    SIMULATION",12,"#00695c",700)
    text(18,58,"How often does the choice hold?",24,ink,700)
    text(18,83,"Each column starts with 16 wind directions.",16,muted)
    for j,row in enumerate(rows):
        text(18+148*j,118,str(row["speed_mph"])+" mph",17,ink,700)
    for i,(key,label) in enumerate(STEPS):
        y = 148+60*i
        text(18,y,label,16,ink,600)
        for j,row in enumerate(rows):
            x = 18+148*j
            n = row[key]
            color = "#006c60" if i<3 else "#9c461b"
            svg.append(f'<rect x="{x}" y="{y+10}" width="96" height="13" fill="#dbe6e0"/>')
            if n:
                svg.append(f'<rect x="{x}" y="{y+10}" width="{6*n}" height="13" fill="{color}"/>')
            text(x+103,y+23,n,17,color,700)
    text(18,449,"Every row adds a condition. These counts measure",15,muted)
    text(18,472,"model agreement. Neither site’s winds were scored.",15,muted)
    return "\n".join(svg+["</svg>",""])


if __name__=="__main__":
    (ROOT/"contrast.svg").write_text(build(), encoding="utf-8", newline="\n")
