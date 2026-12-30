"""Cross-check two exports and stage only unverified points for the offline map."""
import argparse
import csv
import io
import json
import math
from pathlib import Path
import sys

from outlook import atomic_write, digest

FILE = "map-leads.json"
ROOT = Path(__file__).resolve().parents[1]/"data"/"sites"
GROUP = {"camp_positions","radius_km","span_km"}
BASIC = {"kind","status"}


def check(ok):
    if not ok:
        raise ValueError("Check unverified point types, group statistics and coordinates")


def item(point, props):
    check(isinstance(point,list) and len(point)==2 and isinstance(props,dict))
    lon,lat = point
    check(all(type(x) in (int,float) and math.isfinite(x) for x in point)
          and 22.7<=lat<=32.85 and -118.7<=lon<=-109.1)
    check(props.get("status")=="unverified")
    if props.get("kind")=="camp_group":
        check(set(props)==BASIC|GROUP)
        n,r,s = (props[k] for k in ("camp_positions","radius_km","span_km"))
        check(type(n) is int and n>0 and all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in (r,s)))
    else:
        check(set(props)==BASIC and props.get("kind")=="water")
    return dict(point=point,**props)


def indexed(points):
    result = {}
    for record in points:
        key = (record["kind"],*record["point"])
        if key in result:
            raise ValueError("Duplicate map lead")
        result[key] = record
    check(result)
    return result


def from_csv(source):
    reader = csv.DictReader(io.StringIO(source.decode("utf-8-sig"),newline=""))
    cols = BASIC|GROUP|{"latitude","longitude"}
    check(reader.fieldnames and len(reader.fieldnames)==len(cols) and set(reader.fieldnames)==cols)
    for row in reader:
        check(set(row)==cols and all(isinstance(v,str) for v in row.values()))
        props = dict(kind=row["kind"],status=row["status"])
        if props["kind"]=="camp_group":
            props.update(camp_positions=int(row["camp_positions"]),radius_km=float(row["radius_km"]),
                         span_km=float(row["span_km"]))
        else:
            check(all(not row[k] for k in GROUP))
        yield item([float(row["longitude"]),float(row["latitude"])],props)


def from_geo(source):
    data = json.loads(source.decode("utf-8-sig"))
    check(isinstance(data,dict) and data.get("type")=="FeatureCollection" and
          isinstance(data.get("features"),list) and "crs" not in data)
    for f in data["features"]:
        check(isinstance(f,dict) and f.get("type")=="Feature")
        geom = f.get("geometry")
        check(isinstance(geom,dict) and geom.get("type")=="Point")
        yield item(geom.get("coordinates"),f.get("properties"))


def encode(data):
    return json.dumps(data,sort_keys=True,allow_nan=False,separators=(",",":")).encode()


def stage(csv_bytes,geo_bytes,folder=ROOT):
    table = indexed(from_csv(csv_bytes))
    if table!=indexed(from_geo(geo_bytes)):
        raise ValueError("The CSV and GeoJSON disagree. Kept the previous map leads.")
    records = list(table.values())
    data = dict(records=records,csv=digest(csv_bytes),geojson=digest(geo_bytes))
    atomic_write(folder/FILE,encode(dict(data=data,sha256=digest(encode(data)))))
    return records


def attach(layers,folder):
    path = folder/FILE
    if not path.exists():
        return
    try:
        package = json.loads(path.read_bytes())
        data = package["data"]
        check(package["sha256"]==digest(encode(data)) and isinstance(data["records"],list))
        records = data["records"]
        for r in records:
            check(isinstance(r,dict))
            item(r["point"],{k:v for k,v in r.items() if k!="point"})
        indexed(records)
        layers["leads"] = records
    except (ValueError,TypeError,KeyError,OSError,RecursionError,OverflowError):
        print("Map leads unavailable. Check the two private exports.",file=sys.stderr)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv",type=Path)
    parser.add_argument("geojson",type=Path)
    args = parser.parse_args()
    rows = stage(args.csv.read_bytes(),args.geojson.read_bytes())
    groups = sum(r["kind"]=="camp_group" for r in rows)
    print(groups,"camp groups and",len(rows)-groups,"water points staged. All unverified.")
