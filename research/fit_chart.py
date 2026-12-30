"""Regenerate the December training coverage figure from the public counts."""
import csv
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent / "summary"
LABELS = {"PLAYASROSARITO":"Playas de Rosarito", "SANQUINTIN":"San Quintín",
          "SAN_FELIPE":"San Felipe", "CABOPULMO":"Cabo Pulmo",
          "TODOSSANTOS_EMA":"Todos Santos", "LA_PAZ":"La Paz"}
HOURS = range(16,24)


def draw(rows):
    cells = {}
    for row in rows:
        key = row["station"], int(row["hour_utc"])
        n = int(row["matched"])
        if (key in cells or key[0] not in LABELS or key[1] not in HOURS or not 0 <= n <= 9 or
                n+int(row["gap"]) != 9 or int(row["remaining"]) != 19 or int(row["needed"]) != 20-n):
            raise ValueError("Expected the December 30 snapshot")
        cells[key] = n
    if len(cells) != len(LABELS)*len(HOURS):
        raise ValueError("Incomplete station grid")
    desc = " Matched days from 16 to 23 UTC, out of nine. " + " ".join(
        label + " " + ", ".join(str(cells[k,h]) for h in HOURS) + "." for k,label in LABELS.items())
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="820" height="488" viewBox="0 0 820 488" '
             'role="img" aria-labelledby="title desc" font-family="Arial, sans-serif">',
             '<title id="title">Winter training coverage by station and UTC hour</title>',
             f'<desc id="desc">{desc}</desc>', '<rect width="820" height="488" fill="#fbfcfa"/>']
    ink, muted = "#163740", "#456270"

    def text(x,y,s,size=16,color=ink,align="start",weight=400):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{align}" '
                     f'font-weight="{weight}">{s}</text>')

    text(24,30,"WINTER STATION STUDY     /     21–29 DEC 2026",13,"#086a65",weight=700)
    text(24,67,"Matched days at each forecast hour",29,weight=700)
    text(24,95,"Each station needs 20 days at every hour. The first nine days leave 19 dates open.",17,muted)
    text(24,137,"Station",16,weight=700)
    text(168,137,"UTC",13,muted,weight=700)
    for i,h in enumerate(HOURS):
        text(240+i*54,137,h,16,ink,"middle",700)
    text(725,121,"Still needed",15,ink,"middle",700)
    text(725,138,"at weakest hour",14,muted,"middle")
    for i,(k,label) in enumerate(LABELS.items()):
        y = 150+i*42+(8 if i>=3 else 0)
        text(24,y+24,label,17)
        for j,h in enumerate(HOURS):
            n, x = cells[k,h], 215+j*54
            fill = "#d3ebe4" if n==9 else "#fee1ac" if n>=7 else "#9e3f1a"
            parts.append(f'<rect x="{x}" y="{y}" width="50" height="36" rx="5" fill="{fill}"/>')
            text(x+25,y+24,n,18,ink if n>=7 else "#ffffff","middle",700)
        need = 20-min(cells[k,h] for h in HOURS)
        text(725,y+24,f"{need} of 19",18,ink,"middle",700)
    text(24,435,"Assumes existing gaps remain open. Later reports can change these counts.",15,muted)
    text(24,464,"Receipts before 30 Dec at 12 UTC   ·   SMN, CONAGUA   ·   Modified ECMWF IFS via Open-Meteo",13,muted)
    return "\n".join(parts+["</svg>",""])


if __name__ == "__main__":
    with (SUMMARY/"fit_hours.csv").open(encoding="utf8",newline="") as stream:
        chart = draw(csv.DictReader(stream))
    (SUMMARY/"fit_hours.svg").write_text(chart,encoding="utf8",newline="\n")
