"""Retrospective pin and forecast-request sensitivity, offline. No route or entrance inference."""
import argparse
from collections import Counter
import json
from math import hypot, isclose
from pathlib import Path

import approach
from collect import require
import detour_study as prior
from outlook import digest, weather_point
from road_study import panel
from stability import save

DESIGN = "31a3b056b7b06d2d9b13fbfa972f44dda12fb5066f169ea09234b0bf675a84eb"
SNAPSHOT = "4a66d9b17b5e4f19c98348ce9cb33dda04766561444f1d8bfb530a725d0786d9"
DRIVES = "1302615f8d9bb118bb36b92323e1a9da057cc526ccc8715ddcb6b80ae87a4a16"
OUTPUT = prior.OUTPUT.parent/"approaches-v1"
PINS = ("group", "precision", "n", "overview_250", "road_250", "gained", "lost",
        "track_only_250", "neither_250", "road_1000", "missing", "same", "changed", "changed_250")
PAIRS = ("days", "starts", "unit", "n", "both_250", "both_1000", "missing", "same", "changed")


def snapshot(folder, stamp):
    raw = (folder/("replay-"+stamp[:20]+".json")).read_bytes()
    require(digest(raw) == stamp, "Private replay changed")
    return json.loads(raw)


def measure(site, matches):
    require(site["forecast_point"] == "rounded", "No rounded forecast")
    for key in ("road", "track", "overview"):
        if key in matches:
            d, _, _, x, y = matches[key]
            require(isclose(hypot(x, y), d, abs_tol=1e-8) and 0 <= d <= 1000, "Road distance mismatch")
    near = {k: k in matches and matches[k][0] <= 250 for k in ("road", "track", "overview")}
    road = matches.get("road")
    changed = None
    if road is not None:
        projected = approach.unproject(site, *road[-2:])
        changed = weather_point(projected) != weather_point(site)
    require(matches.get("changed") is changed, "Projected request mismatch")
    return dict(overview_250=near["overview"], road_250=near["road"],
                gained=near["road"] and not near["overview"], lost=near["overview"] and not near["road"],
                track_only_250=near["track"] and not near["road"], neither_250=not near["track"] and not near["road"],
                road_1000=road is not None, missing=road is None, same=changed is False, changed=changed is True,
                changed_250=near["road"] and changed is True)


def pin_table(sites, flags):
    for group in ("eligible", "free_beach"):
        for precision in ("all", "area", "site"):
            ids = [k for k, s in sites.items() if (precision == "all" or precision == s["precision"])
                   and (group == "eligible" or s["shore"] == "beach"
                        and s["fee_status"] in ("free_verified", "free_reported"))]
            yield dict(group=group, precision=precision, n=len(ids),
                       **{col: sum(flags[k][col] for k in ids) for col in PINS[3:]})


def pair_table(details, flags):
    for days in (3, 5):
        for starts in ("mon", "tue-thu", "all"):
            pairs = [tuple(r["pair"]) for r in details if r["days"] == days
                     and (starts == "all" or r["starts"] == starts)]
            for unit, items in (("choices", pairs), ("distinct", sorted(set(pairs)))):
                counts = Counter()
                for a, b in items:
                    x, y = flags[a], flags[b]
                    counts["both_250"] += x["road_250"] and y["road_250"]
                    if x["missing"] or y["missing"]:
                        counts["missing"] += 1
                    else:
                        counts["both_1000"] += 1
                        counts["changed" if x["changed"] or y["changed"] else "same"] += 1
                yield dict(days=days, starts=starts, unit=unit, n=len(items), **{k: counts[k] for k in PAIRS[4:]})


def study(rebuild=False):
    text = Path(__file__).with_name("approach_design.md").read_text(encoding="utf-8")
    require(digest(text.encode()) == DESIGN, "Different pin design")
    geometry = snapshot(OUTPUT, SNAPSHOT)
    history = snapshot(prior.OUTPUT, DRIVES)
    require(history["design"] == prior.DESIGN and history["follow"] == prior.FIVE
            and history["shortcut_sha256"] == prior.GRAPH and history["receipts"] == geometry["receipts"],
            "Map or forecast scenario mismatch")
    sites = panel(geometry["sites"])
    require(len(geometry["sites"]) == len(geometry["matches"]) == 57 and len(sites) == 27, "Unexpected pin panel")
    graph, _ = prior.shortcuts(geometry["receipts"], False)
    require(graph["pins"] == prior.detour.identity(sites), "Different campsite locations")
    for code, expected in geometry["receipts"].items():
        _, actual = approach.verify(prior.previous.SNAPSHOT, code)
        require(actual == expected, "Road source differs")
    if rebuild:
        _, new = approach.build(prior.previous.SNAPSHOT, geometry["sites"])
        for key in ("layer", "matches", "receipts", "audits", "packages"):
            require(json.loads(json.dumps(new[key])) == geometry[key], "Different geometry: "+key)
        require(json.loads(json.dumps(prior.run()["details"])) == history["details"], "Different wind choices")
    flags = {k: measure(s, geometry["matches"][k]) for k, s in sites.items()}
    return dict(design=DESIGN, geometry=SNAPSHOT, drives=DRIVES, checks=flags,
                code=digest(Path(__file__).read_bytes()), pins=list(pin_table(sites, flags)),
                pairs=list(pair_table(history["details"], flags)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Recompute geometry and wind choices")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="Save a private replay only")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    report = study(args.rebuild)
    if args.save:
        print("Private report", save(OUTPUT, report).name)
    for key, fields in (("pins", PINS), ("pairs", PAIRS)):
        text = prior.previous.drive.table(report[key], fields)
        if args.verify:
            require(text == (prior.SUMMARY/("approach_"+key+".csv")).read_text(encoding="utf-8"),
                    "Public counts differ")
            print(key, len(report[key]), "rows verified")
        elif not args.save:
            print(text, end="")
