"""Draw the setup comparison from the public counts without the private weather or road data."""
import argparse
import csv
from html import escape
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"


def draw(rows):
    one,three = (next(r for r in rows if r["group"]=="all" and int(r["radius"])==i) for i in (1,3))
    fields = ("none","gone_noon","gone_15","gone_17","still_17")
    counts = [int(one[k]) for k in fields]
    n = sum(counts)
    if (n<=0 or n!=int(one["comparisons"]) or min(counts)<0 or
            counts!=[int(three[k]) for k in fields] or n!=int(three["comparisons"])):
        raise ValueError("Check the setup totals at both radii")
    data = [sum(counts[i:]) for i in range(1,5)]
    if not data[0]:
        raise ValueError("No early gain")
    ink,muted,green,orange = "#133e42","#3a5c60","#08665d","#a2451b"
    parts = []
    def text(x,y,label,size=18,fill=ink,bold=False,align="start"):
        parts.append(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
                     f'font-weight="{700 if bold else 400}" text-anchor="{align}">{escape(label)}</text>')
    def bar(x,y,w,h,fill):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fill}"/>')

    title = "How many drives still offer extra hours outside?"
    alt = []
    text(30,39,title,27,bold=True)
    text(30,72,f"Of {n:,} five-day comparisons, {data[0]:,} gained at least one comfortable hour with a 9 AM setup.",17,muted)
    text(30,116,"Set up by",16,muted,True)
    text(142,116,"Comparisons with a gain",16,muted,True)
    text(800,116,"Share of early gains",16,muted,True,"end")
    for i,(label,count) in enumerate(zip(("9 AM","Noon","3 PM","5 PM"),data)):
        y = 136+i*55
        percent = count/data[0]
        bar(142,y,432,30,"#e3eae7")
        bar(142,y,round(percent*432,2),30,green)
        text(30,y+22,label,19,bold=True)
        text(630,y+22,str(count),20,ink,True,"end")
        text(800,y+22,f"{percent:.1%}",19,green,True,"end")
        alt.append(f"{label} {count}")
    text(30,376,f"{data[0]-data[-1]} of {data[0]} early gains disappeared by 5 PM.",22,orange,True)
    text(30,406,"Only the first day loses travel time. Later dates use the full 9 AM to 5 PM window.",17,muted)
    text(30,433,"Forecast comparisons repeat camps and dates. Actual drives and comfort were unobserved.",16,muted)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 830 455" role="img" '
            'aria-labelledby="title desc" font-family="Arial, sans-serif">\n'
            f'<title id="title">{title}</title><desc id="desc">{", ".join(alt)} comparisons with a gain.</desc>\n'
            '<rect width="830" height="455" fill="#fcfcf7"/>\n'+"\n".join(parts)+"\n</svg>\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify",action="store_true")
    args = p.parse_args()
    with (SUMMARY/"outing_road.csv").open(encoding="utf8",newline="") as f:
        svg = draw(list(csv.DictReader(f)))
    path = SUMMARY/"outing_road.svg"
    if args.verify:
        if path.read_text(encoding="utf8")!=svg:
            raise ValueError("Changed figure")
    else:
        with path.open("x",encoding="utf8",newline="") as out:
            out.write(svg)
