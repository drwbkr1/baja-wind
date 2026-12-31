"""December meter timing coverage, using archived reports strictly before winter enrollment."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform
import sqlite3
import subprocess

import airport_turns as pilot
import collect
from collect import require, stamp
from exposure_sources import sha
from paired_errors import table
from prospective import digest
from stability import save
import station_screen as screen

HERE = Path(__file__).resolve().parent
ROOT = pilot.ROOT.parent / "meter-networks-v1"
DESIGN = "fc77f016cbea753590b4581f70ca1777b1a9123d7bf0766e9ca05f0bb0da1f45"
RECEIPTS = "e3d53701155e4dc87d1f975c09fd6ca8bb52ebfc1cc95caf5b4ac6e8202b2147"
CUTOFF = datetime(2026, 12, 21)
START = datetime(2026, 12, 1)
PRESET = {"SMN": 40, "SEMAR": 45, "IEM": 45}
MARKS = (40, 45)
REASONS = ("matched", "outside", "equidistant", "ambiguous", "missing_speed")
TABLES = ("hours", "switches")


def networks(panel):
    ids = set(collect.CORE) | set(pilot.REGIONS) | {k for k, s in panel.items() if s["agency"] == "SEMAR"}
    groups = {k: panel[k]["agency"] for k in sorted(ids)}
    require(Counter(groups.values()) == {name: 6 for name in PRESET}, "Check network enrollment")
    return groups


def targets(panel, groups):
    states = {"Baja California": "BC", "Baja California Sur": "BCS"}
    for k, network in groups.items():
        state = ({"north": "BC", "south": "BCS"}[pilot.REGIONS[k]] if network == "IEM"
                 else states[panel[k]["state"]])
        for week in range(3):
            first = START + timedelta(weeks=week)
            for d in range(5):
                for hour in range(9, 17):
                    local = first + timedelta(days=d, hours=hour)
                    yield dict(station=k, network=network, state=state, week=first.date().isoformat(),
                               day=local.date().isoformat(), hour=hour,
                               utc=local+timedelta(hours=8 if state == "BC" else 7))


def check_clock(rows):
    require(len({(r["station"], r["utc"]) for r in rows}) == len(rows) == 2160 and
            all(START <= r["utc"] < CUTOFF for r in rows), "Changed calendar")
    script = """
    const W=require('./wind.js'), assert=require('node:assert/strict');
    for(const [state,day,hour,utc] of JSON.parse(require('node:fs').readFileSync(0,'utf8'))){
      for(const offset of [0,3599999]){
        const parts=W.local(Date.parse(utc)+offset,state);
        assert.equal(parts.hour,hour);
        assert.equal(new Date(parts.date+' 00:00 UTC').toISOString().slice(0,10),day);
      }
    }
    console.log(process.versions.node,process.versions.tz);
    """
    data = [[r["state"], r["day"], r["hour"], stamp(r["utc"])+"Z"] for r in rows]
    return subprocess.run(["node", "-e", script], cwd=HERE, input=json.dumps(data).encode(),
                          stdout=subprocess.PIPE, timeout=30, check=True).stdout.decode().strip()


def flag(versions, valid):
    """Resolve by exact event timestamp before retaining only clock and availability."""
    if len(versions) != 1:
        return "ambiguous"
    when, copies = next(iter(versions.items()))
    require(when.replace(second=0, microsecond=0) == valid, "Different report minute")
    last = copies[max(copies)]
    if min(copies) < when or len(last) != 1:
        return "ambiguous"
    return "missing_speed" if next(iter(last))[0] is None else "usable"


def load_reports(db, panel, groups, rows):
    use = {k for k in groups if groups[k] != "IEM"} | {"IEM"}
    files = [r for r in db.execute("""SELECT key,url,fetched_utc,sha256,info FROM raw
             WHERE key LIKE 'obs/%' AND fetched_utc < ? ORDER BY key""", (stamp(CUTOFF),))
             if r[0].split("/")[1] in use]
    require(digest(files) == RECEIPTS and Counter(r[0].split("/")[1] for r in files) ==
            {k: 7 for k in use}, "Check frozen station receipts")
    wanted = {(r["station"], r["utc"]) for r in rows}
    history = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    previous = {}
    for key, url, receipt, fingerprint, info in files:
        source = key.split("/")[1]
        raw = screen.payload(db, key, fingerprint)
        packed, = db.execute("SELECT compressed FROM raw WHERE key=?", (key,)).fetchone()
        # Validate the original request, metadata, identity and clocks. Re-read
        # the uncollapsed body so conflicts cannot expose an earlier clean row.
        collect.observation_receipt((key, receipt, url, packed, info), panel, previous, CUTOFF)
        parsed = (collect.parse_metar(raw) if source == "IEM" else
                  collect.parse_sivea(raw, source, panel[source]))
        fetched = datetime.fromisoformat(receipt)
        for k, utc, speed, direction, gust in parsed:
            when = datetime.fromisoformat(utc)
            hour = when.replace(minute=0, second=0, microsecond=0)
            if (k, hour) in wanted:
                history[k, hour, when.minute][when][fetched].add((speed, direction, gust))
    index = defaultdict(dict)
    for (k, hour, minute), versions in history.items():
        index[k, hour][minute] = flag(versions, hour+timedelta(minutes=minute))
    return index, files


def nearest(minutes, mark, limit=5):
    if not minutes:
        return None, "outside"
    gap = min(abs(m-mark) for m in minutes)
    if gap > limit:
        return None, "outside"
    choices = [m for m in minutes if abs(m-mark) == gap]
    if len(choices) != 1:
        return None, "equidistant"
    chosen, = choices
    state = minutes[chosen]
    require(state in ("usable", "missing_speed", "ambiguous"), "Unexpected report state")
    return (chosen, "matched") if state == "usable" else (None, state)


def trial(minutes, mark):
    m, reason = nearest(minutes, mark)
    return dict(minute=m, reason=reason, exact=m == mark, strict=nearest(minutes, mark, 4)[0] is not None,
                stable=m is not None and all(nearest(minutes, mark+i)[0] == m for i in (-2, -1, 1, 2)))


def summarize(rows, index):
    detail, groups = [], defaultdict(list)
    for r in rows:
        times = index.get((r["station"], r["utc"]), {})
        results = {m: trial(times, m) for m in MARKS}
        detail.append(dict(station=r["station"], utc=stamp(r["utc"]), matches=results))
        groups[r["network"], r["station"], r["week"]].append(results)
    hours, switches = [], []
    for (network, k, week), cases in sorted(groups.items()):
        require(len(cases) == 40, "Incomplete calendar")
        group = dict(network=network, station=k, week=week, hours=len(cases))
        for m in MARKS:
            counts = Counter(r[m]["reason"] for r in cases)
            hours.append(dict(**group, mark=m, preset=int(PRESET[network] == m),
                              **{key: counts[key] for key in REASONS},
                              **{key: sum(r[m][key] for r in cases) for key in ("exact", "strict", "stable")}))
        pairs = [(r[40]["minute"], r[45]["minute"]) for r in cases]
        switches.append(dict(**group, same=sum(a is not None and a == b for a, b in pairs),
                             different=sum(a is not None and b is not None and a != b for a, b in pairs),
                             only_40=sum(a is not None and b is None for a, b in pairs),
                             only_45=sum(a is None and b is not None for a, b in pairs),
                             neither=sum(a is b is None for a, b in pairs)))
    return dict(hours=hours, switches=switches, detail=detail)


def run():
    note = (HERE / "meter_networks_design.md").read_text(encoding="utf8")
    require(sha256(note.encode()).hexdigest() == DESIGN, "Changed clock design")
    with closing(sqlite3.connect((collect.HOME / "wind.sqlite3").as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        panel = collect.roster(db)
        require(digest(panel) == screen.ROSTER, "Station panel changed")
        groups = networks(panel)
        require(not set(groups).intersection(collect.holds(db)), "Review station hold")
        rows = list(targets(panel, groups))
        node = check_clock(rows)
        index, receipts = load_reports(db, panel, groups, rows)
    files = ("meter_networks.py", "airport_turns.py", "collect.py", "station_screen.py",
             "prospective.py", "paired_errors.py", "wind.js")
    return dict(design=DESIGN, receipts=receipts, roster=screen.ROSTER, python=platform.python_version(),
                node=node, code={f: sha(HERE / f) for f in files}, **summarize(rows, index))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE / "summary" / ("network_"+key+".csv"): table(report[key]) for key in TABLES}
    for path, text in outputs.items():
        if args.verify or args.save and path.exists():
            require(text == path.read_text(encoding="utf8"), "Changed " + path.name)
    if args.save:
        ROOT.mkdir(parents=True, exist_ok=True)
        save(ROOT, report)
        for path, text in outputs.items():
            if not path.exists():
                with path.open("x", encoding="utf8", newline="") as out:
                    out.write(text)
    print("network minute hours", *REASONS, "exact strict stable")
    for network, mark in product(sorted(PRESET), MARKS):
        subset = [r for r in report["hours"] if (r["network"], r["mark"]) == (network, mark)]
        print(network, mark, *(sum(r[f] for r in subset) for f in ("hours", *REASONS, "exact", "strict", "stable")))


if __name__ == "__main__":
    main()
