"""Prepare optional private, offline satellite context from licensed public COG blocks."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import time
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image
import tifffile

from outlook import atomic_write
from sites import ROOT, read_sites

CACHE = ROOT.parent / "experiments/atlas-views-v1/blocks"
BASE = "https://esa-worldcover-s2.s3.eu-central-1.amazonaws.com/rgbnir/2021"
SAMPLES = 12000
BLOCK = 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_range(tile, start, size, fetch, etag=None):
    url = f"{BASE}/{tile[:3]}/ESA_WorldCover_10m_2021_v200_{tile}_S2RGBNIR.tif"
    path = CACHE / f"{tile}-{start}-{size}.bin"
    interval = f"bytes={start}-{start + size - 1}"
    if path.exists():
        header, data = path.read_bytes().split(b"\n", 1)
        receipt = json.loads(header)
        if (receipt["url"] != url or receipt["range"] != interval or
                len(data) != size or receipt["sha256"] != digest(data) or
                (etag and receipt["etag"] != etag)):
            raise ValueError(f"Block mismatch in {path}")
        return data, receipt
    if not fetch:
        raise FileNotFoundError(path)
    headers = {"Range": interval, "User-Agent": "BajaWind/1.0 (github.com/drwbkr1/baja-wind)"}
    if etag:
        headers["If-Match"] = etag
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=45) as response:
                tag = response.headers.get("ETag")
                if (response.status != 206 or not tag or (etag and tag != etag) or
                        response.headers.get("Content-Range", "").split("/")[0] != interval.replace("=", " ")):
                    raise ValueError(f"Unexpected range in {tile}")
                data = response.read(size + 1)
                if len(data) != size:
                    raise IOError("Incomplete response")
                receipt = dict(url=url, range=interval, etag=tag, sha256=digest(data),
                               retrieved_utc=datetime.now(timezone.utc).isoformat())
                atomic_write(path, json.dumps(receipt).encode() + b"\n" + data)
                return data, receipt
        except OSError as exc:
            if attempt == 2 or getattr(exc, "code", 0) in (403, 404):
                raise
            time.sleep(2 ** attempt)


def segments(a, b):
    """Half-open pixel intervals. The last block stops at the degree boundary."""
    start = a
    while start < b:
        degree, pixel = divmod(start, SAMPLES)
        block, offset = divmod(pixel, BLOCK)
        n = min(SAMPLES - pixel, BLOCK - offset, b - start)
        yield degree, block, slice(offset, offset + n), slice(start - a, start - a + n)
        start += n


def prepare(site, fetch, half_width=1400, half_height=840, size=(350, 210), max_gap=.04):
    lat, lon = site["lat"], site["lon"]
    w = round(half_width * SAMPLES / (111320 * math.cos(math.radians(lat))))
    h = round(half_height * SAMPLES / 110900)
    x, y = round(lon * SAMPLES), round(-lat * SAMPLES)
    frame = np.zeros((h * 2, w * 2, 3), dtype=np.uint16)
    sources = []
    for dy, by, sy, oy in segments(y-h, y+h):
        for dx, bx, sx, ox in segments(x-w, x+w):
            tile = f"N{-dy-1:02d}W{-dx:03d}"
            header, receipt = read_range(tile, 0, 65536, fetch)
            with tifffile.TiffFile(io.BytesIO(header)) as tif:
                p = tif.pages[0]
                meta = p.tags[42112].value
                if (p.shape != (SAMPLES, SAMPLES, 4) or p.tilelength != BLOCK or
                        p.tilewidth != BLOCK or p.dtype != np.uint16 or
                        p.tags[33922].value != (0, 0, 0, dx, -dy, 0) or
                        not np.allclose(p.tags[33550].value[:2], (1/SAMPLES, 1/SAMPLES)) or
                        not all(tag in meta for tag in (tile, "CC-BY 4.0", "EPSG:4326",
                            "B04 (Red), Band 2: B03 (Green), Band 3: B02 (Blue)", "2021-12-31"))):
                    raise ValueError(f"Unexpected georeferencing or product for {tile}")
                i = by * math.ceil(SAMPLES / BLOCK) + bx
                raw, record = read_range(tile, p.dataoffsets[i], p.databytecounts[i], fetch, receipt["etag"])
                block = p.decode(raw, i)[0][0]
                frame[oy, ox] = block[sy, sx, :3]
                sources.append(dict(tile=tile, block=i, offset=p.dataoffsets[i],
                                    size=len(raw), sha256=record["sha256"], header=receipt["sha256"]))
    missing = np.all(frame == 0, axis=2)
    if missing[h-1:h+1, w-1:w+1].any() or missing.mean() > max_gap:
        raise ValueError("Incomplete coverage")
    # Visible reflectance, common stretch, local equirectangular display at pin latitude.
    rgb = np.round(255 * np.clip(frame / 3650, 0, 1) ** .62).astype("uint8")
    rgb[missing] = (157, 157, 157)
    result = io.BytesIO()
    Image.fromarray(rgb).resize(size, Image.Resampling.LANCZOS).save(result, "JPEG", quality=90)
    content = result.getvalue()
    return dict(id=site["id"], name=site["name"], point=[lon, lat], sources=sources,
                missing=int(missing.sum()), sha256=digest(content), jpeg=base64.b64encode(content).decode())


def build(fetch, leads=False):
    CACHE.mkdir(exist_ok=True, parents=True)
    if leads:
        import map_leads
        layers = {}
        map_leads.attach(layers, ROOT)
        sites = [s for s in layers["leads"] if s["kind"] == "camp_group"]
        if not sites:
            raise ValueError("No camp leads")
    else:
        sites = read_sites(ROOT / "campsites.csv")

    def attempt(pair):
        i, site = pair
        try:
            if leads:
                lon, lat = site["point"]
                half = map_leads.view_span(site) // 2
                point = dict(id=i, name="Area", lat=lat, lon=lon)
                # A wider search area may cross the edge of the mosaic. Show gaps explicitly.
                return dict(prepare(point, fetch, half, half, (420, 420), max_gap=.20),
                            span=half * 2, group=site)
            return prepare(site, fetch)
        except Exception as exc:
            print(i, type(exc).__name__, str(exc)[:120], flush=True)
            return None

    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(attempt, enumerate(sites)))
    print(f"Verified {len(sites)-records.count(None)} of {len(sites)} pin views")
    if None in records:
        raise SystemExit("Incomplete build. Previous file preserved.")
    path = ROOT / (map_leads.VIEWS if leads else "atlas-views.json")
    atomic_write(path, json.dumps({"version": 1, "views": records}).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Allow missing anonymous S3 ranges")
    parser.add_argument("--leads", action="store_true", help="Build square views of private search areas")
    args = parser.parse_args()
    build(args.fetch, args.leads)
