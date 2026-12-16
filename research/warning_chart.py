"""Draw the two windows from aggregate comfort scores alone."""
import csv
from pathlib import Path

ROOT = Path(__file__).with_name("summary")


def figure():
    with (ROOT/"warning_example.csv").open(encoding="utf-8") as f:
        records = list(csv.DictReader(f))
    phases = ["saved", "warning", "later"]
    data = {(r["window"], r["phase"]):r for r in records}
    if len(records)!=6 or len(data)!=6:
        raise ValueError("Need two complete series")
    ink, muted = "#153b38", "#465c59"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="397" viewBox="0 0 760 397" '
           'role="img" aria-labelledby="title desc">',
           '<title id="title">A wind warning shifts two hours later</title>',
           '<desc id="desc">First both hours from 2 to 4 AM met the test. On a later check, '
           'only the hours from 4 to 6 AM did. The original plan stayed in place.</desc>',
           '<rect width="760" height="397" fill="#f9f8f2"/>',
           '<g font-family="Arial, sans-serif">']

    def text(x,y,s,size=15,weight=400,color=ink,anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{s}</text>')

    text(26,36,"A wind warning shifts two hours later",26,700)
    text(26,64,"One simulated stay   /   Same camp and date   /   Average comfort out of 100",16,400,muted)
    xs = [260,450,640]
    for x,phase,label in zip(xs,phases,("When saved","First warning","Later check"),strict=True):
        text(x,104,label,16,700,ink,"middle")
        delay = int(data["first",phase]["hours_after_save"])
        text(x,125,"Original IFS" if not delay else f"+{delay} hours",14,400,muted,"middle")

    for name, y in (("first",144),("additional",234)):
        start = int(data[name,"saved"]["start_local"])
        text(26,y+37,f"{start}–{start+2} AM",19,700)
        text(26,y+59,"Local time",14,400,muted)
        for x, phase in zip(xs,phases,strict=True):
            r = data[name,phase]
            if int(r["start_local"]) != start:
                raise ValueError("Local clock changed")
            alert = int(r["qualifying_hours"]) == 2
            color = "#933c12" if alert else ink
            fill = "#ffe4c5" if alert else "#e5eee9"
            svg.append(f'<rect x="{x-87}" y="{y}" width="174" height="80" rx="8" fill="{fill}"/>')
            text(x,y+36,r["mean_score"],25,700,color,"middle")
            note = "Baseline" if phase=="saved" else "Both hours qualify" if alert else "Test unmet"
            text(x,y+62,note,15,700 if alert else 400,color,"middle")
    text(26,350,"For this test, each hour must lose at least 30 points and fall below 40.",16,600)
    text(26,375,"The two-hour average summarizes the change. Only the hourly scores decide it.",15,400,muted)
    return "\n".join(svg+["</g></svg>",""])


if __name__=="__main__":
    (ROOT/"warning.svg").write_text(figure(),encoding="utf-8",newline="")
