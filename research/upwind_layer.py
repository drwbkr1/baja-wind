"""Compare sampled shoreline around a pin and its returned forecast point, entirely offline."""
from hashlib import sha256
import json
import sys

from atlas_map import encode
from collect import require
import exposure
import exposure_sources as source
from outlook import atomic_write

FILE = "atlas-upwind.json"
VERSION = "upwind-v1"
ROOT = source.ROOT.parent/VERSION
OFFSETS = (-7.5,0,7.5)


def coastline():
    path = source.ROOT/"sources"/source.COAST.split("/")[-1]
    receipt = source.verify(path,source.COAST,"shore")
    return exposure.coast(path),receipt


def check_geometry(point,ys,xs):
    """Independently rotate a unit vector toward local north/east on the sphere."""
    import numpy as np
    lat,lon = np.radians(point)
    c,s = np.cos,np.sin
    origin = np.array([c(lat)*c(lon),c(lat)*s(lon),s(lat)])
    north = np.array([-s(lat)*c(lon),-s(lat)*s(lon),c(lat)])
    east = np.array([-s(lon),c(lon),0])
    bearing = np.radians(np.arange(16)[:,None,None,None]*22.5+np.array(OFFSETS)[:,None])
    distance = np.arange(250,10001,250)[None,:,None,None]/6371000
    dest = c(distance)*origin+s(distance)*(c(bearing)*north+s(bearing)*east)
    x,y,z = dest.reshape(-1,3).T
    require(np.max(abs(np.degrees(np.arctan2(y,x))-xs))<1e-9 and
            np.max(abs(np.degrees(np.arcsin(z))-ys))<1e-9,"Check shoreline bearings or range")


def profile(land,point):
    import numpy as np
    import shapely
    y,x = point
    ys,xs = np.array([exposure.project(y,x,k*exposure.WIDTH+off,d)
                      for k in range(16) for d in exposure.RANGES for off in OFFSETS]).T
    require(-119<xs.min() and xs.max()<-108 and 22<ys.min() and ys.max()<34,
            "Sample outside the shoreline extract")
    check_geometry(point,ys,xs)
    ocean = ~shapely.intersects_xy(land,xs,ys).reshape(16,40,3)
    rays = ["".join(map(str,counts)) for counts in ocean.sum(axis=2)]
    return dict(point=list(point),land=bool(shapely.intersects_xy(land,x,y)),rays=rays)


def shares(p,steps=40):
    return [sum(map(int,ray[:steps]))/(3*steps) for ray in p["rays"]]


def position(row):
    return row["lat"],row["lon"]


def compile_layer(rows,forecast,land):
    require(forecast and not forecast.get("failed") and forecast["data"],"Need a complete saved forecast")
    profiles,sites = {},{}
    for row in rows:
        key = row["id"]
        if key not in forecast["data"]:
            continue
        pin,cell = position(row),position(forecast["data"][key])
        for p in (pin,cell):
            if p not in profiles:
                profiles[p] = profile(land,p)
        sites[key] = dict(pin=profiles[pin],cell=profiles[cell])
    require(set(sites)==set(forecast["data"]),"Unmatched forecast location")
    return dict(version=VERSION,source=source.COAST_SHA,credit=source.SOURCES["shore"],sites=sites)


def validate(layer):
    require(layer["version"]==VERSION and layer["source"]==source.COAST_SHA and
            layer["credit"]==source.SOURCES["shore"],"Check shoreline source")
    seen = {}
    for entry in layer["sites"].values():
        for p in (entry["pin"],entry["cell"]):
            y,x = key = tuple(p["point"])
            require(type(y) in (int,float) and type(x) in (int,float) and 22<y<34 and -119<x<-108
                    and type(p["land"]) is bool,"Invalid shoreline point")
            rays = p["rays"]
            require(isinstance(rays,list) and len(rays)==16 and
                    all(isinstance(r,str) and len(r)==40 and set(r)<=set("0123") for r in rays),
                    "Malformed shoreline samples")
            require(seen.setdefault(key,p)==p,"Inconsistent shoreline profiles")
    return layer["sites"]


def attach(layers,folder,rows,forecast):
    path = folder/FILE
    if not path.exists() or not forecast or forecast.get("failed"):
        return
    try:
        record = json.loads(path.read_bytes())
        require(record["sha256"]==sha256(encode(record["data"])).hexdigest(),"Changed shoreline layer")
        profiles = validate(record["data"])
        # Reuse unchanged point pairs across issues. Check again after any in-browser refresh.
        selected = {}
        for row in rows:
            k = row["id"]
            grid = forecast["data"].get(k)
            if grid and k in profiles:
                entry = profiles[k]
                if position(row)==tuple(entry["pin"]["point"]) and position(grid)==tuple(entry["cell"]["point"]):
                    selected[k] = entry
        if selected:
            layers["upwind"] = selected
        if len(selected)!=len(forecast["data"]):
            print("Rebuild optional shoreline layer to cover changed points",file=sys.stderr)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError,OverflowError):
        print("Skipping inconsistent optional shoreline layer",file=sys.stderr)


def build():
    import sites
    from stability import save
    rows = sites.read_sites(sites.ROOT/"campsites.csv")
    forecast = sites.outlook(sites.ROOT,rows,False)
    land,receipt = coastline()
    data = compile_layer(rows,forecast,land)
    entries = validate(data)
    record = dict(data=data,sha256=sha256(encode(data)).hexdigest(),shore=receipt,issue=forecast["init"])
    ROOT.mkdir(parents=True,exist_ok=True)
    path = save(ROOT,record)
    atomic_write(sites.ROOT/FILE,encode(record))
    print("Private shoreline record",path.name,len(entries),"pins")


if __name__=="__main__":
    build()
