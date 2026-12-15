"""Optional offline road experiment. Only requests whole states, never reads camps."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

BASE = "https://download.openstreetmap.fr/extracts/north-america/mexico/"
STATES = {"BC": "baja_california", "BCS": "baja_california_sur"}
ROOT = Path(__file__).resolve().parents[1] / "data" / "roads"
CREDIT = "© OpenStreetMap contributors, ODbL 1.0, via OpenStreetMap France"
LICENSE = "https://www.openstreetmap.org/copyright"


def get(name, limit=4096):
    url = BASE + name
    request = Request(url, headers={"User-Agent": "BajaWind/1 (private offline road study)"})
    with urlopen(request, timeout=100) as r:
        if r.geturl() != url or r.status != 200:
            raise ValueError("Unexpected road source or HTTP status")
        body = r.read(limit+1)
        if len(body) > limit or not body or int(r.headers.get("Content-Length",len(body))) != len(body):
            raise ValueError("Invalid download size")
        return body


def parse_state(payload):
    lines = dict(line.split("=",1) for line in payload.decode("ascii").splitlines() if "=" in line)
    t = datetime.strptime(lines["timestamp"].replace("\\:",":"),"%Y-%m-%dT%H:%M:%SZ")
    return t.strftime("%Y-%m-%dT%H:%M:%SZ"), int(lines["sequenceNumber"])


def check(data, manifest):
    if not data or len(data)>128*1024*1024 or len(data)!=manifest["bytes"]:
        raise ValueError("Road file size differs from receipt")
    header_size = int.from_bytes(data[:4],"big")
    if not 0 < header_size <= 65536 or b"OSMHeader" not in data[4:4+header_size]:
        raise ValueError("Missing OSM PBF header")
    # Provider publishes MD5 for transport integrity. Pin SHA-256 for the local snapshot.
    if (hashlib.md5(data,usedforsecurity=False).hexdigest()!=manifest["md5"]
            or hashlib.sha256(data).hexdigest()!=manifest["sha256"]):
        raise ValueError("Road source digest mismatch")


def acquire(code, folder):
    stem = STATES[code]
    name = stem + ".osm.pbf"
    state = get(stem+".state.txt")
    stamp,seq = parse_state(state)
    digest,filename = get(name+".md5").decode("ascii").split()
    if filename!=name or not re.fullmatch("[a-f0-9]{32}",digest):
        raise ValueError("Unexpected checksum record")
    body = get(name,128*1024*1024)
    fetched = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if state!=get(stem+".state.txt"):
        raise ValueError("Provider updated during acquisition. Retry with a new folder.")
    record = dict(code=code,url=BASE+name,replication_utc=stamp,sequence=seq,
                  fetched_utc=fetched,bytes=len(body),md5=digest,
                  sha256=hashlib.sha256(body).hexdigest(),credit=CREDIT,license=LICENSE)
    check(body,record)
    with (folder/name).open("xb") as stream:
        stream.write(body)
    with (folder/(code+".json")).open("x",encoding="utf-8") as stream:
        json.dump(record,stream,indent=2)
    return record


def verify_header(path, receipt):
    import osmium
    with osmium.io.Reader(str(path)) as source:
        header = source.header()
        if (header.get("osmosis_replication_timestamp")!=receipt["replication_utc"]
                or header.get("osmosis_replication_sequence_number")!=str(receipt["sequence"])):
            raise ValueError("PBF state differs from receipt")


def verify(folder,code):
    name = STATES[code]+".osm.pbf"
    rec = json.loads((folder/(code+".json")).read_bytes())
    if rec["code"]!=code or rec["url"]!=BASE+name:
        raise ValueError("Wrong state receipt")
    path = folder/name
    check(path.read_bytes(),rec)
    return path,rec


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", help="New directory name below data/roads")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",args.snapshot):
        parser.error("Use a short snapshot name")
    target = ROOT/args.snapshot
    target.mkdir(parents=True,exist_ok=False)
    for code in STATES:
        acquire(code,target)
        print(verify(target,code)[1],flush=True)
