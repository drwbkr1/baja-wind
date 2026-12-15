"""Offline autumn screen for airport reports near the station study's UTC clock."""
import argparse
from collections import defaultdict
from contextlib import closing
import csv
from datetime import datetime, timedelta
from hashlib import sha256
from importlib.metadata import version
from itertools import combinations
import io
import json
from pathlib import Path
import platform
import sqlite3
from statistics import median

from acquire import AIRPORTS, IEM
import collect
from collect import require
from evaluate import distance
from prospective import digest
import station_screen as coast

ROOT = coast.ROOT.parent / "airport-screen-v1"
DESIGN = "cc2f7d385fbf3f7e2fd01907e4644554fcc8f1edea626d8e8dafc683c2d888dd"
CLOCK_DESIGN = "19fbf6a7dce5ab99e5c4491b6f74e4c2070dcbcef47c14b11b1c98e3b112f526"
MATCH_DESIGN = "8906e62ff46363a14865917343accfa3837a8868a1f9ba0c777a2fdefef40a51"
RECEIPTS = "ea085ed395e2db2b6320ac26efc6fd9720fe9de51f9a64c669884446739ac257"
BASELINE = "5b7ffd1bf9aa429f98393639cd268d59e26fb3ac237bca91e27663926f058e9e"
MASKS = "7410708969dd7d841c32178fe616879980c792084eab178ad7d4b9a097f703b3"
TOLERANCES = (0, 5, 10, 15, 20, 29)
CAPS = (100, 175)
CLOCKS = {0: TOLERANCES, -20: (0, 5), 40: (0, 5)}
MARKS = range(-20, 21, 10)
PUBLIC = {
    "airports": "shift_min tolerance_min cap_m airport reports hours minimum median_min "
                "geography prior_group eligible",
    "pairs": "shift_min tolerance_min cap_m a b within_100km new_groups eligible "
             "hours days windows complete recurring",
    "totals": "shift_min tolerance_min cap_m radius_km possible eligible recurring both_new "
              "original_disjoint combined_disjoint",
    "matches": "airport station halfway airport_hours requested same_minute median_gap_min "
               "max_gap_min hours days windows complete",
}


def design():
    for name, expected in (("airport_design.md", DESIGN), ("airport_clock.md", CLOCK_DESIGN),
                           ("airport_matching.md", MATCH_DESIGN)):
        note = Path(__file__).with_name(name).read_text(encoding="utf-8")
        require(sha256(note.encode()).hexdigest() == expected, "Changed airport design")


def catalog(db, panel, receipts):
    _, url, _, h = next(r for r in receipts if r[0] == "airports")
    require(url == IEM + "geojson/network/MX__ASOS.geojson", "Unexpected airport catalog")
    heights = {}
    for row in json.loads(coast.payload(db, "airports", h))["features"]:
        k, p = row["id"], row["properties"]
        if k in AIRPORTS:
            require(k not in heights and p["sid"] == k and p["country"] == "MX"
                    and p["network"] == "MX__ASOS" and p["sname"] == panel[k]["name"]
                    and datetime.fromisoformat(p["archive_begin"]) <= coast.START
                    and p["archive_end"] is None, "Airport catalog mismatch")
            heights[k] = float(p["elevation"])
    require(set(heights) == set(AIRPORTS), "Missing airport")
    return heights


def read_airports(db):
    files = db.execute("""SELECT key,url,fetched_utc,sha256 FROM raw
        WHERE key LIKE 'obs/IEM/%' AND fetched_utc < ? ORDER BY key""",
        (collect.stamp(coast.CUTOFF),)).fetchall()
    require(digest(files) == RECEIPTS, "Unexpected airport receipts")
    reports = defaultdict(list)
    for (key, url, stamp, h), days in zip(files, (91, 7), strict=True):
        receipt = datetime.fromisoformat(stamp)
        lo = receipt.replace(hour=0, minute=0, second=0) - timedelta(days=days)
        hi = lo + timedelta(days=days+1)
        require(url == collect.metar_url(lo, hi) and key == "obs/IEM/" + stamp[:10],
                "Airport source or clock changed")
        raw = coast.payload(db, key, h)
        require(raw.decode("utf-8-sig").splitlines()[0] == "station,valid,sknt,drct,gust",
                "Unexpected airport fields")
        for k, valid, speed, direction, gust in collect.parse_metar(raw):
            when = datetime.fromisoformat(valid)
            require(lo <= when < hi and not when.second and not when.microsecond,
                    "Invalid airport reporting minute")
            if coast.START <= when < coast.END:
                require(when <= receipt and lo <= coast.START and hi >= coast.END,
                        "Unexpected airport revision or early receipt")
                reports[k].append((when, speed, direction, gust))
    require(set(reports) == set(AIRPORTS), "Incomplete airport panel")
    return reports, files


def index_reports(reports, shift=0):
    """Assign each minute to at most one target, before inspecting the wind."""
    require(shift in CLOCKS, "Unknown clock")
    targets = frozenset(coast.CLOCK)
    indexed = defaultdict(lambda: defaultdict(set))
    for when, *fields in reports:
        require(when.tzinfo is None and not when.second and not when.microsecond,
                "Use whole UTC minutes")
        adjusted = when - timedelta(minutes=shift)
        minutes = adjusted.minute if adjusted.minute < 30 else adjusted.minute - 60
        target = adjusted - timedelta(minutes=minutes)
        if target in targets and abs(minutes) < 30:
            indexed[target][minutes].add(tuple(fields))
    return indexed


def closest(times, limit):
    """Return offset, speed and disposition. Never skip a closer invalid report."""
    if not times or min(map(abs, times)) > limit:
        return None, None, "outside"
    delta = min(times, key=abs)
    if delta and -delta in times:
        return None, None, "equidistant"
    if len(times[delta]) != 1:
        return None, None, "conflict"
    speed, _, _ = next(iter(times[delta]))
    if speed is None:
        return None, None, "missing_speed"
    return delta, speed, "matched"


def align(indexed, limit):
    require(limit in TOLERANCES, "Unknown tolerance")
    values = [closest(indexed.get(t), limit) for t in coast.CLOCK]
    offsets = [d for d, _, _ in values]
    timing = coast.summarize([(v, reason) for _, v, reason in values])
    return dict(timing, offsets=offsets)


def overlap(left, right, limit):
    require(len(left) == len(right) == len(coast.CLOCK), "Incomplete target series")
    matched = [x is not None and y is not None and abs(x-y) <= limit
               for x, y in zip(left, right)]
    days, windows = coast.coverage(matched, matched)
    complete = [min(days[i:i+3]) == 8 for week in range(0, 56, 7) for i in (week, week+3)]
    return dict(hours=sum(matched), days=sum(d >= 6 for d in days), windows=sum(windows),
                complete=sum(complete), by_day=days)


def usable(revisions):
    """At minute precision, keep one timestamp and one unambiguous latest speed."""
    if not revisions or len({t for t, _, _ in revisions}) != 1:
        return False
    if any(t > receipt for t, receipt, _ in revisions):
        return False
    latest = max(receipt for _, receipt, _ in revisions)
    values = {v for _, receipt, v in revisions if receipt == latest}
    return len(values) == 1 and None not in values


def shifted_masks(db, panel, receipts, stations, timing):
    # Derive only availability. Check minute zero against the original SQL implementation.
    targets = {shift: [t + timedelta(minutes=shift) for t in coast.CLOCK]
               for shift in sorted(set(CLOCKS).union(MARKS))}
    wanted = {t for times in targets.values() for t in times}
    found = defaultdict(list)
    for key, _, stamp, h in receipts:
        if not key.startswith("obs/"):
            continue
        k = key.split("/")[1]
        if k not in stations:
            continue
        receipt = datetime.fromisoformat(stamp)
        for _, valid, v, _, _ in collect.parse_sivea(coast.payload(db, key, h), k, panel[k]):
            when = datetime.fromisoformat(valid)
            minute = when.replace(second=0)
            if minute in wanted:
                found[k, minute].append((when, receipt, v))
    masks = {s: {k: [usable(found[k, t]) for t in times] for k in sorted(stations)}
             for s, times in targets.items()}
    require(all(mask == timing[k]["mask"] for k, mask in masks[0].items()),
            "Minute-zero coverage changed")
    return masks


def scheduled(offset, drop_ties):
    """Select a scheduled minute by time alone, before testing its availability."""
    if offset is None:
        return None
    require(type(offset) is int and -20 <= offset <= 20, "Airport report outside search period")
    if drop_ties and offset % 10 == 5:
        return None
    return min(MARKS, key=lambda mark: abs(mark-offset))


def match_minutes(pairs, aligned, masks):
    for p in pairs:
        if p["shift_min"] != 0 or p["tolerance_min"] != 20 or p["cap_m"] != 100:
            continue
        airport, partner = sorted([p["a"], p["b"]], key=lambda k: k not in aligned)
        if partner in aligned:
            continue
        offsets = aligned[airport]["offsets"]
        for drop in (False, True):
            marks = [scheduled(d, drop) for d in offsets]
            times = [d if d is not None and masks[d][partner][i] else None for i, d in enumerate(marks)]
            gaps = [abs(x-y) for x, y in zip(offsets, times) if y is not None]
            for series in (offsets, times):
                used = [t + timedelta(minutes=d) for t, d in zip(coast.CLOCK, series) if d is not None]
                require(len(set(used)) == len(used), "Repeated report")
            require(all(g <= 5 for g in gaps), "Reports too far apart")
            yield dict(airport=airport, station=partner, halfway="drop" if drop else "earlier",
                       airport_hours=sum(d is not None for d in offsets),
                       requested=sum(d is not None for d in marks),
                       same_minute=gaps.count(0), median_gap_min=median(gaps) if gaps else "",
                       max_gap_min=max(gaps, default=""), **overlap(offsets, times, 5))


def assess(timing, geo, cap):
    flags = coast.exclusions(timing, geo, 10)
    if 100 < geo["catalog"] <= cap:
        flags.remove("elevation")
    spatial = [x for x in flags if x not in ("coverage", "constant")]
    return dict(geography=spatial[0] if spatial else "pass", eligible=not flags, flags=flags)


def compare(shift, limit, cap, aligned, masks, geo, xy, base):
    stations = base["stations"]
    groups = {k: row["group"] for k, row in stations.items()}
    prior = {groups[k] for k in coast.OLD if groups[k] is not None}
    status = {k: assess(aligned[k], geo[k], cap) for k in aligned}
    for k in status:
        status[k]["prior_group"] = int(groups[k] in prior)
    offsets = {k: [0 if ok else None for ok in mask] for k, mask in masks.items()}
    offsets.update({k: aligned[k]["offsets"] for k, r in status.items() if r["geography"] == "pass"})
    settings = dict(shift_min=shift, tolerance_min=limit, cap_m=cap)
    pairs = []
    for a, b in combinations(sorted(offsets), 2):
        airports = [k for k in (a, b) if k in status]
        if not airports or groups[a] == groups[b]:
            continue
        km = distance(xy[a], xy[b])
        if km > 200:
            continue
        support = overlap(offsets[a], offsets[b], limit)
        eligible = all(status[k]["eligible"] for k in airports)
        pairs.append(dict(**settings, a=a, b=b, within_100km=int(km <= 100),
                          new_groups=sum(groups[k] not in prior for k in (a, b)),
                          eligible=int(eligible), **support,
                          recurring=int(eligible and support["windows"] >= 12)))
    totals = []
    for radius in (100, 200):
        original = [(groups[p["a"]], groups[p["b"]]) for p in base["pairs"] if p["km"] <= radius
                    and sum(coast.coverage(masks[p["a"]], masks[p["b"]])[1]) >= 12]
        near = [p for p in pairs if p["within_100km"] or radius == 200]
        keep = [p for p in near if p["recurring"]]
        edges = [(groups[p["a"]], groups[p["b"]]) for p in keep]
        totals.append(dict(**settings, radius_km=radius, possible=len(near),
                           eligible=sum(p["eligible"] for p in near), recurring=len(keep),
                           both_new=sum(p["new_groups"] == 2 for p in keep),
                           original_disjoint=coast.disjoint(original),
                           combined_disjoint=coast.disjoint(original + edges)))
    return status, pairs, totals


def run():
    design()
    archive = collect.HOME / "wind.sqlite3"
    with closing(sqlite3.connect(archive.as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        panel, held, receipts = coast.inputs(db)
        require(not set(AIRPORTS).intersection(held), "Airport on hold")
        heights, cells = coast.positions(db, panel, held, receipts)
        timing = coast.station_hours(db, panel, held, receipts, heights)
        require(digest(timing) == MASKS, "Station coverage changed")
        heights.update(catalog(db, panel, receipts))
        reports, files = read_airports(db)
        # Use only the seven original references and candidates for pairing.
        stations = {k for k in timing if k in coast.SECTORS and k != "CABOPULMO"}
        stations.update(("STA_ROSALIA", "PRESAEMILIOLOPEZZAMORAENSENADA"))
        masks = shifted_masks(db, panel, receipts, stations, timing)
    geo, sources = coast.geography(panel, heights)
    base = coast.screen(panel, held, cells, timing, geo, 10)
    require(digest(base) == BASELINE and stations == {k for k, r in base["stations"].items()
            if r["state"] in ("reference", "candidate")}, "Station screen changed")
    xy = {k: (r["lat"], r["lon"]) for k, r in panel.items() if k not in held}
    airports, pairs, totals, detail, matches = [], [], [], [], []
    for shift, tolerances in CLOCKS.items():
        index = {k: index_reports(reports[k], shift) for k in sorted(reports)}
        for limit in tolerances:
            aligned = {k: align(t, limit) for k, t in index.items()}
            detail.append(dict(shift_min=shift, tolerance_min=limit, alignment=aligned))
            for cap in CAPS:
                status, paired, summary = compare(shift, limit, cap, aligned, masks[shift], geo, xy, base)
                pairs.extend(paired)
                totals.extend(summary)
                matches.extend(match_minutes(paired, aligned, masks))
                for k, r in aligned.items():
                    offsets = [d for d in r["offsets"] if d is not None]
                    airports.append(dict(shift_min=shift, tolerance_min=limit, cap_m=cap, airport=k,
                                         reports=len(reports[k]), hours=r["hours"], minimum=r["minimum"],
                                         median_min=median(offsets) if offsets else "",
                                         geography=status[k]["geography"], prior_group=status[k]["prior_group"],
                                         eligible=int(status[k]["eligible"])))
    with closing(sqlite3.connect(archive.as_uri()+"?mode=ro", uri=True)) as db:
        require(held == collect.holds(db), "Station holds changed")
    modules = ("airport_screen", "station_screen", "collect", "asof", "acquire", "evaluate", "exposure",
               "exposure_sources", "quality", "prospective")
    return dict(cutoff=collect.stamp(coast.CUTOFF), receipts=receipts+files, geography=sources,
                design=[DESIGN, CLOCK_DESIGN, MATCH_DESIGN], holds=held, cells=cells, siting=geo,
                baseline=base, matches=matches,
                clocks=masks, detail=detail, airports=airports, pairs=pairs, totals=totals,
                python=platform.python_version(), versions={k: version(k) for k in ("numpy","pillow","pyshp","shapely")},
                code={k: coast.source.sha(Path(__file__).with_name(k+".py")) for k in modules})


def table(report, name):
    """Export aggregate fields only, including when reading a saved private report."""
    out = io.StringIO()
    fields = PUBLIC[name].split()
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in report[name]:
        writer.writerow({k: row[k] for k in fields})
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--csv", choices=PUBLIC)
    action.add_argument("--save", action="store_true", help="Save the private coverage audit")
    args = parser.parse_args()
    report = run()
    if args.save:
        ROOT.mkdir(exist_ok=True)
        raw = json.dumps(report, allow_nan=False, sort_keys=True).encode()
        path = ROOT / ("coverage-" + sha256(raw).hexdigest()[:20] + ".json")
        if path.exists():
            require(path.read_bytes() == raw, "Private report differs")
        else:
            with path.open("xb") as f:
                f.write(raw)
        print("Private report", path.name)
    print(table(report, args.csv or "totals"), end="")


if __name__ == "__main__":
    main()
