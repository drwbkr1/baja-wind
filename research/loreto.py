"""Compare frozen La Paz gap estimates against the Loreto reporting channels."""
import argparse
from collections import defaultdict
import csv
import io
from contextlib import closing
from datetime import datetime, timedelta
import json
from math import isclose
from pathlib import Path
import sqlite3
from statistics import mean, median
from urllib.parse import parse_qs, urlencode, urlsplit

import acquire
import airport_screen as air
import coastal_minutes as receipt
import collect
from collect import require
import contrast
from evaluate import distance, KMH
import reporting
import shared_cell as study
import stability
import station_screen as coast

ROOT = study.ROOT.parent / "loreto-v1"
DESIGN = "37d4442acc6dd5166c3ddd28cf2abf34629e8f1ff92db34aa1a97c957cf6eea0"
AIR, SYN, BAY = "MMLT", "LORETO", "BAHIADELORETO"
TARGETS = tuple(issue + timedelta(days=d, hours=h) for issue in study.TEST
                for d in range(7) for h in range(16, 24))


def source(fetch):
    require(contrast.text_hash(Path(__file__).with_name("loreto_design.md")) == DESIGN,
            "Loreto design changed")
    params = dict(station=AIR, data=["sknt", "drct", "gust", "metar"],
                  year1=2026, month1=11, day1=9, year2=2026, month2=11, day2=30, tz="Etc/UTC",
                  format="onlycomma", latlon="no", elev="no", missing="M", trace="T",
                  direct="no", report_type=3)
    url = acquire.IEM + "cgi-bin/request/asos.py?" + urlencode(params, doseq=True)
    path = ROOT / "routine.json.gz"
    if fetch and not path.exists():
        ROOT.mkdir(parents=True, exist_ok=True)
        receipt.capture(path, url)
    body, meta = receipt.unpack(path, url)
    require(meta["sha256"] == "37104a1f3963f5ca0b95e50fddb2a99ed375d1050a12fc42a38170b4bbfa1658",
            "Different MMLT snapshot")
    return body, meta


def history():
    old = study.checked_report(study.ROOT, "replay", reporting.PREVIOUS)
    require(contrast.text_hash(Path(__file__).with_name("shared_cell.py")) == old["code"]["shared_cell"],
            "Recheck the La Paz pairing")
    train = {datetime.fromisoformat(k): v for k, v in old["training"].items()}
    local = study.history(train)
    require(len(train) == 224 and json.loads(json.dumps(local)) == old["local"], "Prior fit changed")
    test = {datetime.fromisoformat(k): row for k, row in old["test"].items()}
    predictions = {t: dict(shared=0., constant=local["constant"], hour=local["hour"][t.hour]) for t in TARGETS}
    require(all(p == {k: test[t]["gap"][k] for k in p} for t, p in predictions.items()),
            "Prior estimates changed")
    return old, test, predictions


def confirm_points(panel, cells, old):
    # Recheck the original pilot manifest, files and query parameters before using the other entries.
    xy = {k: (panel[k]["lat"], panel[k]["lon"]) for k in (study.A, study.B, SYN, BAY, AIR)}
    require(cells[SYN] == cells[BAY] == cells[AIR] != cells[study.A] == cells[study.B],
            "Changed comparison groups")
    _, files = study.forecasts(xy, cells[study.A])
    require(files == old["issues"], "Pilot provenance differs")
    names = acquire.PILOT + acquire.AIRPORTS
    for item in files:
        params = parse_qs(urlsplit(item["url"]).query)
        run = datetime.fromisoformat(params["run"][0])
        if run not in study.TEST:
            continue
        coords = [list(map(float, params[k][0].split(","))) for k in ("latitude", "longitude")]
        points = json.loads((study.model.PILOT/item["file"]).read_bytes())
        channels = {}
        for k in (SYN, BAY, AIR):
            i = names.index(k)
            require(tuple(dim[i] for dim in coords) == xy[k] and points[i]["location_id"] == i,
                    "Forecast request order")
            channels[k] = points[i]
        for k in (SYN, BAY):
            require(len(list(study.common_weather(run, cells[AIR], (channels[AIR], channels[k])))) == 56,
                    "Missing model targets")
    return {a+"-"+b: distance(xy[a], xy[b]) for a, b in
            ((AIR, SYN), (AIR, BAY), (SYN, BAY), (study.A, AIR))}


def station(db, site, panel, receipts, altitude):
    grouped = defaultdict(list)
    for key, url, stamp, sha in receipts:
        if not key.startswith("obs/" + site + "/"):
            continue
        require(url.startswith(acquire.SIVEA) and parse_qs(urlsplit(url).query)["nombre_estacion"] ==
                [panel[site]["name"]], "Station URL mismatch")
        body = coast.payload(db, key, sha)
        header = next(csv.reader([body.decode("utf-8-sig").splitlines()[7]]))
        require(header[0] == "Altitud" and float(header[1]) == altitude, "Station elevation drift")
        for _, utc, v, d, g in collect.parse_sivea(body, site, panel[site]):
            t = datetime.fromisoformat(utc)
            if reporting.START <= t < reporting.END:
                grouped[t.replace(second=0)].append((t, datetime.fromisoformat(stamp), v, d, g))
    result = {}
    for minute, records in grouped.items():
        if not air.usable([r[:3] for r in records]):
            continue
        stamp = max(r[1] for r in records)
        values = {r for r in records if r[1] == stamp}
        require(len(values) == 1, "Conflicting direction or gust")
        t, _, v, d, g = values.pop()
        result[minute] = dict(valid=t.isoformat(), receipt=stamp.isoformat(), speed=v, direction=d, gust=g)
    return result


def inputs(body, old):
    uri = (collect.HOME / "wind.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        panel, held, past = coast.inputs(db)
        require(sorted(held) == old["holds"], "Review changed holds")
        heights, cells = coast.positions(db, panel, held, past)
        heights.update(air.catalog(db, panel, past))
        catalog = json.loads(coast.payload(db, "panel", next(h for k, _, _, h in past if k == "panel")))
        types = {row["estacion_m"].strip(): row["tipoestacion"] for row in catalog
                 if row["estacion_m"].strip() in (SYN, BAY, study.B)}
        require(types == {SYN: "ESMA", BAY: "EMA", study.B: "ESMA"} and
                [heights[k] for k in (SYN, BAY, AIR)] == [11, -25, 15], "Catalog revision")
        airport, files = air.read_airports(db)
        require([list(r) for r in past + files] == old["receipts"], "Receipt history changed")
        stations = {k: station(db, k, panel, past, heights[k]) for k in (SYN, BAY)}
    distances = confirm_points(panel, cells, old)
    previous = defaultdict(set)
    for t, v, d, g in airport[AIR]:
        if reporting.START <= t < reporting.END:
            previous[t].add((v, d, g))
    codes, loss, counts = reporting.audit(body, previous, AIR)
    require(not loss and len(codes) == counts["original"], "Check unmatched airport codes before scoring")
    delayed = set()
    for row in csv.DictReader(io.StringIO(body.decode("utf-8-sig"))):
        fields = row["metar"].split()
        if fields[fields.index(AIR)+2] == "RTD":
            delayed.add(datetime.fromisoformat(row["valid"]))
    counts["delayed"] = len(delayed)
    return air.index_reports(airport[AIR]), stations, codes, delayed, counts, distances, cells[AIR]


def match(index, stations, codes, delayed):
    out, used_air, used_mark = {}, set(), set()
    for t in TARGETS:
        offset, speed, status = air.closest(index.get(t), 20)
        row = out[t] = dict(status=status)
        if offset is None:
            continue
        u = t + timedelta(minutes=offset)
        m = t + timedelta(minutes=air.scheduled(offset, False))
        require(u in codes and speed == codes[u]*1.852 and abs(m-u) <= timedelta(minutes=5)
                and u not in used_air and m not in used_mark, "Unverified, reused or unmatched airport time")
        used_air.add(u)
        used_mark.add(m)
        row.update(airport=u.isoformat(), mark=m.isoformat(), minutes=abs(m-u).seconds//60,
                   knots=codes[u], delayed=u in delayed, syn=stations[SYN].get(m), bay=stations[BAY].get(m))
    return out


def subset(rows, clock):
    require(clock in ("scheduled", "exact", "no_halfway", "no_delay"), "Unknown clock")
    return {t: r for t, r in rows.items() if r["status"] == "matched"
            and (clock != "exact" or r["minutes"] == 0)
            and (clock != "no_halfway" or r["minutes"] < 5)
            and (clock != "no_delay" or not r["delayed"])}


def triplet(r, key):
    return tuple(r[key][k] for k in ("speed", "direction", "gust"))


def quality(rows):
    fields = {}
    for key in ("syn", "bay"):
        samples = [triplet(row, key) for row in rows.values() if row[key]]
        speed = [s for s, d, g in samples]
        fields[key+"_n"] = len(samples)
        fields[key+"_distinct"] = len(set(speed))
        fields[key+"_zeros"] = speed.count(0)
        fields[key+"_step_036"] = sum(isclose(v/.36, round(v/.36), abs_tol=1e-8) for v in speed)
        fields[key+"_gusts"] = sum(g is not None for _, _, g in samples)
        fields[key+"_gust_below"] = sum(g is not None and g < s for s, d, g in samples)
    both = [r for r in rows.values() if r["syn"] and r["bay"]]
    complete = [r for r in both if None not in triplet(r, "syn") + triplet(r, "bay")]
    return dict(airport=len(rows), calm=sum(r["knots"] == 0 for r in rows.values()),
                delayed=sum(r["delayed"] for r in rows.values()), **fields, triples=len(both),
                all_fields=len(complete), identical=sum(triplet(r, "syn") == triplet(r, "bay") for r in complete))


CLOCKS = ("scheduled", "exact", "no_halfway", "no_delay")
METHODS = ("shared", "constant", "hour")
TABLES = ("coverage", "gaps", "errors", "check")


def station_check(stations, rows):
    """Post hoc check of the station contrast without selecting on airport availability."""
    syn, bay = stations[SYN], stations[BAY]
    marks = {datetime.fromisoformat(r["mark"]): r["knots"]*1.852
             for r in rows.values() if r.get("syn") and r.get("bay")}
    common = syn.keys() & bay.keys()
    require(marks.keys() <= common, "Unmatched station mark")
    result = []
    for label, times in (("triples", sorted(marks)), ("all_minutes", sorted(common))):
        pairs = [(syn[t], bay[t]) for t in times]
        deltas = [(b["speed"]-s["speed"])/KMH for s, b in pairs]
        seconds = [abs((datetime.fromisoformat(s["valid"])-datetime.fromisoformat(b["valid"])).total_seconds())
                   for s, b in pairs]
        gusts = [(s["gust"], b["speed"]) for s, b in pairs if s["gust"] is not None]
        between = sum(min(syn[t]["speed"], bay[t]["speed"]) < v < max(syn[t]["speed"], bay[t]["speed"])
                      for t, v in marks.items()) if label == "triples" else ""
        result.append(dict(sample=label, n=len(times), bay_higher=sum(d > 0 for d in deltas),
                           bay_lower=sum(d < 0 for d in deltas), ties=deltas.count(0),
                           mean_mph=round(mean(deltas), 5) if pairs else "",
                           median_mph=round(median(deltas), 5) if pairs else "",
                           syn_gusts=len(gusts), bay_above_syn_gust=sum(b > g for g, b in gusts),
                           airport_between=between if times else "", same_second=seconds.count(0),
                           min_seconds=min(seconds, default=""), max_seconds=max(seconds, default="")))
    return result


def airport_gap(knots, other):
    lo, hi = reporting.airport_range(knots, "code")
    return reporting.Gap(knots*reporting.KNOT-other, lo-other, hi-other)


def paired(rows, test, clock):
    def compare(r, key):
        b = r[key]["speed"]/KMH
        return airport_gap(r["knots"], b), reporting.split(r["knots"]*reporting.KNOT, b)

    syn = {t: compare(r, "syn") for t, r in rows.items() if r["syn"]}
    triples = {t: rows[t] for t in syn if rows[t]["bay"]}
    smn = {}
    for t, row in triples.items():
        a, b = (row[k]["speed"]/KMH for k in ("bay", "syn"))
        smn[t] = reporting.Gap(a-b, a-b, a-b), reporting.split(a, b)
    # La Paz has no delayed flags in the pinned METAR text. Keep the original clock membership.
    paz = {}
    for t in syn:
        r = test[t]["report"]
        if r["reason"] != "matched" or (clock == "exact" and r["minutes"] != 0):
            continue
        if clock == "no_halfway" and r["minutes"] == 5:
            continue
        knots = round(r["a"]/reporting.KNOT)
        require(isclose(r["a"], knots*reporting.KNOT, abs_tol=1e-12), "Expected whole knots")
        paz[t] = airport_gap(knots, r["b"]), reporting.split(r["a"], r["b"])
    return dict(loreto=syn, triple_esma={t: syn[t] for t in triples},
                triple_ema={t: compare(r, "bay") for t, r in triples.items()}, ema_minus_esma=smn,
                common_loreto={t: syn[t] for t in paz}, common_paz=paz)


def windows(samples, predictions, dates):
    result = []
    for issue in dates:
        for first in (0, 3):
            days, hours = [], []
            for d in range(first, first+3):
                times = [issue + timedelta(days=d, hours=h) for h in range(16, 24)]
                hours.extend(times)
                values = [samples[t][0] for t in times if t in samples]
                if len(values) >= 6:
                    days.append(reporting.average(values))
            if len(days) == 3:
                p = {k: mean(predictions[t][k] for t in hours) for k in METHODS}
                result.append((reporting.average(days), None, p))
    return result


def levels(cases, hourly):
    actual = [g.center for g, _, _ in cases]
    signs = list(map(study.signed, actual))
    return dict(n=len(cases), positive=signs.count(1), negative=signs.count(-1), ties=signs.count(0),
                plus_2=sum(x >= 2 for x in actual), minus_2=sum(x <= -2 for x in actual),
                split_9=sum(bool(flag) for _, flag, _ in cases) if hourly else "",
                signed=round(mean(actual), 5) if actual else "",
                absolute=round(mean(map(abs, actual)), 5) if actual else "")


def score(cases, method):
    metrics = reporting.comparison(cases, method, "shared")
    signs = [study.signed(p[method])*study.signed(g.center) for g, _, p in cases]
    return dict(**metrics, bias=round(mean(p[method]-g.center for g, _, p in cases), 6) if cases else "",
                right=signs.count(1), reversed=signs.count(-1), either_tied=signs.count(0))


def summarize(rows, test, predictions):
    coverage, gaps, errors = [], [], []
    for clock in CLOCKS:
        selected = subset(rows, clock)
        panels = paired(selected, test, clock)
        blocks = [study.TEST] + ([(d,) for d in study.TEST] if clock == "scheduled" else [])
        for dates in blocks:
            target = [t for t in TARGETS if any(d <= t < d + timedelta(days=7) for d in dates)]
            meta = dict(clock=clock, issue="all" if len(dates) > 1 else dates[0].date().isoformat())
            coverage.append(dict(**meta, targets=len(target), **quality({t: selected[t] for t in target if t in selected})))
            for name, samples in panels.items():
                hours = [(*samples[t], predictions[t]) for t in target if t in samples]
                for duration, cases in ((1, hours), (24, windows(samples, predictions, dates))):
                    key = dict(**meta, pair=name, targets=duration)
                    gaps.append(dict(**key, **levels(cases, duration == 1)))
                    if name != "ema_minus_esma":
                        errors.extend(dict(**key, n=len(cases), **score(cases, k)) for k in METHODS)
    return dict(coverage=coverage, gaps=gaps, errors=errors)


def run(fetch=False):
    body, meta = source(fetch)
    old, test, predictions = history()
    index, stations, codes, delayed, audit, distances, cell = inputs(body, old)
    rows = match(index, stations, codes, delayed)
    code = {k: contrast.text_hash(Path(__file__).with_name(k + ".py")) for k in
            ("loreto", "reporting", "shared_cell", "station_screen", "airport_screen", "collect", "evaluate",
             "coastal_minutes", "contrast", "stability")}
    return dict(design=DESIGN, previous=reporting.PREVIOUS, code=code, receipt=meta, audit=audit,
                distances=distances, cell=cell, records={t.isoformat(): r for t, r in rows.items()},
                check=station_check(stations, rows), **summarize(rows, test, predictions))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Acquire missing MMLT receipt only")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--save", action="store_true", help="Save the private comparison")
    action.add_argument("--verify", action="store_true", help="Check the public tables")
    action.add_argument("--csv", choices=TABLES)
    args = parser.parse_args()
    report = run(args.fetch)
    if args.csv:
        print(contrast.table(report[args.csv]), end="")
        return
    if args.save:
        print("Private report", stability.save(ROOT, report).name)
    print(report["audit"])
    for key in TABLES:
        if args.verify:
            path = Path(__file__).with_name("summary") / ("loreto_" + key + ".csv")
            require(path.read_text(encoding="utf-8") == contrast.table(report[key]), "Changed " + key)
        print(key, len(report[key]), "rows")
    print(contrast.table([r for r in report["gaps"] if r["clock"] == "scheduled" and r["issue"] == "all"]), end="")


if __name__ == "__main__":
    main()
