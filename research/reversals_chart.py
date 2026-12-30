"""Draw the five-week choice comparison from the grouped public table."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "summary"
LINES = (("raw","Raw IFS"),("clock","Speed and time"),("direction","Add direction"),
         ("geography","Add terrain and water"),("reverse","Reverse the bearings"),
         ("local_offset","Local speed correction"),("stay","Always stay"))
KEY = (("+","Gained outings","#0d7060"),("=","Tied","#506882"),
       ("−","Lost outings","#a43e19"),("","Stayed","#e1e7e5"))


def draw(rows):
    pool = {r["method"]:r for r in rows if r["period"]=="five" and r["sector"]=="all"
            and r["rule"]=="count"}
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="476" viewBox="0 0 920 476" '
           'font-family="Arial,sans-serif" role="img" aria-labelledby="headline details">',
           '<title id="headline">Leaving the usual spot rarely helped at noon</title>',
           '<desc id="details">Each row includes twenty choices. Raw IFS proposed fifteen moves. '
           'One gave more outings, four tied and ten lost outings. The total was nineteen fewer '
           'outings than staying at the station favored by October history.</desc>',
           '<rect width="920" height="476" fill="#f7f9f6" rx="12"/>']

    def text(x,y,value,size=16,bold=False,ink="#163c37",align="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{ink}" font-size="{size}" text-anchor="{align}" '
                   f'font-weight="{700 if bold else 400}">{value}</text>')

    def tile(x,y,n):
        glyph,_,color = KEY[n]
        out.append(f'<rect x="{x}" y="{y}" width="21" height="23" rx="4" fill="{color}"/>')
        if glyph:
            text(x+10.5,y+17,glyph,17,True,"#fff","middle")

    text(24,38,"Leaving the usual spot rarely helped at noon",27,True)
    text(24,67,"Each square represents one choice. Four station pairs faced the same question for five weeks.",18)
    for i,(_,name,_) in enumerate(KEY):
        tile(24+188*i,87,i)
        text(53+188*i,104,name)
    for x,name in [(24,"Rule"),(231,"Outcomes grouped by result"),(787,"Moves"),(890,"Net days")]:
        text(x,145,name,16,True,align="end" if x>700 else "start")
    for i,(method,title) in enumerate(LINES):
        r = pool[method]
        moves,net = int(r["moves"]),int(r["low"])
        ns = [int(r["move_"+k]) for k in ("better","tied","worse")]+[20-moves]
        if int(r["choices"])!=20 or min(ns)<0 or sum(ns)!=20 or int(r["high"])!=net or int(r["unknown"]):
            raise ValueError("Check totals, missing data and denominators")
        y = 159+i*36
        text(24,y+17,title,17,i==0)
        for j,n in enumerate(n for n,c in enumerate(ns) for _ in range(c)):
            tile(231+24*j,y,n)
        text(787,y+17,moves,17,True,align="end")
        text(890,y+17,str(net).replace("-","−"),17,True,KEY[2][2] if net<0 else "#163c37","end")
    text(24,433,"Net days count the change in usable noon outings compared with staying at the October favorite.",16)
    text(24,458,"Monday issues from Nov 9 through Dec 7, 2026. A move needs at least one more forecast outing in five days.",15)
    return "\n".join(out+["</svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    with (ROOT/"reversals.csv").open(encoding="utf8") as f:
        figure = draw(csv.DictReader(f))
    path = ROOT/"reversals.svg"
    if args.write:
        path.write_text(figure,encoding="utf8",newline="\n")
    elif path.read_text(encoding="utf8")!=figure:
        raise ValueError("Reversal chart changed")
    print("Choice chart matches the grouped data.")
