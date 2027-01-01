"""Availability of station references near camp pins. No camp measurements or outcomes."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import timedelta
from itertools import combinations
from pathlib import Path
import sqlite3

from collect import require, stamp
from evaluate import distance
from outlook import digest
from paired_errors import table
import station_context as atlas
import station_pairs as prior
import station_screen as screen
import weekly

HERE = Path(__file__).resolve().parent
DESIGN = "45a0b96174cb43ca042cec8acf26e12fa2c0b1b9237891c130ede451ac4e0e0a"
FLAGS = ("inland", "island", "offshore", "water_edge", "elevation", "mismatch")
METRICS = ("nearest_ok", "any_ok", "added", "aligned")


def frames(db, panel, held):
    """Replay the first check on each date and verify the timestamps against the map reader."""
    index, batches = prior.read_archive(db, panel, held)
    with (HERE/"summary"/"station_pairs_downloads.csv").open(encoding="utf8") as f:
        days = list(csv.DictReader(f))
    require(len(days) == (prior.END-prior.START).days+1, "Changed check calendar")
    checks = []
    for offset, row in enumerate(days):
        day = (prior.START+offset*prior.DAY).date()
        batch = next((b for b in batches if b[0].date() == day), None)
        require(row["date_utc"] == str(day) and
                row["checked_utc"] == (stamp(batch[1]) if batch else ""), "Changed first check")
        if batch is None:
            continue
        checked = batch[1]
        _, history = prior.layer(index, batch, checked)
        require(len(history) == int(row["layer_stations"]), "Changed station count")
        readings = {}
        for key in batch[2]-{"STA_ROSALIA_SEM"}:
            reading = atlas.last_speed(db, key, panel[key], checked)
            if reading:
                readings[key] = reading["report_utc"]
        reports = {k:v[0] for k,v in history.items() if k != "STA_ROSALIA_SEM"}
        require(readings == {k:stamp(t)+"Z" for k,t in reports.items()}, "Layer disagreement")
        checks.append({k:checked-t for k,t in reports.items()})
    require(len(checks) == 14, "Changed day count")
    return checks


def opportunity(ranks, ages, flags, groups, radius, limit):
    """Compare choosing the first pin with searching every mapped station in range."""
    require(all(a >= timedelta(0) for a in ages.values()), "Future report")
    near = [k for d,k in ranks if d <= radius and k in ages]
    valid = [k for k in near if ages[k] < prior.DAY and ages[k] <= limit]
    ok = [k for k in valid if flags[k] == ["pass"]]
    first = near[0] if near else None
    extra = bool(ok) and first not in ok
    same = extra and any(groups[k] == groups[first] for k in ok)
    separate = [(a,b) for a,b in combinations(ok,2) if groups[a] != groups[b]]
    return dict(mapped=bool(near), nearest_age=first in valid, nearest_ok=first in ok,
                any_ok=bool(ok), added=extra, same_group=same, other_group=extra and not same,
                two_ids=len(ok) >= 2, two_groups=bool(separate),
                aligned=any(abs(ages[a]-ages[b]) <= prior.TOLERANCE for a,b in separate))


def persistence(counts, days):
    return dict(ever=sum(n > 0 for n in counts), half=sum(2*n >= days for n in counts),
                every=sum(n == days for n in counts))


def card_counts(ranks, layers, flags, groups):
    """Post-design UI replay. One card can fill gaps on both clocks at once."""
    counts = Counter()
    pins = []
    for ordered in ranks:
        shown = 0
        for ages in layers:
            short = opportunity(ordered,ages,flags,groups,50,prior.AGE)["added"]
            long = opportunity(ordered,ages,flags,groups,50,prior.DAY)["added"]
            counts.update(dict(both=short and long, six_only=short and not long,
                               day_only=long and not short, shown=short or long))
            shown += short or long
        pins.append(shown)
    return {**counts, **persistence(pins,len(layers))}


def summarize(ranks, checks, flags, groups, name):
    rows, coverage, pins, cards = [], [], [], []
    base = dict(sample=name, camps=len(ranks), checks=len(checks), cases=len(ranks)*len(checks))
    for hours in (0,6,18):
        aged = [{k:dt+timedelta(hours=hours) for k,dt in layer.items()} for layer in checks]
        cards.append(dict(**base,elapsed_h=hours,**card_counts(ranks,aged,flags,groups)))
        totals = Counter()
        for ordered in ranks:
            for ages in aged:
                km, key = next((d,k) for d,k in ordered if k in ages)
                totals.update(dict(within_10=km<=10, within_25=km<=25, within_50=km<=50,
                                   six_hours=ages[key]<=prior.AGE, archived=ages[key]>=prior.DAY,
                                   unflagged=flags[key]==["pass"]))
                totals.update(flags[key])
        rows.append(dict(**base, elapsed_h=hours,
                         **{k:totals[k] for k in ("within_10","within_25","within_50",
                                                  "six_hours","archived","unflagged",*FLAGS)}))
        for radius in prior.RADII:
            for clock,limit in (("under_24",prior.DAY),("through_6",prior.AGE)):
                by_pin = []
                for ordered in ranks:
                    counts = Counter()
                    for ages in aged:
                        counts.update(opportunity(ordered, ages, flags, groups, radius, limit))
                    by_pin.append(counts)
                spec = dict(**base, elapsed_h=hours, radius_km=radius, clock=clock)
                coverage.append(dict(**spec, **{k:sum(c[k] for c in by_pin) for k in by_pin[0]}))
                for k in METRICS:
                    pins.append(dict(**spec, metric=k,
                                     **persistence([c[k] for c in by_pin],len(checks))))
    return dict(nearest=rows, coverage=coverage, pins=pins, cards=cards)

def run(folder):
    require(digest((HERE/"camp_stations_design.md").read_text(encoding="utf8").encode()) == DESIGN,
            "Changed design")
    roster = weekly.profile(folder)["sites"]
    eligible = [s for s in roster if weekly.rules.eligible(s)]
    require((len(roster),len(eligible)) == (62,32), "Changed sample")
    with closing(sqlite3.connect((folder.parent/"archive"/"wind.sqlite3").as_uri()+"?mode=ro",
                                 uri=True)) as db:
        db.execute("BEGIN")
        panel, held, receipts = screen.inputs(db)
        _, cells = screen.positions(db, panel, held, receipts)
        flags = atlas.coastal_notes(panel)
        require(set(cells) == set(flags) == panel.keys()-held.keys(), "Changed geography")
        del cells["STA_ROSALIA_SEM"]
        xy = {k:(panel[k]["lat"],panel[k]["lon"]) for k in cells}
        groups = screen.location_groups(xy,cells)
        checks = frames(db, panel, held)
    result = {}
    for name,sample in (("all",roster),("starts",eligible)):
        ranks = [sorted((distance((s["lat"],s["lon"]),v),k) for k,v in xy.items()) for s in sample]
        for part,rows in summarize(ranks,checks,flags,groups,name).items():
            result.setdefault(part,[]).extend(rows)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--save",action="store_true",help="Write new aggregate tables only")
    args = parser.parse_args()
    for name,rows in run(weekly.history.ROOT).items():
        path = HERE/"summary"/("camp_stations_"+name+".csv")
        text = table(rows)
        if args.verify or args.save and path.exists():
            require(text == path.read_text(encoding="utf8"),"Changed "+name)
        elif args.save:
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(text)
        if name == "nearest":
            print(text,end="")
