"""Review public CICESE metadata offline. Optional capture stops at chart headers."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import gzip
from html import unescape
from io import BytesIO
import json
from pathlib import Path
import re
import sqlite3
from time import sleep
from urllib.parse import urljoin
from urllib.request import Request, urlopen

import coastal_minutes as coast
from collect import HOME, require
from evaluate import distance
import station_screen

ROOT = HOME.parent/"experiments"/"coastal-identity-v1"
NOTES = "e2476de61ecf0dda6c0403338709e40c1320fada2f0601879fb1481642954c57"
BASE = coast.BASE+"/meteoro/graph/"
# Weather code, separate tide listing, expected locality. No alias joins by name.
KEYS = {"ENSB":("ENS","ENSM","Ensenada"), "SNQL":("SNQ","SNQN","San Quintín"),
        "STRB":("STR","STRN","Santa Rosalía")}


def sources():
    yield "weather", BASE+"lista_met.php"
    yield "download", coast.CATALOG
    yield "tide", BASE
    for key in KEYS:
        yield key+"-fields", coast.urls(key)[0]
        yield key+"-header", coast.BASE+"/emmc/webm/emmcx.php?nvar=now&nsta="+key+"&nday=2&R=1"


def header(stream, key):
    """Stop at the weather widget links, before any chart samples."""
    lines = []
    for _ in range(120):
        line = stream.readline(2048)
        require(line and len(line)<2048 and sum(map(len,lines))+len(line)<24576,
                "Header changed or too long")
        lines.append(line)
        if b"vnow/twx.php?nsta=" in line:
            require(set(re.findall(rb'vnow/[a-z]+\.php\?nsta=([A-Z0-9]+)', line))=={key.encode()},
                    "Weather widget identifies a different station")
            return b"".join(lines)
    raise ValueError("Station header not found")


def capture_header(path, url, key):
    sleep(1)
    req = Request(url, headers={"User-Agent":"BajaWind/1.0 (station metadata review)"})
    with urlopen(req, timeout=25) as response:
        require(response.status==200 and response.geturl()==url, "Unexpected chart response")
        raw = header(response,key)
    record = dict(url=url,received_utc=datetime.now(timezone.utc).isoformat(),bytes=len(raw),
                  sha256=coast.digest(raw),text=raw.decode("latin-1"),scope="header")
    coast.publish(path,gzip.compress(json.dumps(record).encode(),mtime=0))


def load(folder=ROOT, fetch=False):
    if fetch:
        folder.mkdir(parents=True, exist_ok=True)
    docs, receipts = {}, {}
    for name, url in sources():
        path = folder/(name+".json.gz")
        if fetch and not path.exists():
            if name.endswith("-header"):
                capture_header(path,url,name[:4])
            else:
                coast.capture(path,url)
        docs[name], receipts[name] = coast.unpack(path,url)
    return docs, receipts


def plain(html):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def coordinate(text, axis):
    """The three pages mix decimal minutes, DMS and two apostrophes for seconds."""
    value = "".join(text.split()).replace("''", '"')
    found = re.fullmatch(r"""(\d+)°(\d+(?:\.\d+)?)'(?:(\d+(?:\.\d+)?)")?([NW])""", value)
    require(found and found[4]==axis, "Incomplete or wrong coordinate axis")
    degrees, minutes, seconds = float(found[1]), float(found[2]), float(found[3] or 0)
    require(minutes<60 and seconds<60 and (not found[3] or "." not in found[2]), "Bad minutes or seconds")
    number = degrees+minutes/60+seconds/3600
    require(20<number<35 if axis=="N" else 108<number<119, "Outside the study area")
    return number if axis=="N" else -number


def position(text):
    lat, mark, lon = text.partition("N")
    return coordinate(lat+mark,"N"), coordinate(lon,"W")


def listing(raw, page, key):
    code, tide, name = KEYS[key]
    expected = tide if page=="tide" else code
    rows = []
    for html in re.findall(r"<tr\b[^>]*>(.*?)</tr>", raw.decode("latin-1"), re.I|re.S):
        cols = re.findall(r"<td\b[^>]*>(.*?)</td>", html, re.I|re.S)
        if cols and plain(cols[0])==expected:
            rows.append(cols)
    require(len(rows)==1 and len(rows[0])==(8 if page=="download" else 10), "Unexpected station row")
    cols = rows[0]
    require(plain(cols[1])=="Activa" and plain(cols[3]).split(",")[0]==name, "Unexpected status or locality")
    links = [urljoin(BASE, unescape(h)) for col in cols for h in re.findall(r'href="([^"]+)"', col)]
    if page=="tide":
        # Inspect legacy links as text only. They are not authoritative wind URLs.
        path = re.fullmatch(r"https?://redmar\.cicese\.mx/emmc/DATA/([A-Z]+)/MIN/",links[-1] if links else "")
        require(path and len(links)==2 and "nsta="+tide+"&" in links[0], "Unexpected tide links")
        linked = path[1]
    else:
        archive = coast.BASE+"/DATOS/"+key+"/"
        chart = dict(sources())[key+"-header"]
        require(links==([archive,archive] if page=="download" else [chart,chart,archive]),
                "Minute archive or weather link changed")
        require(plain(cols[7])=="1'" if page=="weather" else "Minuto" in plain(cols[-1]),
                "Unexpected sampling label")
        linked = key
    return position(plain(cols[4])+" "+plain(cols[5])), linked


def heading(raw, key):
    require(header(BytesIO(raw),key)==raw, "Extra content after station header")
    titles = [plain(line.split("<br>")[0]) for line in raw.decode("latin-1").splitlines()
              if "<center>" in line and "<br>" in line and "México" in plain(line.split("<br>")[0])]
    require(len(titles)==1, "Missing or ambiguous chart title")
    name = KEYS[key][2]
    prefix = name+(", B.C.S, México" if key=="STRB" else ", B.C., México")
    require(titles[0].startswith(prefix), "Wrong chart locality")
    coords = titles[0][len(prefix):].strip()
    if not coords:
        return None
    require(coords.startswith("(") and coords.endswith(")"), "Malformed chart position")
    return position(coords[1:-1])


def guide(raw):
    note = raw.decode("latin-1")
    rows = [ln for ln in note.splitlines() if re.match(r"^(16|17)\.",ln)]
    require(len(rows)==2 and rows[0].startswith("16. Dir") and rows[1].startswith("17. Vel")
            and all("viento" in r and "ACTIVO" in r and "NO ACTIVO" not in r for r in rows)
            and "VAISALA" in note, "Unexpected wind documentation")
    return "m/s" if "(m/s)" in rows[1] else "unspecified"


def metadata(docs):
    require(set(docs)==set(dict(sources())), "Incomplete metadata set")
    notes = [docs["download"]]+[docs[k+"-fields"] for k in KEYS]
    require(coast.digest(b"\x00".join(notes))==NOTES and b"Datos en GMT" in notes[0],
            "Review changed download catalog or instrument documentation")
    items = {}
    for key, (_, tide_code, _) in KEYS.items():
        weather, _ = listing(docs["weather"],"weather",key)
        download, _ = listing(docs["download"],"download",key)
        require(weather==download and download==coast.POSITIONS.get(key,download),
                "Weather or download location changed. Reassess the original screen.")
        tide, linked = listing(docs["tide"],"tide",key)
        chart = heading(docs[key+"-header"],key)
        items[key] = dict(catalog=weather,chart=chart,tide=tide,tide_code=tide_code,
                          tide_link=linked,unit=guide(docs[key+"-fields"]))
    return items


def reference():
    # Restrict the archive read to the roster, identity holds and original model geography.
    with closing(sqlite3.connect((HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        panel,held,receipts = station_screen.inputs(db)
        _,cells = station_screen.positions(db,panel,held,receipts)
    xy = {k:(panel[k]["lat"],panel[k]["lon"]) for k in cells}
    return xy, station_screen.location_groups(xy,cells), sorted(held)


def nearby(point, xy, groups):
    if point is None:
        return None
    require(xy and xy.keys()==groups.keys(), "Missing reference positions")
    km, station = min((distance(point,pos),key) for key,pos in xy.items())
    links = sorted({groups[s] for s in xy if distance(point,xy[s])<=10})
    return dict(nearest=station,km=km,groups=links)


def compare(key, item, xy, groups, catalogs):
    catalog, chart = item["catalog"], item["chart"]
    origin = nearby(catalog,xy,groups)
    other = nearby(chart,xy,groups)
    changed = "missing" if not other else "same" if origin["groups"]==other["groups"] else "different"
    closest = min((distance(chart,pos),name) for name,pos in catalogs.items()) if chart else None
    public = dict(channel=key,wind_unit=item["unit"],
                  chart_location="missing" if chart is None else "agrees" if chart==catalog else "conflicts",
                  chart_gap_km="" if chart is None else f"{distance(catalog,chart):.2f}",
                  chart_closest_channel=closest[1] if closest else "",
                  chart_closest_km=f"{closest[0]:.3f}" if closest else "",
                  tide_gap_km=f"{distance(catalog,item['tide']):.2f}",
                  tide_code=item["tide_code"],tide_link=item["tide_link"],
                  catalog_nearest=origin["nearest"],catalog_nearest_km=f"{origin['km']:.2f}",
                  chart_nearest=other["nearest"] if other else "",
                  chart_nearest_km=f"{other['km']:.2f}" if other else "",nearby_groups=changed,
                  use="metadata_only")
    return dict(metadata=item, catalog_neighbors=origin, chart_neighbors=other, public=public)


def analyze(folder=ROOT, fetch=False):
    docs, receipts = load(folder,fetch)
    items = metadata(docs)
    xy, groups, held = reference()
    catalogs = {key:entry["catalog"] for key,entry in items.items()}
    rows = [compare(k,item,xy,groups,catalogs) for k,item in items.items()]
    code = ("coastal_identity.py","coastal_minutes.py","station_screen.py","collect.py","evaluate.py")
    return dict(receipts=receipts, code_sha256={k:coast.digest(Path(__file__).with_name(k).read_bytes())
                                               for k in code}, held=held, records=rows,
                archive_receipts=station_screen.RECEIPTS, reference_groups=len(set(groups.values())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Fetch missing public metadata pages only")
    parser.add_argument("--save", action="store_true", help="Keep a private metadata and receipt report")
    args = parser.parse_args()
    report = analyze(fetch=args.fetch)
    if args.save:
        raw = json.dumps(report, sort_keys=True, indent=2, allow_nan=False).encode()
        path = ROOT/("review-"+coast.digest(raw)[:16]+".json")
        if not path.exists():
            coast.publish(path,raw)
        require(path.read_bytes()==raw, "Saved review mismatch")
    print(coast.table(r["public"] for r in report["records"]),end="")


if __name__=="__main__":
    main()
