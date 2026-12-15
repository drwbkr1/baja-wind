"""Build a static, mobile-width figure from the two public grid-choice tables."""
import csv
from html import escape
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
LABELS = {"land":"Land", "nearest":"Nearest", "land_offset":"Land + offset",
          "nearest_offset":"Nearest + offset", "station_hour":"Usual by hour"}


def counts(stations, camps):
    totals = [r for r in stations if r["level"]=="all" and r["metric"]=="decisions"]
    if (len(totals)!=len(LABELS) or {r["method"] for r in totals}!=set(LABELS)
            or {int(r["n"]) for r in totals}!={22}):
        raise ValueError("Check common station comparisons")
    scores = {r["method"]:int(r["correct"]) for r in totals}
    if not all(0<=v<=22 for v in scores.values()):
        raise ValueError("Invalid number correct")
    weeks = [r for r in camps if r["scope"]=="common" and r["issue_utc"][:7] in ("2026-10","2026-11")]
    if len(weeks)!=7 or len({r["issue_utc"] for r in weeks})!=7:
        raise ValueError("Check autumn weeks")
    both = neither = land = nearest = watches = 0
    for row in weeks:
        r = {k:int(v) for k,v in row.items() if k not in ("issue_utc","scope","median_abs_daytime")}
        overlap = r["land_move"]-r["lost_move"]
        stays = r["land_stay"]-r["new_move"]
        if (min(overlap,stays,*r.values())<0 or overlap!=r["nearest_move"]-r["new_move"]
                or stays!=r["nearest_stay"]-r["lost_move"] or r["changed_set"] or r["switched_move"]
                or r["land_watch"]!=r["nearest_watch"] or r["changed_action"]!=r["new_move"]+r["lost_move"]
                or r["origins"]!=r["land_stay"]+r["land_move"]+r["land_watch"]):
            raise ValueError("Unbalanced camp decisions")
        both += overlap
        neither += stays
        land += r["lost_move"]
        nearest += r["new_move"]
        watches += r["land_watch"]
    return scores, (both,land,nearest,neither), watches


def draw(scores, actions, watches):
    ink, gray, accent, warm = "#153934","#475e61","#006456","#964216"
    both,land,nearest,neither = actions
    summary = " ".join(f"{LABELS[k]} got {scores[k]} of 22 right." for k in LABELS)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="384" height="562" viewBox="0 0 384 562" '
             'role="img" aria-labelledby="title desc" font-family="Arial,sans-serif">',
             '<title id="title">Grid selection and the choice to move</title>',
             f'<desc id="desc">Verified station rankings. {summary} Simulated moves. '
             f'Both suggested moving {both} times, land alone {land}, nearest alone {nearest}. '
             f'Both favored staying {neither} times. {watches} watches excluded.</desc>',
             '<rect width="384" height="562" fill="#fbfcfa"/>']

    def text(x,y,label,size=14,color=ink,bold=False,anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
                     f'font-weight="{700 if bold else 400}">{escape(str(label))}</text>')

    text(16,24,"BAJA WIND    /    NOVEMBER 2026    /    STATIONS",12,accent,True)
    text(16,53,"Which station was calmer?",22,ink,True)
    text(16,77,"Correct choices in 22 three-day comparisons",15)
    for i,(method,label) in enumerate(LABELS.items()):
        y = 106+27*i
        color = accent if method=="nearest" else gray
        text(16,y,label,14,color,method=="nearest")
        for j in range(22):
            fill = color if j<scores[method] else "#d8e2df"
            parts.append(f'<rect x="{136+9*j}" y="{y-12}" width="7" height="13" fill="{fill}"/>')
        text(367,y,scores[method],16,color,True,"end")
    text(16,241,"Offset and usual wind use October station history.",14,gray)
    parts.append('<path d="M16 260H368" stroke="#bdcfca" stroke-width="1"/>')
    text(16,284,"OCTOBER–NOVEMBER 2026    /    SIMULATED TRIPS",12,warm,True)
    text(16,313,f"Move or stay changed {land+nearest} times",21,ink,True)
    text(16,337,f"{sum(actions)} comparisons with the same alternatives",15)
    text(225,366,"Nearest grid point",14,accent,True,"middle")
    text(172,387,"Move",14,ink,True,"middle")
    text(278,387,"Stay",14,ink,True,"middle")
    text(16,387,"Land point",14,gray,True)
    for i,label in enumerate(("Move","Stay")):
        y = 396+38*i
        text(16,y+23,label,15,ink,True)
        for j in range(2):
            x = 121+106*j
            fill = "#f8e6d8" if i!=j else "#e7efec"
            parts.append(f'<rect x="{x}" y="{y}" width="102" height="35" fill="{fill}"/>')
            text(x+51,y+24,actions[2*i+j],19,warm if i!=j else ink,True,"middle")
    text(16,494,f"Excluded {watches} watches with no shared alternative.",14,gray)
    text(16,515,"Actual campsite wind and trip outcomes are unknown.",14,gray)
    text(16,545,"ECMWF IFS via Open-Meteo   ·   SMN, CONAGUA",12,gray)
    return "\n".join(parts+["</svg>",""])


def build():
    def rows(name):
        with (SUMMARY/name).open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    return draw(*counts(rows("grid_stations.csv"),rows("grid_camps.csv")))


if __name__=="__main__":
    (SUMMARY/"grid_choice.svg").write_text(build(), encoding="utf-8", newline="\n")
