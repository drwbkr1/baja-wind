"""Check whether the hourly gust series can be exact rolling three-hour maxima."""
import argparse
from datetime import datetime, timedelta
from decimal import Decimal
import json
from math import isclose
import subprocess

from collect import require
from outlook import digest, HOURS
from paired_errors import table
from repeat_study import HERE, HOUR, SLOTS, gulf, inputs, offset, stamp
from sites import DATA
from stability import save

PLAN = "a9ea7af9cb9334df1fc78705cc98d3f36104c28e81488fe3157c6d49cfde3cfa"
CENTERS = range(4, 90)  # Both neighbors available within the first 90 hours.
MPH = Decimal("1.609344")


def contrast(values, h):
    """Compare as supplied, before mph conversion and whole-number rounding."""
    require(0 < h < len(values)-1, "Missing neighbor")
    triplet = values[h-1:h+2]
    require(all(type(v) in (int, float) and 0 <= v <= 500 for v in triplet), "Bad gust")
    a, b, c = map(lambda x: Decimal(str(x)), triplet)
    gap = b - max(a, c)
    return gap > 0, gap >= MPH


def overnight(values, local_init, received):
    """December only. The two states use different fixed offsets for this replay."""
    require(len(values) == HOURS and 6 <= received < 24, "Bad clock or horizon")
    current = (local_init + received*HOUR).hour
    # At 9 AM start looking ahead to the next 9 AM.
    end = received + ((9-current) % 24 or 24)
    start = max(received, end-16)
    night = values[start+1:end+1]
    require(all(type(v) in (int, float) and 0 <= v <= 500 for v in night), "Bad night")
    high = max(night)
    h = start+1+night.index(high)
    return h, len(night), night.count(high)


def measure(sites, run, browser):
    init = stamp(run["init"])
    received = (stamp(run["fetched"])-init)//HOUR
    grids, nights = {}, {}
    for site, (utc, mph, count, peak_count) in zip(sites, browser, strict=True):
        require(site["state"] in ("BC", "BCS"), "Unknown clock")
        g = run["data"][site["id"]]
        cell = g["lat"], g["lon"]
        gusts = g["gust"]
        require(grids.setdefault(cell, gusts) == gusts, "Grid conflict")
        h, n, top = overnight(gusts, init-offset(site), received)
        ms = (init+h*HOUR-datetime(1970, 1, 1)) // timedelta(milliseconds=1)
        require(utc == ms and isclose(mph*float(MPH), gusts[h], rel_tol=0, abs_tol=1e-9)
                and count == n and top == peak_count, "Atlas overnight shortcut disagrees")
        nights[cell, site["state"]] = (top > 1, *contrast(gusts, h))
    peaks, large, affected = 0, 0, set()
    for cell, values in grids.items():
        for h in CENTERS:
            strict, margin = contrast(values, h)
            if strict:
                affected.add(cell)
                peaks += 1
                large += margin
    ties, isolated, strong = map(sum, zip(*nights.values()))
    row = dict(points=len(grids), affected=len(affected), hours=len(grids)*len(CENTERS),
               peaks=peaks, margin=large, nights=len(nights), tied=ties,
               night_peaks=isolated, night_margin=strong)
    return row, set(grids), affected


def run():
    require(digest((HERE/"gust_design.md").read_text(encoding="utf8").encode()) == PLAN, "Check design")
    source, manifest = inputs()
    proc = subprocess.run(["node", "check_camp_hours.js", "--replay"], cwd=HERE, check=True,
                          input=json.dumps(source).encode(), stdout=subprocess.PIPE, timeout=90)
    rows, receipts, cells, affected = [], [], set(), set()
    for init, fc, browser in zip(SLOTS, source["runs"], json.loads(proc.stdout), strict=True):
        row = dict(init_utc=init.isoformat()+"Z", available=int(fc is not None))
        if fc is None:
            require(browser is None, "Unexpected run")
            receipts.append(None)
        else:
            result, points, hits = measure(source["sites"], fc, browser)
            row.update(result)
            cells.update(points)
            affected.update(hits)
            receipts.append(fc["fetched"])
        rows.append(row)
    total = dict(init_utc="all", available=sum(r["available"] for r in rows),
                 points=len(cells), affected=len(affected))
    for key in ("hours", "peaks", "margin", "nights", "tied", "night_peaks", "night_margin"):
        total[key] = sum(r.get(key, 0) for r in rows)
    return table([total, *rows]), dict(plan=PLAN, roster=gulf.NEW[0], files=manifest,
                                      receipts=receipts, rows=rows, total=total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    text, report = run()
    if args.verify:
        require((HERE/"summary"/"gust_timing.csv").read_text(encoding="utf8") == text, "Counts changed")
    if args.save:
        folder = DATA/"experiments"/"gust-timing-v1"
        folder.mkdir(exist_ok=True, parents=True)
        save(folder, report)
    print(text, end="")
