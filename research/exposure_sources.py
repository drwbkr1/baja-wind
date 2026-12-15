"""Private station experiment. Public geography only, with no campsite inputs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

from collect import require

ROOT = Path(__file__).resolve().parents[1]/"data"/"experiments"/"exposure-v1"
DSM = "https://copernicus-dem-90m.s3.amazonaws.com/"
COAST = "https://www.soest.hawaii.edu/pwessel/gshhg/gshhg-shp-2.3.7.zip"
COAST_SHA = "8dbbe7e071e77e9e75f2d639239099ebca8d5c16d6a07df8169729d49f15cf41"
# One-degree tiles intersecting the six fixed public stations' 10 km neighborhoods.
TILES = ((23,-110),(23,-111),(24,-111),(30,-116),(30,-117),(30,-115),
         (31,-115),(32,-118),(32,-117))
SOURCES = {"shore":"GSHHG 2.3.7, Wessel and Smith, LGPL v3",
           "surface":"Copernicus DEM GLO-90, AWS 2021 release"}
N = 1200


def tile_url(y,x):
    name = f"Copernicus_DSM_COG_30_N{y:02}_00_W{-x:03}_00_DEM"
    return DSM+name+"/"+name+".tif"


def sha(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data,"sha256").hexdigest()


def verify(path,url,kind):
    meta = json.loads(path.with_suffix(".json").read_bytes())
    require(meta["url"]==url and meta["source"]==SOURCES[kind],"Unexpected geography source")
    require(path.stat().st_size==meta["bytes"] and sha(path)==meta["sha256"],"Changed geography file")
    if kind=="shore":
        require(meta["sha256"]==COAST_SHA,"Shoreline differs from study release")
    stamp = datetime.fromisoformat(meta["retrieved_utc"])
    require(stamp.tzinfo and stamp<=datetime.now(timezone.utc),"Invalid geography retrieval time")
    return meta


def acquire(folder,url,kind):
    folder.mkdir(parents=True,exist_ok=True)
    path = folder/url.split("/")[-1]
    if path.exists():
        return verify(path,url,kind)
    limit = (160 if kind=="shore" else 12)*1024**2
    request = Request(url,headers={"User-Agent":"BajaWind/1 (station geography research)"})
    with urlopen(request,timeout=120) as response:
        require(response.geturl()==url and response.status==200,"Unexpected response")
        etag = response.headers.get("ETag","").strip('"')
        modified = response.headers.get("Last-Modified")
        body = response.read(limit+1)
        require(0<len(body)<=limit and len(body)==int(response.headers.get("Content-Length",len(body))),
                "Invalid geography response size")
    if kind=="surface":
        require(hashlib.md5(body,usedforsecurity=False).hexdigest()==etag,"Surface ETag mismatch")
    else:
        require(len(body)==149157845 and hashlib.sha256(body).hexdigest()==COAST_SHA,"Unexpected GSHHG archive")
    metadata = dict(source=SOURCES[kind],url=url,bytes=len(body),etag=etag,modified=modified,
                    retrieved_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    sha256=hashlib.sha256(body).hexdigest())
    with path.open("xb") as out:
        out.write(body)
    with path.with_suffix(".json").open("x",encoding="utf-8") as out:
        json.dump(metadata,out,indent=2)
    return verify(path,url,kind)


def tile(path,y,x):
    import numpy as np
    from PIL import Image
    with Image.open(path) as image:
        require(image.format=="TIFF" and image.mode=="F" and image.size==(N,N),"Unexpected DEM layout")
        tags = image.tag_v2
        keys = tags[34735]
        require(len(keys)==4+4*keys[3],"Malformed CRS record")
        crs = {keys[i]:keys[i+1:i+4] for i in range(4,len(keys),4)}
        require(crs.get(2048)==(0,1,4326) and crs.get(1025)==(0,1,2),"Expected WGS84 point samples")
        require(tags[33550]==(1/N,1/N,0.) and tags[33922]==(0.,0.,0.,x,y+1,0.),
                "DEM transform differs from tile name")
        values = np.array(image)
        require(np.isfinite(values).all() and values.min()>-500 and values.max()<5000,"Invalid elevations")
        return values


def fetch(folder,kind):
    urls = [COAST] if kind=="shore" else [tile_url(y,x) for y,x in TILES]
    for i,url in enumerate(urls):
        record = acquire(folder,url,kind)
        path = folder/url.split("/")[-1]
        if kind=="surface":
            tile(path,*TILES[i])
        else:
            with ZipFile(path) as z:
                require(z.testzip() is None,"Bad shoreline archive CRC")
        print(path.name,record["bytes"],record["sha256"],flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind",choices=SOURCES)
    fetch(ROOT/"sources",parser.parse_args().kind)
