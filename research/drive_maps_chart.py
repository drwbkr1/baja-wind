"""Reproduce the five-day travel figure from public counts alone."""
import argparse
import csv
from html import escape
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"


def series(rows):
    groups = {}
    for row in rows:
        key = row["scope"],row["first_day"],row["radius"],row["category"]
        n,d,i = (int(row[x]) for x in ("cases","drives","issues"))
        if key in groups or min(d,i)<0 or max(d,i)>n or (n>0 and min(d,i)==0):
            raise ValueError("Check case and distinct counts")
        groups[key] = n
    result = []
    for scope,label in [("free","Free camps"),("beach_all","Beaches, any fee")]:
        for day,when in [("1","Tomorrow"),("2","Wait one day")]:
            def take(category,radius="all"):
                return groups.pop((scope,day,radius,category))
            moves,both,changed = take("moves"),take("agreed"),take("changed")
            if not 0<=changed<=both<=moves:
                raise ValueError("Check wind agreement")
            for radius in ["1","3"]:
                missing,over,edge,surface,below = [take(c,radius) for c in
                    ("incomplete","over","edge","surface","below")]
                earlier,rounded,late = [take(c,radius) for c in ("earlier_only","rounded_excess","below_at_15")]
                if (missing+over+edge+surface+below!=both or late>below or
                        rounded>edge or earlier>over+edge+surface):
                    raise ValueError("Check travel groups")
                if radius=="1":
                    result.append((label,when,(moves-both,both-below,below-late,late)))
    if groups:
        raise ValueError("Unrecognized records")
    return result


def draw(rows):
    items = series(rows)
    width = min(12,480/max(sum(v) for _,_,v in items))
    ink,quiet = "#153d40","#395c5d"
    colors = ("#b6c7ce","#a44521","#da942a","#07675c")
    parts,desc = [],[]
    def text(x,y,value,size=17,color=ink,bold=False,align="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{align}" '
                     f'font-weight="{700 if bold else 400}">{escape(value)}</text>')
    def mark(x,y,color,w=10,h=26):
        parts.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" rx="2" fill="{color}"/>')

    title = "Which moves still qualify with a 3 PM setup?"
    text(30,42,title,29,bold=True)
    text(30,73,"Each mark is one five-day wind pick. Color shows the first check it missed, or that it passed all three.",17,quiet)
    labels = ["Earlier run","Road tests","3 PM setup","Passed all three"]
    for x,color,name in zip((30,211,382,568),colors,labels):
        mark(x,101,color,14,17)
        text(x+22,116,name,bold=True)
    text(826,154,"Passed / picks",16,quiet,True,"end")
    for i,(label,when,counts) in enumerate(items):
        y = 175+62*i
        text(30,y+10,label,18,bold=True)
        text(30,y+32,when,16,quiet)
        x = 213
        for n,color in zip(counts,colors):
            for _ in range(n):
                mark(x,y,color,width-2,31)
                x += width
        text(826,y+23,f"{counts[-1]} / {sum(counts)}",21,colors[-1],True,"end")
        desc.append(f"{label}, {when.lower()}. "+", ".join(f"{label} {n}" for label,n in zip(labels,counts)))
    text(30,443,"Both road tests must be below the shorter wind limit. Roads can miss the last kilometre or more.",17,quiet)
    text(30,470,"Rows overlap and repeat drives. No travel times or wind at the van were measured.",16,quiet)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 858 494" role="img" '
            'aria-labelledby="title desc" font-family="Arial, sans-serif">\n'
            f'<title id="title">{title}</title><desc id="desc">{". ".join(desc)}.</desc>\n'
            '<rect width="858" height="494" fill="#fafbf6"/>\n'+"\n".join(parts)+"\n</svg>\n")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    with (SUMMARY/"drive_maps.csv").open(encoding="utf8",newline="") as f:
        svg = draw(list(csv.DictReader(f)))
    path = SUMMARY/"drive_maps.svg"
    if args.verify:
        if path.read_text(encoding="utf8")!=svg:
            raise ValueError("Changed figure")
    else:
        with path.open("x",encoding="utf8",newline="") as f:
            f.write(svg)
