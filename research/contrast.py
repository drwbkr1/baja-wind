"""Blind Ensenada stress test using hypothetical winds and two frozen October fits."""
import argparse
from contextlib import closing
import csv
from datetime import datetime, timedelta
from importlib.metadata import version
import io
import json
from math import isfinite
from pathlib import Path
import sqlite3

import coastal_identity as identity
import coastal_minutes as minute
import collect
from collect import require
import exposure
import exposure_sources as source
import exposure_study as model
import station_screen as screen

ROOT = source.ROOT.parent/"ensenada-contrast-v1"
DESIGN = "79dcc36582a7e4ceabe4c46968b477c25b3a2b2c805b9a1c35ac8ce580102e4e"
REPORT = "64b8c8c97af52d49f6c1a4587c3abe874b2c638e95393875da321ab1f15081c6"
GRID = "e28f32974f719448c8ff6cf0faffa0dc38dabe10449354af48912c717f0a5dac"
TILE = "48d97688ed4d1b7475eb5cd4d0fbc427340d9f7651c66d03cafb70b7def57cc8"
DAM = "PRESAEMILIOLOPEZZAMORAENSENADA"
FITS = ("six", "omit_cabo_pulmo")
SHIFTS = ("center", "north", "east", "south", "west")
SPEEDS = (5, 10, 15)
SECTORS = range(16)
# Only the hour and lead matter to the estimator. No forecast is opened for this synthetic date.
INIT = datetime(2000, 1, 1)


def text_hash(path):
    return minute.digest(path.read_text(encoding="utf-8").encode())


def locations():
    """Read station metadata and the geographic fields of the original model grid."""
    docs, receipts = identity.load()
    entry = identity.metadata(docs)["ENSB"]
    port = entry["catalog"]
    require(port == entry["chart"] == minute.POSITIONS["ENSB"], "Check the Ensenada position")
    raw, grid = minute.unpack(minute.ROOT/"grid-land.json.gz", minute.grid_url("land"))
    require(grid["sha256"] == GRID, "Changed grid receipt")
    point = json.loads(raw)[0]
    require(point.get("location_id", 0) == 0 and "hourly" not in point, "Wrong grid response")
    cell = point["latitude"], point["longitude"]
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro", uri=True)) as db:
        panel, held, past = screen.inputs(db)
        require(DAM not in held and any(k == "ifs/2026-12-14T12:00:00" for k, *_ in past),
                "Dam on hold or comparison issue unavailable")
        _, cells = screen.positions(db, panel, held, past)
        require(cells[DAM] == cell, "The two land grid points differ")
        dam = panel[DAM]["lat"], panel[DAM]["lon"]
    return (port, dam), dict(metadata=receipts, grid=grid, common_cell=cell,
                             roster=screen.ROSTER, archive=screen.RECEIPTS, holds=sorted(held))


def frozen():
    path = source.ROOT/("transfer-"+REPORT[:20]+".json")
    raw = path.read_bytes()
    require(minute.digest(raw) == REPORT, "Unexpected transfer study")
    study = json.loads(raw)
    for name in ("exposure", "exposure_study"):
        require(source.sha(Path(__file__).with_name(name+".py")) == study["code_sha256"][name],
                "Review changed feature or prediction code")
    fits = {}
    for name in FITS:
        fold = study["studies"][name]["folds"]["north"]
        expected = ["LA_PAZ", "TODOSSANTOS_EMA"]
        if name == "six":
            expected.insert(0, "CABOPULMO")
        require(fold["donors"] == expected, "Unexpected donors")
        fits[name] = {k:fold["models"][k] for k in ("both", "direction")}
    return fits


def maps():
    url = source.tile_url(31, -117)
    tile = screen.MAPS/url.split("/")[-1]
    shore = screen.MAPS/source.COAST.split("/")[-1]
    records = [source.verify(tile, url, "surface"), source.verify(shore, source.COAST, "shore")]
    require(records[0]["sha256"] == TILE, "Ensenada tile changed")
    return {(31, -117):source.tile(tile, 31, -117)}, exposure.coast(shore), records


def profiles(pos, tiles, land):
    points = [pos]+[exposure.project(*pos, angle, 90) for angle in range(0, 360, 90)]
    return {name:dict(xy=point, **exposure.profile(*point, tiles, land))
            for name, point in zip(SHIFTS, points, strict=True)}


def evaluate(panel, fits, speed, sector):
    row = dict(speed=speed, angle=sector*22.5, init=INIT, valid=INIT+timedelta(hours=20))
    x = model.features(row, panel)
    results = {}
    for name, models in fits.items():
        fit = models["both"]
        inside = {key:fit["minimum"][key] <= x[key] <= fit["maximum"][key] for key in ("hill", "sea")}
        results[name] = dict(raw=speed, direction=model.predict(models["direction"], x),
                             corrected=model.predict(fit, x), inside=inside)
    return results


def contrast(port, dam):
    raw = port["raw"]-dam["raw"]
    direction = port["direction"]-dam["direction"]
    require(raw == direction == 0,
            "Common weather inputs must give a tie without geography")
    gap = port["corrected"] - dam["corrected"]
    require(isfinite(gap), "Missing prediction")
    outside = [site+"_"+k for site,p in (("port",port),("dam",dam))
               for k in ("hill", "sea") if not p["inside"][k]]
    return dict(raw=raw, direction=direction, gap=gap, supported=not outside, outside=outside)


def scores(port, dam, fits, speed):
    rows = {}
    for sector in SECTORS:
        a, b = [{k:evaluate(profile, fits, speed, sector) for k,profile in panels.items()}
                for panels in (port, dam)]
        for first in SHIFTS:
            for second in SHIFTS:
                for name in FITS:
                    rows[sector,first,second,name] = contrast(a[first][name], b[second][name])
    return rows


def agreement(rows):
    """Every input must point to the same site. A tie never confirms an ordering."""
    gaps = [r["gap"] for r in rows]
    require(gaps and all(map(isfinite, gaps)), "Empty or invalid comparison")
    side = 1 if min(gaps)>1e-9 else -1 if max(gaps)<-1e-9 else 0
    return dict(side=side, supported=all(r["supported"] for r in rows),
                large=bool(side) and min(map(abs, gaps))>=2)


def summarize(rows, speed):
    require(len(rows) == len(SECTORS)*len(SHIFTS)**2*len(FITS), "Incomplete perturbation table")
    counts = dict(speed_mph=speed, sectors=len(SECTORS), raw_ties=0, direction_ties=0,
                  port_calmer=0, dam_calmer=0, same_sign=0, nominal_in_range=0, nominal_2mph=0,
                  positions=0, directions=0, joint=0, joint_in_range=0, joint_2mph_in_range=0)
    for k in SECTORS:
        def check(shifts, sectors):
            return agreement([rows[i%16,a,b,name] for i in sectors for a in shifts for b in shifts
                              for name in FITS])
        center, adjacent = ("center",), (k-1,k,k+1)
        nominal = check(center, (k,))
        placements = check(SHIFTS, (k,))
        directions = check(center, adjacent)
        joint = check(SHIFTS, adjacent)
        for control in ("raw", "direction"):
            counts[control+"_ties"] += all(rows[k,"center","center",fit][control]==0 for fit in FITS)
        counts["port_calmer"] += nominal["side"] < 0
        counts["dam_calmer"] += nominal["side"] > 0
        counts["same_sign"] += bool(nominal["side"])
        counts["nominal_in_range"] += bool(nominal["side"]) and nominal["supported"]
        counts["nominal_2mph"] += nominal["large"]
        counts["positions"] += bool(placements["side"])
        counts["directions"] += bool(directions["side"])
        counts["joint"] += bool(joint["side"])
        counts["joint_in_range"] += bool(joint["side"]) and joint["supported"]
        counts["joint_2mph_in_range"] += joint["large"] and joint["supported"]
    return counts


def diagnostics(rows, speed, port, dam):
    """Follow-up after seeing the low support count and the shoreline mismatch."""
    outside = []
    for fit in FITS:
        misses = [rows[k,"center","center",fit]["outside"] for k in SECTORS]
        for site in ("port", "dam"):
            hill = [site+"_hill" in m for m in misses]
            sea = [site+"_sea" in m for m in misses]
            outside.append(dict(speed_mph=speed, fit=fit, site=site, sectors=len(SECTORS),
                                horizon_outside=sum(hill), ocean_outside=sum(sea),
                                either_outside=sum(a or b for a,b in zip(hill,sea))))
    on_land = [(a,b) for a in SHIFTS for b in SHIFTS if port[a]["land"] and dam[b]["land"]]
    if not on_land:
        return outside, None
    joint = [agreement([rows[i%16,a,b,f] for i in (k-1,k,k+1) for a,b in on_land for f in FITS])
             for k in SECTORS]
    return outside, dict(speed_mph=speed, pairs=len(on_land),
                         same_sign=sum(bool(r["side"]) for r in joint),
                         in_range=sum(bool(r["side"]) and r["supported"] for r in joint),
                         large_in_range=sum(r["large"] and r["supported"] for r in joint))


def run():
    require(text_hash(Path(__file__).with_name("contrast_design.md")) == DESIGN, "Study design changed")
    xy, receipts = locations()
    fits = frozen()
    tiles, land, receipts["geography"] = maps()
    port, dam = [profiles(pos, tiles, land) for pos in xy]
    summary, cases, outside, land_only = [], [], [], []
    for speed in SPEEDS:
        rows = scores(port, dam, fits, speed)
        summary.append(summarize(rows, speed))
        misses, subset = diagnostics(rows, speed, port, dam)
        outside.extend(misses)
        land_only.append(subset)
        cases.extend([speed, *key, value] for key, value in sorted(rows.items()))
    return dict(scope="Synthetic winds only", design=DESIGN, transfer=REPORT, receipts=receipts,
                code={name:text_hash(Path(__file__).with_name(name+".py")) for name in
                      ("contrast","exposure","exposure_study","coastal_identity","coastal_minutes",
                       "station_screen","exposure_sources","collect")},
                software={k:version(k) for k in ("pillow","numpy","shapely","pyshp")},
                port=port, dam=dam, cases=cases, summary=summary, outside=outside, land_only=land_only)


def table(summary):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(summary[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(summary)
    return out.getvalue()


def save(report):
    ROOT.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(report, sort_keys=True, allow_nan=False).encode()
    path = ROOT/("contrast-"+minute.digest(raw)[:20]+".json")
    if not path.exists():
        minute.publish(path, raw)
    require(path.read_bytes() == raw, "Private report changed")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="Keep private scenarios and source receipts")
    parser.add_argument("--check", action="store_true", help="Compare with published aggregate tables")
    args = parser.parse_args()
    report = run()
    if args.save:
        print(save(report).name)
    for site in ("port","dam"):
        profiles = report[site]
        print(site, "center on land", profiles["center"]["land"],
              "land positions", sum(p["land"] for p in profiles.values()), "of", len(profiles))
    for key in ("summary","outside","land_only"):
        output = table(report[key])
        if args.check:
            path = Path(__file__).with_name("summary")/("contrast_"+key+".csv")
            require(path.read_text(encoding="utf-8")==output, "Changed summary "+key)
        print(output, end="")


if __name__ == "__main__":
    main()
