"""Capture public station reports and individual forecasts into a local, immutable snapshot."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from time import sleep
from urllib.parse import urlencode
from urllib.request import urlopen

SIVEA = "https://smn.conagua.gob.mx/tools/GUI/sivea_v3/php/"
RUNS = "https://single-runs-api.open-meteo.com/v1/forecast"
IEM = "https://mesonet.agron.iastate.edu/"
START = datetime(2026, 10, 5)
PILOT = ["CABOPULMO", "CABOSANLUCAS", "TODOSSANTOS_EMA", "BAHIADELORETO",
         "LORETO", "LA_PAZ", "CABOS", "SANQUINTIN", "PLAYASROSARITO", "SAN_FELIPE"]
AIRPORTS = ["MMLP", "MMLT", "MMSD", "MMSL", "MMTJ", "MMML"]


def capture(folder, name, url):
    path = folder / name
    if path.exists():
        data = path.read_bytes()
        records = [json.loads(s) for s in (folder / "manifest.jsonl").read_text().splitlines()]
        if not any(r["file"] == name and r["url"] == url and
                   r["sha256"] == hashlib.sha256(data).hexdigest() for r in records):
            raise ValueError(f"Snapshot mismatch for {name}")
        return data
    sleep(0.45)
    with urlopen(url, timeout=40) as res:
        data = res.read()
    receipt = dict(file=name, url=url, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                   fetched_utc=datetime.now(timezone.utc).isoformat())
    with path.open("xb") as f:
        f.write(data)
    with (folder / "manifest.jsonl").open("a") as f:
        print(json.dumps(receipt), file=f)
    print(name, len(data), flush=True)
    return data


def get_stations(folder):
    raw = capture(folder, "network.json", SIVEA + "getTodasEstaciones.php")
    stations = {}
    for item in json.loads(raw.decode("utf-8", "replace")):
        if item["estado"].startswith("Baja California"):
            key = item["estacion_m"].strip()
            if key in stations and item != stations[key]:
                print("Check duplicate metadata", key, item, stations[key])
            stations[key] = item
    return stations


def observations(folder, stations):
    for key, s in stations.items():
        url = SIVEA + "getReporteEstacion.php?" + urlencode(
            {"tipo": 3, "nombre_estacion": s["nombre_estacion"]})
        try:
            capture(folder, key + ".csv", url)
        except OSError as exc:
            print(key, exc)
    capture(folder, "airports.json", IEM + "geojson/network/MX__ASOS.geojson")
    params = dict(station=AIRPORTS, data=["sknt", "drct", "gust"], year1=2026, month1=10,
                  day1=5, year2=2026, month2=12, day2=1, tz="Etc/UTC", format="onlycomma",
                  latlon="no", elev="no", missing="M", trace="T", direct="no", report_type=3)
    capture(folder, "metar.csv", IEM + "cgi-bin/request/asos.py?" + urlencode(params, doseq=True))


def forecasts(folder, stations, run, local=False):
    coords = [(stations[k]["latitud"], stations[k]["longitud"]) for k in PILOT]
    airports = json.loads(capture(folder, "airports.json", IEM + "geojson/network/MX__ASOS.geojson"))
    xy = {f["id"]: f["geometry"]["coordinates"] for f in airports["features"]}
    coords.extend((str(xy[k][1]), str(xy[k][0])) for k in AIRPORTS)
    if local:
        coords = [(stations[k]["latitud"], stations[k]["longitud"])
                  for k in ["SAN_FELIPE", "SN_FELIPE_SEMAR"]]
    params = dict(latitude=",".join(y for y, x in coords), longitude=",".join(x for y, x in coords),
                  hourly="wind_speed_10m,wind_direction_10m,wind_gusts_10m", models="ecmwf_ifs",
                  run=run.strftime("%Y-%m-%dT%H:00"), forecast_hours=168,
                  cell_selection="land", wind_speed_unit="kmh", timezone="GMT")
    name = ("local_" if local else "") + run.strftime("ifs_%Y%m%d_%H.json")
    data = json.loads(capture(folder, name, RUNS + "?" + urlencode(params)))
    assert len(data) == len(coords)
    for i, row in enumerate(data):
        assert row.get("location_id", i) == i
        assert row["hourly"]["time"] == [
            (run + timedelta(hours=h)).isoformat(timespec="minutes") for h in range(168)]
        assert row["hourly_units"]["wind_speed_10m"] == "km/h"
        if any(v is None for v in row["hourly"]["wind_speed_10m"]):
            print("Missing speeds", name, i)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("mode", choices=["obs", "historical", "local", "run"])
    parser.add_argument("--run", type=datetime.fromisoformat, help="IFS initialization in UTC, e.g. 2026-12-14T12:00")
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    stations = get_stations(args.folder)
    if args.mode == "obs":
        observations(args.folder, stations)
    elif args.mode in ("historical", "local"):
        for week in range(8):
            forecasts(args.folder, stations, START + timedelta(weeks=week), args.mode == "local")
    else:
        if not args.run or args.run.tzinfo or args.run.hour not in (0, 6, 12, 18) or args.run.minute or args.run.second:
            parser.error("Supply --run with a 00, 06, 12 or 18 UTC initialization without offset")
        forecasts(args.folder, stations, args.run)
