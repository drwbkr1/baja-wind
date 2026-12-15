"""Directional station features for the autumn development snapshot only."""
from math import asin, atan2, cos, degrees, floor, radians, sin
from statistics import mean
from zipfile import ZipFile
import io

from collect import require
import exposure_sources as source

BEARINGS = 16
GEOGRAPHY_DIGEST = "8fe2cbd3440d6151bca0b4150172c9f27fb34ce8ba3401069bb635f581b05234"
WIDTH = 360/BEARINGS
RANGES = range(250,10001,250)


def project(y,x,bearing,meters):
    """Spherical destination in (latitude, longitude) from a meteorological source bearing."""
    a,b,t,r = radians(y),radians(x),radians(bearing),meters/6371000
    lat = asin(sin(a)*cos(r)+cos(a)*sin(r)*cos(t))
    lon = b+atan2(sin(t)*sin(r)*cos(a),cos(r)-sin(a)*sin(lat))
    return degrees(lat),degrees(lon)


def posting(y,x):
    """TIFF point samples include the northern and western edges, excluding south and east."""
    n = source.N
    i,j = floor(y*n+.5),floor(x*n+.5)
    south,west = (i-1)//n,j//n
    return (south,west),(south+1)*n-i,j-west*n


def height(tiles,y,x):
    key,i,j = posting(y,x)
    require(key in tiles,"DEM tile missing for station or ray")
    return float(tiles[key][i,j])


def coast(path):
    import shapefile
    import shapely
    from shapely.geometry import shape
    # GSHHG level one separates the ocean from continents and islands.
    stem = "GSHHS_shp/f/GSHHS_f_L1"
    bounds = (-119,22,-108,34)
    with ZipFile(path) as archive:
        prj = archive.read(stem+".prj").decode("ascii")
        require("WGS_1984" in prj and "Degree" in prj,"Unexpected shoreline CRS")
        shp = io.BytesIO(archive.read(stem+".shp"))
        shx = io.BytesIO(archive.read(stem+".shx"))
    pieces = []
    with shapefile.Reader(shp=shp,shx=shx) as reader:
        require(reader.shapeType==shapefile.POLYGON,"Expected polygon shorelines")
        for item in reader.iterShapes(bbox=bounds):
            geom = shapely.clip_by_rect(shape(item.__geo_interface__),*bounds)
            if not geom.is_empty:
                require(shapely.is_valid(geom),"Invalid shoreline geometry in Baja")
                pieces.append(geom)
    require(pieces,"No shoreline polygons for Baja")
    land = shapely.union_all(pieces)
    require(shapely.is_valid(land),"Invalid ocean mask")
    shapely.prepare(land)
    return land


def sector(angle):
    require(0<=angle<=360,"Invalid meteorological direction")
    return floor(angle/WIDTH+.5)%BEARINGS


def profile(y,x,tiles,land):
    import numpy as np
    import shapely
    z = height(tiles,y,x)
    points = [(k,off,d,*project(y,x,k*WIDTH+off,d)) for k in range(BEARINGS)
              for off in (-7.5,0,7.5) for d in RANGES]
    ys,xs = zip(*(p[-2:] for p in points))
    mask = shapely.intersects_xy(land,xs,ys).reshape(BEARINGS,3,len(RANGES))
    require(mask.shape==(16,3,40),"Incomplete ocean mask")
    angles = [max(0.,degrees(atan2(height(tiles,lat,lon)-z,d)))
              for _,_,d,lat,lon in points if d<=5000]
    peaks = np.array(angles).reshape(BEARINGS,3,20).max(axis=2)
    return dict(center_m=z,land=bool(shapely.intersects_xy(land,x,y)),
                horizon=peaks.mean(axis=1).tolist(),ocean=(~mask).mean(axis=(1,2)).tolist())


def geography(folder,xy):
    from prospective import digest
    records = []
    tiles = {}
    for y,x in source.TILES:
        url = source.tile_url(y,x)
        path = folder/url.split("/")[-1]
        records.append(source.verify(path,url,"surface"))
        tiles[y,x] = source.tile(path,y,x)
    path = folder/source.COAST.split("/")[-1]
    records.append(source.verify(path,source.COAST,"shore"))
    require(digest({m["url"]:m["sha256"] for m in records})==GEOGRAPHY_DIGEST,"Study geography changed")
    land = coast(path)
    panels = {k:profile(*pos,tiles,land) for k,pos in xy.items()}
    require(all(p["land"] for p in panels.values()),"Check station position against the shoreline")
    return panels,records


def anomalies(panel,angle):
    """Center within the site's static geometry, without weather or instrument labels."""
    i = sector(angle)
    return tuple(panel[key][i]-mean(panel[key]) for key in ("horizon","ocean"))
