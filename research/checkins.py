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
FEEL = ("comfortable", "tolerable", "too_windy")
COVER = ("open", "partial", "sheltered", "unknown")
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
    when = utc(row["recorded"])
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


def first_reports(exports):
    """Keep the first entry per camp and UTC hour, including reports without a match."""
    seen, first = {}, {}
    for export in exports:
        check(type(export["version"]) is int and export["version"] == 1 and isinstance(export["rows"], list))
        for row in export["rows"]:
            when = validate(row)
            check(seen.setdefault(row["id"], row) == row)
            key = row["camp"]["id"], when.replace(minute=0, second=0, microsecond=0)
            order = when, row["id"]
            if key not in first or order < first[key]:
                first[key] = order
    return len(seen), [seen[record_id] for _,record_id in first.values()]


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


def report(exports):
    total, rows = first_reports(exports)
    print(f"{total} unique check-ins. {len(rows)} first reports per camp and UTC hour.")
    print("Day covers 9 AM to 5 PM at camp. Counts describe these reports only.")
    for pin, title in ((False, "Listed camps"), (True, "Private pins")):
        group = [r for r in rows if (r["camp"]["precision"] == "pin") == pin]
        if group:
            print(f"\n{title} · First reports {len(group)}")
            print_table(*tally(group))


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
