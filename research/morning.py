"""Compare evening plans at two morning cutoffs. Keep all route IDs in memory."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
import subprocess

from beach_change import eligible
from checkins import hourly
from collect import require
from early_wind import active
from evaluate import distance
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, inputs, offset, stamp

DESIGN = "1042e84ae16856a2040550ec1bd9e299a9fb2a0ff6de9332db7ee4a07bcb4375"
CUTS = {"08:00": (8, 0), "10:30": (10, 30)}


def slots(file, site, date, setup, cell):
    grid = file["data"][site["id"]]
    require(cell == (grid["lat"], grid["lon"]), "Changed forecast cell")
    first = date + offset(site)
    issue = stamp(file["init"])
    start, remainder = divmod(first - issue, HOUR)
    require(not remainder and 0 <= start and start+120 <= file["hours"], "Outside forecast")
    result = {}
    for i in range(120):
        h = i % 24
        if (setup if i < 24 else 9) <= h < 17:
            j = start + i
            result[first+i*HOUR] = hourly(grid["speed"][j], grid["gust"][j], 5, 15)
    return result


def compare(row, origin, target, saved, current, date, now):
    require(stamp(saved["fetched"]) <= now and stamp(current["fetched"]) <= now
            and saved["init"] < current["init"], "No valid update")
    cells = tuple(tuple(map(float, c.split(","))) for c in row["cells"])
    require(len(cells) == 2 and cells[0] != cells[1], "Need two cells")
    pair = [(origin, 9, cells[0]), (target, 12, cells[1])]
    before, after = [[slots(file, site, date, setup, cell) for site, setup, cell in pair]
                     for file in (saved, current)]
    require(before[0].keys() == after[0].keys() and before[1].keys() == after[1].keys()
            and min(before[1]) >= now, "Different hours or setup passed")
    first = []
    for site in (origin, target):
        hour, part = divmod(now-offset(site)-date, HOUR)
        first.append(max(9, hour+bool(part)))
    require(row["first"] == first, "Wrong whole hour at one endpoint")

    def count(values, cutoff):
        return sum(value >= 80 for t, value in values.items() if t >= cutoff)

    full = count(before[0], min(before[0]))
    stay, move = (count(values, now) for values in before)
    latest_stay, latest_move = (count(values, now) for values in after)
    counts = [full, move, stay, latest_stay, latest_move]
    initial, remaining, updated = move-full, move-stay, latest_move-latest_stay
    require(row["counts"] == counts and row["elapsed"] == full-stay and
            row["change"] == dict(hour=12, initial=initial, remaining=remaining,
                                  updated=updated, revision=updated-remaining),
            "Different comfort counts or attribution")
    key = (cells, saved["init"], current["init"], now, min(before[0]), min(before[1]))
    return key, tuple(counts)


def effects(windows):
    changes = Counter()
    for full, move, stay, new_stay, new_move in windows.values():
        a, b, c = move-full, move-stay, new_move-new_stay
        require(b >= a, "Removing earlier hours at the start decreased the gain")
        changes["time_up" if b > a else "time_same"] += 1
        changes["wind_up" if c > b else "wind_down" if c < b else "wind_same"] += 1
        changes["opposite"] += b > a and c < b
        changes["cancel"] += b > a and c == a
        changes["time_cross"] += a < 5 <= b
        changes["wind_cross_up"] += b < 5 <= c
        changes["wind_cross_down"] += c < 5 <= b
    return {k:changes[k] for k in ("time_same","time_up","wind_down","wind_same","wind_up",
                                   "opposite","cancel","time_cross","wind_cross_up","wind_cross_down")}


def verify(source, rows):
    files = source["runs"]
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    require(len(pool) == 32 and {s["state"] for s in pool.values()} == {"BC","BCS"}, "Wrong roster")
    indexed = {(r["scope"],r["day"],r["origin"],r["hour"]):r for r in rows}
    require(len(indexed) == len(rows), "Duplicate opening")
    for label, (hour, minute) in CUTS.items():
        for scope in ("free","all"):
            counts, clocks, windows = Counter(), {}, {}
            routes, evenings = set(), set()
            for day in range(18,29):
                date = datetime(2026,12,day)+timedelta(days=1)
                for key, origin in pool.items():
                    row = indexed.pop((scope,day,key,hour))
                    at = date-4*HOUR+offset(origin)
                    now = date+timedelta(hours=hour, minutes=minute)+offset(origin)
                    saved, current = active(files,at), active(files,now)
                    require(stamp(row["at"]) == at and stamp(row["now"]) == now and
                            row["saved"] == (saved and saved["init"]) and
                            row["morning"] == (current and current["init"]), "Clock or issue mismatch")
                    status = "no_evening" if not saved else "no_morning" if not current else (
                        "same" if current["init"] == saved["init"] else "new")
                    clock = day, origin["state"]
                    require(clocks.setdefault(clock,status) == status, "Inconsistent availability")
                    kind = row["kind"]
                    require(kind in (("stay","watch","move") if saved else ("missing",)), "Invalid decision")
                    counts[kind] += 1
                    if kind != "move":
                        continue
                    target = pool[row["target"]]
                    routes.add((key, row["target"]))
                    evenings.add(day)
                    require(target != origin and distance((origin["lat"],origin["lon"]),
                            (target["lat"],target["lon"])) <= 100 and (scope == "all" or
                            target["fee_status"] in ("free_reported","free_verified")), "Wrong scope")
                    if status != "new":
                        require("change" not in row, "Computed a revision without an update")
                        counts[status] += 1
                    elif row["warning"]:
                        require("change" not in row, "Comparison despite warning")
                        counts["warning"] += 1
                    else:
                        identity, result = compare(row,origin,target,saved,current,date,now)
                        require(windows.setdefault(identity,result) == result,"Mismatched duplicate")
                        counts["checked"] += 1
                        # Post-replay diagnostic. A receipt just before the cutoff
                        # may leave too little time to rebuild and open the atlas.
                        counts["last_minute"] += now-stamp(current["fetched"]) < timedelta(minutes=1)
            require(len(clocks) == 22 and counts["move"] == sum(counts[k] for k in
                    ("no_morning","same","warning","checked")), "Missing openings")
            timing = Counter(clocks.values())
            yield dict(at=label, scope=scope, state_dates=len(clocks),
                       **{"dates_"+k:timing[k] for k in ("no_evening","no_morning","same","new")},
                       starts=11*len(pool), **{k:counts[k] for k in
                       ("missing","stay","watch","move","no_morning","same","warning","checked","last_minute")},
                       move_routes=len(routes), move_evenings=len(evenings),
                       windows=len(windows), **effects(windows))
    require(not indexed, "Unrecognized starts")


def run():
    require(digest((HERE/"morning_design.md").read_text(encoding="utf8").encode()) == DESIGN,
            "Changed replay design")
    source,_ = inputs()
    result = subprocess.run(["node","morning.js"],cwd=HERE,input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=90)
    return table(list(verify(source,json.loads(result.stdout))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text = run()
    if args.verify:
        require((HERE/"summary"/"morning.csv").read_text(encoding="utf8") == text, "Changed replay")
    print(text,end="")
