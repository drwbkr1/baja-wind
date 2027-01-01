"""Validate a private Baja campsite roster and build offline GeoJSON and map files."""
import argparse
import csv
import gzip
import hashlib
from html import escape
import json
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from atlas_history import Build
from atlas_output import BuildBusy, writer
from atlas_map import read_layers
from approach import attach as attach_approaches
from camp_history import refresh_notice
from collect import now
from crossing_layer import attach as attach_crossings
from road_gaps_layer import attach as attach_road_gaps
from road_ends import attach as attach_road_ends
from surface_layer import attach as attach_surfaces
from shore_pair import attach as attach_shore_pair
from upwind_layer import attach as attach_upwind
from detour_layer import attach as attach_detours
from evaluate import distance
from lead_area import attach as attach_lead_shore
from lead_evidence import attach as attach_lead_evidence
from map_leads import attach as attach_leads
from outlook import outlook, previous_issue, request_points
from outings import attach as attach_outings
from road_notes import attach as attach_road_notes
from station_context import overlay

DATA = Path(__file__).resolve().parents[1] / "data"
ROOT = DATA / "sites"
BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson"
CODES = {"MX-BCS","MX-BCN","MX-SON","MX-SIN","US-CA","US-AZ"}
FEES = {"free_verified", "free_reported", "variable", "paid", "unknown"}


def validate(r):
    alert = r.get("access_alert","")
    if not isinstance(alert,str) or len(alert)>90 or not alert.isprintable() or alert!=alert.strip():
        raise ValueError("Use a single short access alert or leave it blank")
    if r.get("shore") not in (None, "", "beach", "other"):
        raise ValueError("Use beach or other for shore")
    if r.get("forecast_point") not in (None, "", "rounded"):
        raise ValueError("Use rounded or leave forecast_point empty")
    if not r.get("name") or not re.fullmatch(r"bcs?-[a-z0-9-]+", r["id"]):
        raise ValueError("Check unique slug and name")
    if r["state"] != r["id"].split("-")[0].upper() or r["coast"] not in {"Gulf","Pacific","Inland"}:
        raise ValueError("State or coast")
    if not (22.7 <= float(r["lat"]) <= 32.85 and -118.7 <= float(r["lon"]) <= -109.1):
        raise ValueError("Outside Baja bounds or coordinates reversed")
    if r["fee_status"] not in FEES or r["precision"] not in {"site","area"}:
        raise ValueError("Fee or coordinate precision")
    if r["kind"] not in {"host","campground","overnight","dispersed"} or r["review"] not in {
            "hold","confirm_host","check_local"}:
        raise ValueError("Stay or review type")
    if not all(r[f].strip() for f in ("fee_detail","access_notes","overnight_evidence","source_date","region")):
        raise ValueError("Missing evidence")
    date.fromisoformat(r["checked_on"])
    links = [r["source_url"]] + (r["check_url"].split("|") if r["check_url"] else [])
    for link in links:
        parts = urlsplit(link)
        if parts.scheme not in {"http","https"} or not parts.hostname:
            raise ValueError("Invalid source")


def read_sites(file):
    with file.open(encoding="utf-8-sig", newline="") as handle:
        records = list(csv.DictReader(handle))
    if not records or len({r["id"] for r in records}) != len(records):
        raise ValueError("Expected distinct campsite IDs")
    for r in records:
        validate(r)
        for col in ["lat","lon"]:
            r[col] = float(r[col])
    return records


def background(folder):
    path = folder/"base.json"
    if not path.exists():
        with urlopen(Request(BASE, headers={"Accept-Encoding":"gzip"}),timeout=60) as response:
            data = response.read()
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        shapes = {f["properties"]["iso_3166_2"]: f["geometry"] for f in json.loads(data)["features"]
                  if f["properties"].get("iso_3166_2") in CODES}
        if set(shapes) != CODES:
            raise ValueError("Unexpected map geometry")
        path.write_text(json.dumps(dict(url=BASE,sha256=hashlib.sha256(data).hexdigest(),shapes=shapes)),
                        encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))["shapes"]


def build(folder=ROOT, refresh=False):
    with writer(folder):
        with Build(folder,refresh) as run:
            result = render(folder,refresh,run)
        # Capture only after successful readback and completion of the build
        # receipt, still holding the writer lock. Research never blocks use.
        if result==0:
            try:
                import weekly
                weekly.capture(folder,run)
            except Exception as error:
                print("Weekly campsite capture unavailable.",type(error).__name__,
                      "Check weekly_review.py. The atlas build succeeded.")
        return result


class ScriptError(RuntimeError):
    pass


def check_script(template):
    """Compile the combined public script without running it or passing any local layers."""
    if (template.count("<script>")!=1 or template.count("</script>")!=1 or
            template.count("__LAYERS__")!=1 or template.count("__CATALOG__")!=1):
        raise ScriptError("Unexpected atlas template. No atlas files replaced.")
    script = template.split("<script>",1)[1].partition("</script>")[0]
    if "__LAYERS__" not in script or "__CATALOG__" not in script:
        raise ScriptError("Missing atlas data slots. No atlas files replaced.")
    node = shutil.which("node")
    if not node:
        print("Node unavailable. Skipped atlas JavaScript syntax check.")
        return
    # Script mode matches the page's single classic script. No DOM or network is needed.
    compile_only = "new (require('node:vm').Script)(require('node:fs').readFileSync(0,'utf8'),{filename:'atlas.js'})"
    try:
        check = subprocess.run([node,"-e",compile_only],input=script.encode(),capture_output=True,timeout=15)
    except (OSError,subprocess.TimeoutExpired) as e:
        raise ScriptError("Atlas JavaScript check could not finish. No atlas files replaced.") from e
    if check.returncode:
        line = re.search(rb"atlas\.js:(\d+)",check.stderr)
        where = " at script line "+line[1].decode() if line else ""
        raise ScriptError("Atlas JavaScript check failed"+where+". No atlas files replaced.")


def research_page(path):
    """Embed only the reviewed, public comparison. A missing page never blocks a forecast."""
    try:
        article = path.read_text(encoding="utf8")
    except (OSError,UnicodeError):
        return ""
    expected = {
        "transfer_view.html":"ade61426d2202475846b3cbeb0561d51a735ba507276b03e0bed19fc96013556",
        "retention_view.html":"746b48134be009c6e38cf105a62cfcebf60078e1c169ce87a50cde0906600eda",
        "gain_view.html":"5dff96d6a4be66f8882add8f857e56de55ba0dc8c6884da85aec300e53529b24",
        "margin_view.html":"50b4ae3aebb0fafba8352a4f9ae736462aafe218aabaea6adf4f10d0d717562b",
    }.get(path.name)
    return escape(article,quote=True) if hashlib.sha256(article.encode()).hexdigest()==expected else ""


def map_stations(rows, reports, as_of, forecast):
    """One map layer for camps, comparisons and meter timing. Keep the collector intact."""
    # Two SEMAR descriptions put this identifier in different areas. See rosalia.md.
    disputed = "STA_ROSALIA_SEM"
    stations = {k:s for k,s in reports.items() if k!=disputed}
    for r in rows:
        for field in ("nearest_recent","station_km","station_check_utc","station_report_utc",
                      "station_receipt_utc","station_same_point","station_point_init","station_review"):
            r.pop(field,None)
        loc = (r["lat"], r["lon"])
        order = sorted((distance(loc,(s["lat"],s["lon"])),k) for k,s in reports.items())
        if order and order[0][1]==disputed:
            r["station_review"] = "rosalia"
        nearest = next((item for item in order if item[1] in stations), None)
        if nearest is None:
            continue
        km,key = nearest
        s = stations[key]
        r.update(nearest_recent=key, station_km=round(km,1), station_check_utc=as_of,
                 station_report_utc=s["report_utc"], station_receipt_utc=s["receipt_utc"])
        grid = forecast["data"].get(r["id"]) if forecast else None
        if grid and s.get("point") and s.get("init")==forecast["init"]:
            r.update(station_same_point=s["point"] == [grid["lat"], grid["lon"]],
                     station_point_init=s["init"])
    return stations


def render(folder,refresh,run):
    rows = read_sites(folder/"campsites.csv")
    targets, points, run.version = request_points(rows)
    run.phase = "forecast"
    run.forecast = forecast = outlook(folder, rows, refresh)
    run.phase = "render"
    as_of, reports = overlay(folder.parent/"archive", forecast["init"] if forecast else None)
    stations = map_stations(rows, reports, as_of, forecast)
    features = []
    for r in rows:
        loc = (r["lat"], r["lon"])
        features.append(dict(type="Feature", id=r["id"], properties=r,
                             geometry=dict(type="Point", coordinates=list(reversed(loc)))))
    template = Path(__file__).with_name("sites.html").read_text(encoding="utf-8")
    template = template.replace("__RESEARCH_PAGE__",research_page(Path(__file__).with_name("transfer_view.html")))
    template = template.replace("__RETENTION_PAGE__",research_page(Path(__file__).with_name("retention_view.html")))
    template = template.replace("__GAIN_PAGE__",research_page(Path(__file__).with_name("gain_view.html")))
    template = template.replace("__MARGIN_PAGE__",research_page(Path(__file__).with_name("margin_view.html")))
    template = template.replace("/* WIND_MODULE */", Path(__file__).with_name("wind.js").read_text(encoding="utf-8"))
    template = template.replace("/* STATION_TIME */", Path(__file__).with_name("station_time.js").read_text(encoding="utf-8"))
    template = template.replace("/* PLANNER_MODULE */", Path(__file__).with_name("planner.js").read_text(encoding="utf-8"))
    template = template.replace("/* BROWSER_WEATHER */", Path(__file__).with_name("browser_weather.js").read_text(encoding="utf-8"))
    template = template.replace("/* LOCAL_MAP */", Path(__file__).with_name("local-map.js").read_text(encoding="utf-8"))
    template = template.replace("/* PLACE_MAP */", Path(__file__).with_name("place-map.js").read_text(encoding="utf-8"))
    template = template.replace("/* FIELD_PINS */", Path(__file__).with_name("field_pins.js").read_text(encoding="utf-8"))
    template = template.replace("/* MAP_INPUT */", Path(__file__).with_name("map-input.js").read_text(encoding="utf-8"))
    template = template.replace("/* PICK_FIT */", Path(__file__).with_name("pick_fit.js").read_text(encoding="utf-8"))
    template = template.replace("/* SHARED_HOURS */", Path(__file__).with_name("shared_hours.js").read_text(encoding="utf-8"))
    template = template.replace("/* SETUP_RANGE */", Path(__file__).with_name("setup_range.js").read_text(encoding="utf-8"))
    template = template.replace("/* SCORE_MARGIN */", Path(__file__).with_name("score_margin.js").read_text(encoding="utf-8"))
    template = template.replace("/* SHORT_STAY */", Path(__file__).with_name("short_stay.js").read_text(encoding="utf-8"))
    template = template.replace("/* STAY_TIME */", Path(__file__).with_name("stay_time.js").read_text(encoding="utf-8"))
    template = template.replace("/* MAP_DRIVE */", Path(__file__).with_name("map_drive.js").read_text(encoding="utf-8"))
    template = template.replace("/* DRIVE_CHANGES */", Path(__file__).with_name("drive_changes.js").read_text(encoding="utf-8"))
    template = template.replace("/* PLANNER_UI */", Path(__file__).with_name("planner-ui.js").read_text(encoding="utf-8"))
    template = template.replace("/* WIND_LOG */", Path(__file__).with_name("wind_log.js").read_text(encoding="utf-8"))
    check_script(template)
    payload = dict(sites=rows, shapes=background(folder), stations=stations, asof=as_of, forecast=forecast)
    layers = read_layers(folder)
    layers["windVersion"] = run.version
    layers["windPoints"] = [[*point, [key for key, target in targets.items() if target == point]]
                            for point in points]
    earlier = previous_issue(folder, rows, forecast)
    if earlier:
        layers["previousIssue"] = earlier
    attach_detours(layers, folder, rows)
    attach_crossings(layers, folder, rows)
    attach_road_gaps(layers, folder, rows)
    attach_road_ends(layers, folder, rows)
    attach_surfaces(layers, folder, rows)
    attach_upwind(layers, folder, rows, forecast)
    attach_approaches(layers, folder, rows)
    attach_shore_pair(layers, folder, rows)
    attach_road_notes(layers, folder, rows)
    attach_outings(layers, folder, rows)
    attach_leads(layers, folder)
    attach_lead_shore(layers, folder)
    attach_lead_evidence(layers, folder)
    template = template.replace("__LAYERS__", json.dumps(layers, ensure_ascii=False,
                                separators=(",", ":")).replace("<", "\\u003c"))
    page = template.replace("__CATALOG__",json.dumps(payload,ensure_ascii=False).replace("<","\\u003c"))
    run.companion(json.dumps(
        dict(type="FeatureCollection", features=features),ensure_ascii=False,indent=2).encode())
    run.install(page.encode())
    print(len(rows),"locations and",len(stations),"recent stations as of",as_of)
    if forecast:
        print("IFS initialization", forecast["init"], "retrieved", forecast["fetched"],
              "sites", len(forecast["data"]), "hours per site", forecast["hours"])
        if forecast["failed"]:
            print("Refresh incomplete. Kept the last validated forecast.")
            return 1
        if refresh:
            try:
                refresh_notice(folder, rows, now())
            except (OSError,ValueError):
                print("Campsite history check unavailable. The current atlas is ready.")
    else:
        print("No forecasts embedded. Enable rounded weather points and run with --refresh.")
        return int(refresh)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Fetch the latest eligible full IFS cycle")
    try:
        raise SystemExit(build(refresh=parser.parse_args().refresh))
    except (BuildBusy,ScriptError) as error:
        parser.exit(2,str(error)+"\n")
    except PermissionError:
        parser.exit(2,"Atlas build could not finish. Check local file access and run "
                    "python research/atlas_history.py before relying on the file.\n")
