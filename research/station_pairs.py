"""Do two nearby stations supply contemporaneous reports when the layer updates?"""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3

from collect import require, stamp
from evaluate import distance
from outlook import digest
from paired_errors import table
import station_delay as prior
import station_screen as screen
import weekly

HERE = Path(__file__).resolve().parent
DESIGN = "35a0defc3506825de09be5326c7717d84fc22ac38455a36b396338ef3b33b50b"
MANIFEST = "47c366fd5c5a187104916c1a048b704eb115d15b924855a9b72c0dfa03e75d6b"
CLOCKS = "ca0c593f16eed4c7028743c979c0db62c3d91d43d503470c0dcafdd73c40373f"
START = datetime(2026, 12, 16)
END = datetime(2027, 1, 1, 0, 3, 41)
DAY = timedelta(days=1)
AGE = timedelta(hours=6)
TOLERANCE = timedelta(seconds=300)
RADII = (10, 25, 50)
SCREENS = ("near", "separate", "recent", "six_hours", "latest", "search", "latest_exact", "search_exact")
# Exploratory follow-up after observing the six-hour counts.
HOURS = (1, 2, 3, 6)


def fixed_routes(sites, xy):
    record = prior.study.road.wind.sw.original(prior.study.ROOT, prior.ORIGINAL)
    kept = [r for r in record["rows"] if r["group"] != "other"]
    routes = sorted({tuple(r["pair"].split("|")) for r in kept})
    windows = {(r["pair"], r["index"], tuple(r["dates"])) for r in kept}
    require((len(kept), len(windows), len(routes)) == (139, 86, 13), "Changed route sample")
    pins = {s["id"]: (s["lat"], s["lon"]) for s in sites}
    ranks = {p: sorted((distance(pins[p], v), k) for k, v in xy.items())
             for pair in routes for p in pair}
    for r in kept:
        for pin, old in zip(r["pair"].split("|"), r["catalog"]["nearest"], strict=True):
            km, key = ranks[pin][0]
            require(key == old["key"] and abs(km-old["km"]) < 1e-8, "Prior station assignment changed")
    return routes, ranks


def read_archive(db, panel, held):
    end = stamp(END)
    files = db.execute("""SELECT key,url,fetched_utc,sha256,info FROM raw
        WHERE key LIKE 'obs/%' AND fetched_utc<=? ORDER BY key""", (end,)).fetchall()
    runs = db.execute("""SELECT id,started_utc,finished_utc,outcome,report FROM collection_runs
        WHERE finished_utc<=? ORDER BY id""", (end,)).fetchall()
    require(digest(weekly.encode([files, runs])) == MANIFEST, "Changed receipts or checks")
    for key, _, _, sha, _ in files:
        screen.payload(db, key, sha)
    # Use the availability bit only. This fixed sample contains no revised timestamps.
    rows = db.execute("""SELECT station,valid_utc,source_key,fetched_utc,
        COALESCE(speed_kmh BETWEEN 0 AND 150,0) FROM observation JOIN raw ON key=source_key
        WHERE fetched_utc<=? ORDER BY station,valid_utc,source_key""", (end,)).fetchall()
    require(digest(weekly.encode(rows)) == CLOCKS, "Changed observation availability")
    index = defaultdict(list)
    previous = None
    for key, valid, source, fetched, usable in rows:
        expected = "IEM" if panel[key]["agency"] == "IEM" else key
        require(source.startswith("obs/"+expected+"/") and previous != (key, valid)
                and valid <= fetched, "Check source, revisions or time order")
        previous = key, valid
        if usable and key not in held:
            index[key].append((datetime.fromisoformat(valid), datetime.fromisoformat(fetched)))
    batches = []
    for number, start, end, state, text in runs:
        report = json.loads(text)
        require((report["run_id"], report["started_utc"], report["finished_utc"]) == (number, start, end)
                and state in {"incomplete", "held", "ok"} and start <= end
                and set(report["stations"]) == set(panel) and set(report["identity_holds"]) == set(held),
                "Invalid collection run")
        active = {k for k, v in report["stations"].items() if k not in held and v["status"] == "recent"}
        sources = {k.split("/")[1] for k, _, when, _, _ in files
                   if start <= when <= end and k.endswith("/"+start[:10])}
        batches.append((datetime.fromisoformat(start), datetime.fromisoformat(end), active, sources))
    return index, batches


def layer(index, batch, display):
    """Reconstruct both endpoint histories at the receipt cutoff of one check."""
    _, checked, active, _ = batch
    require(checked <= display, "Layer from the future")
    latest, histories = {}, {}
    for k, rows in index.items():
        # Rows are ordered by valid time. Later backfills must not move the earlier clock.
        available = (t for t, fetched in reversed(rows) if fetched <= checked)
        last = next(available, None)
        if last is None:
            continue
        latest[k] = last
        if k in active and checked-last <= DAY:
            times = [last]
            for t in available:
                if display-t > AGE:
                    break
                times.append(t)
            histories[k] = times
    return latest, histories


def youngest(left, right, at):
    """How far back must we look to include BOTH sides of the best clock match?"""
    return min((at-min(t, u) for t in left for u in right if abs(t-u) <= TOLERANCE),
               default=None)


def coverage(pair, stations, histories, groups, at, radius):
    ends = [stations[p] for p in pair]
    if None in ends or any(d > radius for d, _ in ends):
        return frozenset(), set()
    a, b = [k for _, k in ends]
    labels = {"near"}
    ids = frozenset((a, b))
    if groups[a] == groups[b]:
        return ids, labels
    labels.add("separate")
    left, right = histories[a], histories[b]
    oldest = min(left[0], right[0])
    if at-oldest >= DAY:
        return ids, labels
    labels.add("recent")
    if at-oldest > AGE:
        return ids, labels
    labels.add("six_hours")
    if abs(left[0]-right[0]) <= TOLERANCE:
        labels.add("latest")
    if left[0] == right[0]:
        labels.add("latest_exact")
    if set(left).intersection(right):
        labels.add("search_exact")
    if youngest(left, right, at) is not None:
        labels.add("search")
    return ids, labels


def advance(panel, held, sources, before, after):
    supplied = {k for k, s in panel.items() if k not in held and
                ("IEM" if s["agency"] == "IEM" else k) in sources}
    first = sum(k not in before and k in after for k in supplied)
    later = sum(k in before and k in after and after[k] > before[k] for k in supplied)
    return dict(files=len(sources), supplied=len(supplied), first=first,
                advanced=later, no_advance=len(supplied)-first-later)


def select(ranks, histories):
    return {pin: next(((d,k) for d,k in options if k in histories), None)
            for pin, options in ranks.items()}

def compare(routes, ranks, groups, layers, checked, day, radius, totals, ages):
    past, current = [select(ranks, histories) for histories in layers]
    row = dict(date_utc=day, radius_km=radius, routes=len(routes))
    row["changed"] = sum(any(past[p] != current[p] for p in trip) for trip in routes)
    latest = []
    for name, stations, histories in zip(("before", "after"), (past, current), layers, strict=True):
        scored = {trip: coverage(trip, stations, histories, groups, checked, radius) for trip in routes}
        if name == "after":
            for trip, (ids, flags) in scored.items():
                if "search" in flags:
                    a, b = sorted(ids)
                    age = youngest(histories[a], histories[b], checked)
                    require(timedelta(0) <= age <= AGE, "Outside six-hour interval")
                    ages[radius].append((day, trip, ids, age))
        latest.append({k for k, (_, flags) in scored.items() if "latest" in flags})
        for label in SCREENS:
            matches = [(trip, ids) for trip, (ids, flags) in scored.items() if label in flags]
            totals[radius, name, label].extend((day, trip, ids) for trip, ids in matches)
            if label in {"six_hours", "latest", "search"}:
                row[name+"_"+label] = len(matches)
                row[name+"_"+label+"_pairs"] = len({ids for _, ids in matches})
    row["gained"] = len(latest[1]-latest[0])
    row["lost"] = len(latest[0]-latest[1])
    return row


def summarize(totals):
    return [dict(radius_km=radius, layer=name, screen=label,
                 route_days=len(items), routes=len({trip for _, trip, _ in items}),
                 pair_days=len({(day, ids) for day, _, ids in items if len(ids) == 2}),
                 pairs=len({ids for _, _, ids in items if len(ids) == 2}))
            for (radius, name, label), items in totals.items()]


def followup(ages):
    rows = []
    for radius in RADII:
        for hours in HOURS:
            picked = [(d, r, ids) for d, r, ids, age in ages[radius] if age <= timedelta(hours=hours)]
            rows.append(dict(radius_km=radius, hours=hours, route_days=len(picked),
                             routes=len({r for _,r,_ in picked}),
                             pair_days=len({(d,ids) for d,_,ids in picked}),
                             pairs=len({ids for _,_,ids in picked})))
    return rows


def run(folder):
    require(digest((HERE/"station_pairs_design.md").read_text(encoding="utf8").encode()) == DESIGN,
            "Changed design")
    uri = (folder.parent/"archive"/"wind.sqlite3").as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        panel, held, receipts = screen.inputs(db)
        _, cells = screen.positions(db, panel, held, receipts)
        xy = {k: (panel[k]["lat"], panel[k]["lon"]) for k in cells}
        require(len(xy) == 33 and set(xy) == panel.keys()-held.keys(), "Changed geography")
        groups = screen.location_groups(xy, cells)
        index, batches = read_archive(db, panel, held)
    routes, ranks = fixed_routes(weekly.profile(folder)["sites"], xy)
    dates, cases, totals, ages = [], [], defaultdict(list), defaultdict(list)
    for offset in range((END-START).days+1):
        day = (START+DAY*offset).date()
        i = next((i for i, b in enumerate(batches) if b[0].date() == day), None)
        if i is None:
            dates.append(dict(date_utc=day))
            continue
        batch = batches[i]
        checked = batch[1]
        require(i > 0 and batches[i-1][1] <= batch[0], "Need a prior check")
        old, before = layer(index, batches[i-1], checked)
        new, after = layer(index, batch, checked)
        dates.append(dict(date_utc=day, checked_utc=stamp(checked), **advance(panel, held, batch[3], old, new),
                          layer_stations=len(after)))
        for radius in RADII:
            cases.append(compare(routes, ranks, groups, (before, after), checked, day, radius, totals, ages))
    return dict(downloads=dates, daily=cases, coverage=summarize(totals), age=followup(ages))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true", help="Write new aggregate tables only")
    args = parser.parse_args()
    for name, rows in run(weekly.history.ROOT).items():
        path = HERE/"summary"/("station_pairs_"+name+".csv")
        text = table(rows)
        if args.verify or args.save and path.exists():
            require(text == path.read_text(encoding="utf8"), "Changed "+name)
        elif args.save:
            with path.open("x", encoding="utf8", newline="") as handle:
                handle.write(text)
        if name == "coverage":
            print(text, end="")
