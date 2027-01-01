"""Summarize private Wind check-in exports offline. Print aggregate counts only."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from math import isclose
from pathlib import Path
import re
import sys

HOUR = timedelta(hours=1)
KMH = {"mph":1.609344, "km/h":1, "m/s":3.6, "kn":1.852}
SECONDS = (0, 60, 120, 300, 600, 900, 1800)
FEEL = ("comfortable", "tolerable", "too_windy")
COVER = ("open", "partial", "sheltered", "unknown")
REASONS = {"planned": "Planned", "free": "Had time", "calm": "Felt calm",
           "windy": "Felt windy", "forecast": "Forecast"}
GAPS = ("missing", "invalid", "late", "clock", "old", "expired", "failed", "conflict", "superseded")


def check(ok):
    if not ok:
        raise ValueError("Invalid check-in")


def utc(text):
    check(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{3})?Z", text))
    return datetime.fromisoformat(text[:-1]).replace(tzinfo=timezone.utc)


def hourly(speed, gust, wind_limit, gust_limit):
    """Independent copy of the v1 hourly scale. Inputs in km/h, limits in mph."""
    speed_loss = max(0, speed / 1.609344 - wind_limit) * 5
    gust_loss = max(0, gust / 1.609344 - gust_limit)
    return 100 - min(75, speed_loss) - min(25, gust_loss)


def validate_meter(m, recorded):
    check(isinstance(m, dict) and set(m)=={"version","observed","unit","speed","seconds",
                                            "peak","fromDeg","heightM","instrument"})
    check(type(m["version"]) is int and m["version"]==1 and utc(m["observed"])<=recorded)
    check(m["unit"] in KMH)
    top = 500/KMH[m["unit"]]
    def number(v):
        return type(v) in (float, int)
    check(number(m["speed"]) and 0<=m["speed"]<=top)
    period = m["seconds"]
    check(period is None or (type(period) is int and period in SECONDS))
    if m["peak"] is not None:
        check(period and number(m["peak"]) and m["speed"]<=m["peak"]<=top)
    if m["heightM"] is not None:
        check(number(m["heightM"]) and 0<m["heightM"]<=100)
    if m["fromDeg"] is not None:
        check(number(m["fromDeg"]) and 0<=m["fromDeg"]<=360)
    name = m["instrument"]
    check(isinstance(name,str) and name.strip()==name and len(name.encode("utf-16-le"))<=80)


def meter_mph(m):
    """Convert a validated average or spot reading, preserving the original export."""
    return m["speed"]*KMH[m["unit"]]/KMH["mph"]


def meter_timing(row):
    """Clock support only. No adjustment for sensor height, sampling or terrain."""
    m = row.get("meter")
    if m is None:
        return None
    if m["seconds"] is None:
        return "unknown"
    if not m["seconds"]:
        return "instant"
    hour = utc(row["recorded"]).replace(minute=0,second=0,microsecond=0)
    if utc(m["observed"])-timedelta(seconds=m["seconds"])<hour:
        return "cross_hour"
    return "within_hour" if row["wind"] is not None else "unmatched"


def validate(row):
    check(type(row["scoreVersion"]) is int and row["scoreVersion"] == 1)
    check(re.fullmatch(r"[a-f0-9]{32}", row["id"]))
    site = row["camp"]
    check(all(isinstance(site[k], str) and site[k] for k in ("name", "id")))
    check(site["state"] in ("BC", "BCS") and site["precision"] in ("site", "area", "pin"))
    if site["precision"] == "pin":
        check(re.fullmatch(r"spot-[a-f0-9]{64}", site["id"]) and
              set(site) == {"id","name","state","precision"} and site["name"].strip() and
              len(site["name"].encode("utf-16-le")) <= 180)
    else:
        check(not site["id"].startswith("spot-"))
    check(row["feel"] in FEEL and row["shelter"] in COVER)
    if "reason" in row:
        check(isinstance(row["reason"], str) and row["reason"] in REASONS)
    when = utc(row["recorded"])
    if "meter" in row:
        validate_meter(row["meter"],when)
    if "meterExposure" in row:
        check("meter" in row and row["meterExposure"] in ("open","partial","sheltered"))
    start = when.replace(minute=0, second=0, microsecond=0)
    # Both Baja clocks use whole-hour offsets. Keep the offset captured at the time.
    check(row["offset"] in ("GMT-7", "GMT-8") and
          (site["state"] != "BCS" or row["offset"] == "GMT-7"))
    check(type(row["localHour"]) is int and row["localHour"] == (when.hour + int(row["offset"][3:])) % 24)
    p = row["prefs"]
    for name, values in (("wind", range(2, 13)), ("gust", range(10, 31)), ("daytime", range(50, 91, 5))):
        check(type(p[name]) is int and p[name] in values)
    f = row["wind"]
    if f is None:
        check(row["match"] in GAPS)
        return when
    check(row["match"] in ("active", "previous"))
    init, receipt = utc(f["init"]), utc(f["fetched"])
    check(init.hour in (0, 12) and init == init.replace(minute=0, second=0, microsecond=0))
    check(utc(f["target"]) == start and init+6*HOUR <= receipt < start < init+24*HOUR)
    check(row["match"] != "previous" or start >= init+18*HOUR)
    for key, lo, hi in (("cellLat", -90, 90), ("cellLon", -180, 180), ("speedKmh", 0, 500),
                        ("gustKmh", 0, 500), ("fromDeg", 0, 360), ("score", 0, 100)):
        check(type(f[key]) in (int, float) and lo <= f[key] <= hi)
    estimate = hourly(f["speedKmh"], f["gustKmh"], p["wind"], p["gust"])
    check(isclose(f["score"], estimate, rel_tol=0, abs_tol=1e-10))
    return when


def unique_reports(exports):
    seen = {}
    for export in exports:
        check(type(export["version"]) is int and export["version"] == 1 and isinstance(export["rows"], list))
        for row in export["rows"]:
            validate(row)
            check(seen.setdefault(row["id"], row) == row)
    return list(seen.values())


def first_by_hour(rows, meters=False):
    """Start anew for meter entries, including those without a matching forecast."""
    first = {}
    for row in rows:
        if meters and "meter" not in row:
            continue
        saved = utc(row["recorded"])
        when = utc(row["meter"]["observed"]) if meters else saved
        key = row["camp"]["id"], when.replace(minute=0,second=0,microsecond=0)
        order = when, saved, row["id"]
        if key not in first or order < first[key][0]:
            first[key] = (order,row)
    return [row for _,row in first.values()]


def first_reports(exports):
    """Keep the first impression per camp and UTC hour, including reports without a match."""
    rows = unique_reports(exports)
    return len(rows), first_by_hour(rows)


def tally(rows):
    counts, matches = Counter(), Counter()
    for r in rows:
        period = "day" if 9 <= r["localHour"] < 17 else "other"
        band = "unmatched" if r["wind"] is None else "80+" if r["wind"]["score"] >= 80 else "below 80"
        counts[period, band, r["feel"]] += 1
        matches[r["match"]] += 1
    return counts, matches


def summarize(exports):
    total, rows = first_reports(exports)
    return total, *tally(rows)


def print_reasons(rows):
    print("Why now?          Total  Comfortable  Tolerable  Too windy  No forecast")
    for key, label in [*REASONS.items(), (None, "Unspecified")]:
        group = [r for r in rows if r.get("reason") == key]
        if group:
            a, b, c = (sum(r["feel"] == feel for r in group) for feel in FEEL)
            gaps = sum(r["wind"] is None for r in group)
            print(f"{label:<16}{len(group):>7}{a:>13}{b:>11}{c:>11}{gaps:>13}")
    print("No forecast is a subset of total. Missed opportunities are unknown.")


def meter_context(readings):
    """Count sensor exposure separately from personal shelter. Missing stays unknown."""
    counts = Counter()
    for row in readings:
        exposure = row.get("meterExposure","unknown")
        known = exposure!="unknown" and row["shelter"]!="unknown"
        counts[exposure,"total"] += 1
        counts[exposure,"matched"] += meter_timing(row)=="within_hour"
        counts[exposure,"both"] += known
        counts[exposure,"different"] += known and exposure!=row["shelter"]
    return counts


def print_meter_context(readings):
    counts = meter_context(readings)
    print("At meter        Total  Within hour  Both known  Different")
    for key in COVER:
        if counts[key,"total"]:
            print(f'{key.capitalize():<16}{counts[key,"total"]:>5}{counts[key,"matched"]:>13}'
                  f'{counts[key,"both"]:>12}{counts[key,"different"]:>11}')
    print("Within hour requires a matched forecast and a contained average.")
    print("Both known and Different compare your shelter and the meter's across all readings.")


def report(exports):
    unique = unique_reports(exports)
    rows = first_by_hour(unique)
    meters = first_by_hour(unique, meters=True)
    print(f"{len(unique)} unique check-ins. {len(rows)} first reports per camp and UTC hour.")
    print("Day covers 9 AM to 5 PM at camp. Counts describe these reports only.")
    for pin, title in ((False, "Listed camps"), (True, "Private pins")):
        group = [r for r in rows if (r["camp"]["precision"] == "pin") == pin]
        if group:
            print(f"\n{title} · First reports {len(group)}")
            print_table(*tally(group))
            print_reasons(group)
        readings = [r for r in meters if (r["camp"]["precision"]=="pin")==pin]
        if readings:
            timing = Counter(meter_timing(r) for r in readings)
            print(f"First meter readings per location and observed UTC hour · {len(readings)}")
            print("Within forecast hour",timing["within_hour"],"· No forecast",timing["unmatched"],
                  "· Outside check-in hour",timing["cross_hour"])
            print("Instant",timing["instant"],"· Unknown period",timing["unknown"])
            print("Clock coverage alone cannot establish sensor comparability.")
            print_meter_context(readings)
            print_reasons(readings)


def print_table(counts, matches):
    print("Period   Hourly score  Comfortable  Tolerable  Too windy")
    for period in ("day", "other"):
        for band in ("80+", "below 80", "unmatched"):
            a, b, c = (counts[period, band, feel] for feel in FEEL)
            print(f"{period:<9}{band:<14}{a:>11}{b:>11}{c:>11}")
    print("Forecast matches and gaps", dict(sorted(matches.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        report(json.loads(p.read_bytes()) for p in args.exports)
    except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        sys.exit("Cannot summarize. Check the files, record IDs, clocks, units and scores.")
