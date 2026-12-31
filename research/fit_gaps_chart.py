"""Reproduce the La Paz training calendar from grouped public data, without the station archive."""
import csv
from datetime import date
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
HOURS = tuple(range(16,24))


def draw(source):
    rows = []
    for i,r in enumerate(source):
        marks = tuple(r["h"+str(hour)] for hour in HOURS)
        span = int(r["longest_min"])
        if (i>=10 or r["station"]!="LA_PAZ" or r["date"]!=date(2026,12,21+i).isoformat()
                or set(marks)-{"gap","matched"} or int(r["matched"])!=marks.count("matched")
                or int(r["gaps"])!=marks.count("gap") or int(r["breaks"])!=1 or not 60<=span<=840):
            raise ValueError("Expected ten December dates and their verified report counts")
        rows.append((marks,span))
    if len(rows)!=10:
        raise ValueError("Incomplete calendar")
    counts = [sum(marks[i]=="matched" for marks,_ in rows) for i in range(8)]
    if counts!=[3,7,7,8,10,10,10,10]:
        raise ValueError("Changed hourly support")
    ink,muted,teal,orange = "#123e41","#476069","#0a7066","#98400d"
    description = " ".join(f"Dec {i+21}, {n} minutes between reports, "
                           +str(marks.count("gap"))+" missing target hours."
                           for i,(marks,n) in enumerate(rows))
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="860" height="700" viewBox="0 0 860 700" '
             'role="img" aria-labelledby="title desc" font-family="Arial, sans-serif">',
             '<title id="title">La Paz reporting breaks and winter training coverage</title>',
             '<desc id="desc">The 16 UTC report was absent seven times. All dates matched from 20 UTC. '
             +description+'</desc>', '<rect width="860" height="700" rx="14" fill="#fbfcf8"/>']

    def text(x,y,s,size=16,fill=ink,bold=False,align="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                     f'fill="{fill}" text-anchor="{align}">{s}</text>')

    def box(x,y,w,h,fill,rx=5):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>')

    text(28,33,"LA PAZ    /    WINTER TRAINING     •     21–30 DEC 2026",14,teal,True)
    text(28,73,"The first hour was missing on seven of ten days",30,ink,True)
    text(28,104,"Every date had a long break between reports. Three breaks ended in time for all eight hours.",17,muted)
    box(28,125,18,18,"#c7e7dd",4)
    text(55,140,"Matched",15)
    box(147,125,18,18,"#fae2c3",4)
    text(156,140,"×",17,orange,True,"middle")
    text(174,140,"Missing",15)
    text(832,140,"Spacing between reports, rounded to the nearest minute",14,muted,False,"end")
    text(28,183,"Date",15,muted,True)
    for j,hour in enumerate(HOURS):
        text(122+j*49,183,hour,16,ink,True,"middle")
    text(493,183,"UTC",14,muted,True)
    text(556,183,"Longest break on that date",15,muted,True)
    for i,(marks,n) in enumerate(rows):
        y = 195+i*37
        text(28,y+21,"Dec "+str(21+i))
        for j,value in enumerate(marks):
            x = 122+j*49
            hit = value=="matched"
            box(x-22,y,44,31,"#c7e7dd" if hit else "#fae2c3")
            if not hit:
                text(x,y+22,"×",21,orange,True,"middle")
        box(556,y+10,188,11,"#e4ebe7")
        box(556,y+10,round(188*n/840),11,"#477b80")
        text(832,y+21,f"{n//60} h {n%60:02d}",16,ink,False,"end")
    box(28,568,804,1,"#c9d7d1",0)
    text(28,595,"Days",15,ink,True)
    for j,n in enumerate(counts):
        text(122+j*49,596,n,19,orange if n==3 else teal,True,"middle")
    text(556,595,"One break can span several hours.",15,muted)
    box(28,612,804,38,"#e6f0ec")
    text(43,637,"At 16 UTC, La Paz needs 17 of the remaining 18 dates if the earlier gaps persist.",17,ink,True)
    text(28,678,"SMN, CONAGUA  ·  Modified ECMWF IFS via Open-Meteo  ·  Files received before 31 Dec at 00:10 UTC",14,muted)
    return "\n".join(parts+["</svg>",""])


if __name__=="__main__":
    with (SUMMARY/"fit_lapaz.csv").open(encoding="utf8",newline="") as stream:
        chart = draw(csv.DictReader(stream))
    (SUMMARY/"fit_lapaz.svg").write_text(chart,encoding="utf8",newline="\n")
