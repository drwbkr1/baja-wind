"""Santa Rosalía location and height checks. Operates on geography and station headers only."""
import argparse
from contextlib import closing
import csv
from hashlib import sha256
import json
from math import ceil,cos,floor,isfinite,radians
from pathlib import Path
import sqlite3
from statistics import median

from collect import require
from evaluate import distance
from paired_errors import table
import station_screen as screen
from station_screen import collect, digest, exposure, source

HERE = Path(__file__).resolve().parent
DESIGN = "8945c86acccab8383c1adf06afdfa95d0fa50c6c09321b0534920ea42871f670"
SMN, MARINE = "STA_ROSALIA","STA_ROSALIA_SEM"
RADII = (90,250,500,1000)


def degrees(d,m,s):
    require(0<=d<180 and 0<=m<60 and 0<=s<60,"Invalid DMS")
    return d+m/60+s/3600


def listings():
    # Public station metadata only. See rosalia.md for the two undated SEMAR listings.
    return {
        "rosalia_page":((degrees(27,5,28),-degrees(112,5,57)),3),
        "verde_page":((degrees(27,20,8.442),-degrees(112,15,52.7)),31),
        "verde_no_seconds":((degrees(27,20,0),-degrees(112,15,52.7)),31),
        "kay_2022":((27.34,-112.27),None),
    }


def metadata(db):
    panel,held,receipts = screen.inputs(db)
    require(not {SMN,MARINE}.intersection(held),"Recheck held stations")
    key,_,_,h = next(r for r in receipts if r[0]=="panel")
    catalog = json.loads(screen.payload(db,key,h))
    result = {}
    for k,agency in ((SMN,"SMN"),(MARINE,"SEMAR")):
        station = panel[k]
        entry, = [r for r in catalog if r["estacion_m"].strip()==k]
        point = (float(entry["latitud"]),float(entry["longitud"]))
        elevation = int(entry["altitud"])
        require(point==(station["lat"],station["lon"]) and entry["organismo"]==station["agency"]==agency
                and entry["nombre_estacion"]==station["name"],"Catalog mismatch")
        checked = 0
        for key,_,_,h in receipts:
            if not key.startswith("obs/"+k+"/"):
                continue
            lines = screen.payload(db,key,h).split(b"\n",9)[:9]
            header = list(csv.reader(line.decode("utf-8-sig") for line in lines))
            require(len(header)==9 and header[2][1].strip()==station["name"].strip()
                    and header[3][1]==station["state"] and
                    [r[0] for r in header[5:8]]==["Latitud","Longitud","Altitud"] and
                    tuple(float(r[1]) for r in header[5:8])==(*point,elevation),"Station header mismatch")
            checked+=1
        require(checked==2,"Missing SIVEA header")
        result[k] = (point,elevation)
    return result


def maps():
    files = {}
    for y,x in screen.TILES:
        url = source.tile_url(y,x)
        path = screen.MAPS/url.split("/")[-1]
        files[url] = source.verify(path,url,"surface")["sha256"]
    path = screen.MAPS/source.COAST.split("/")[-1]
    files[source.COAST] = source.verify(path,source.COAST,"shore")["sha256"]
    require(digest(files)==screen.GEOGRAPHY,"Original spatial sources changed")
    land = exposure.coast(path)
    tiles = {(y,x):source.tile(screen.MAPS/source.tile_url(y,x).split("/")[-1],y,x)
             for y,x in screen.TILES if (y,x)==(27,-113)}
    return tiles,land


def interpolate(point,get,n=source.N):
    y,x = (v*n for v in point)
    i,j = floor(y),floor(x)
    fy,fx = y-i,x-j
    return sum(wy*wx*get((a/n,b/n)) for a,wy in ((i,1-fy),(i+1,fy))
               for b,wx in ((j,1-fx),(j+1,fx)))


def disk(point,limit):
    """Enumerate unique GLO-90 postings, clipping by spherical distance in metres."""
    y,x = point
    require(22<y<34 and -120<x<-108 and 0<limit<=1000,"Outside Baja test")
    n = source.N
    # At these latitudes both spacings exceed 70 m. Include a full extra row at each edge.
    pad = ceil(limit/70)+1
    i,j = floor(y*n),floor(x*n)
    for u in range(i-pad,i+pad+1):
        for v in range(j-pad,j+pad+1):
            candidate = u/n,v/n
            gap = distance(point,candidate)*1000
            if gap<=limit:
                yield gap,candidate


def within(value,listed):
    require(isfinite(value) and isfinite(listed),"Invalid height")
    return int(abs(value-listed)<=25)


def summarize(name,listed,samples):
    rows = []
    for radius in RADII:
        inside = [(z,land) for d,z,land in samples if d<=radius]
        values = [z for z,land in inside if land]
        rows.append(dict(location=name,radius_m=radius,total=len(inside),peninsula=len(values),
                         low_m=f"{min(values):.2f}" if values else "",
                         median_m=f"{median(values):.2f}" if values else "",
                         high_m=f"{max(values):.2f}" if values else "",
                         within_25m=sum(within(z,listed) for z in values)))
    return rows


def run():
    import shapely
    from shapely.affinity import scale
    require(sha256((HERE/"rosalia_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Changed design")
    uri = (collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.execute("BEGIN")
        catalog = metadata(db)
    tiles,land = maps()
    peninsula = max(shapely.get_parts(land),key=lambda g:g.area)
    shapely.prepare(peninsula)
    smn,marine = catalog[SMN][0],catalog[MARINE][0]
    def height(p):
        return exposure.height(tiles,*p)
    locations,disks = [],[]
    for name,(point,listed) in {**catalog,**listings()}.items():
        y,x = point
        d1,d2 = distance(point,smn),distance(point,marine)
        item = dict(location=name,smn_km=f"{d1:.3f}",maritime_km=f"{d2:.3f}",
                    near_smn=int(d1<=10),listed_m=listed,nearest_m="",bilinear_m="",
                    nearest_within="",bilinear_within="",shore_km="",zone="")
        if listed is not None:
            p = shapely.Point(x,y)
            unit = 6371*radians(1)
            edges = scale(land.boundary,xfact=unit*cos(radians(y)),yfact=unit,origin=p)
            nearest = height(point)
            bilinear = interpolate(point,height)
            item.update(nearest_m=f"{nearest:.2f}",bilinear_m=f"{bilinear:.2f}",
                        nearest_within=within(nearest,listed),bilinear_within=within(bilinear,listed),
                        shore_km=f"{p.distance(edges):.3f}",
                        zone="peninsula" if peninsula.covers(p) else "island" if land.covers(p) else "water")
            samples = [(d,height(q),bool(shapely.intersects_xy(peninsula,q[1],q[0])))
                       for d,q in disk(point,max(RADII))]
            disks.extend(summarize(name,listed,samples))
        locations.append(item)
    require(len(locations)==6 and len(disks)==20,"Missing tests")
    return dict(locations=locations,terrain=disks)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true",help="Write new summary tables only")
    args = parser.parse_args()
    for name,rows in run().items():
        path = HERE/"summary"/("rosalia_"+name+".csv")
        text = table(rows)
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(text)
        print(text,end="")
