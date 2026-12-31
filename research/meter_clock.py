"""Audit five-minute airport coverage and plan a same-hour manual meter reading offline."""
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import product
import platform

import airport_turns as study
from airport_turns import HERE, REGIONS, TRAIN, TEST, air, base, clock
from collect import require
from paired_errors import table
from stability import save

ROOT = study.ROOT.parent / "meter-clock-v1"
DESIGN = "ef96b3c2ed1f07ca280fff653da442b7417462ff6f11d8b9866ba648b09cbdfd"
PREVIOUS = "abb073f2db8a0a7db6aa1267e36c1bfc2459b767b8d30a916cd6ee4165165e2b"
MARKS = tuple(range(0, 60, 5))
TABLES = ("gaps", "minutes", "pairs", "taps")


def inputs():
    note = (HERE / "meter_clock_design.md").read_text(encoding="utf8")
    require(sha256(note.encode()).hexdigest() == DESIGN, "Changed clock study")
    study.design()
    previous = base.checked_report(study.ROOT, "replay", PREVIOUS)
    pairs, _, _, _, reports, receipts = study.inputs()
    require(previous["design"] == study.DESIGN and previous["receipts"] == [list(r) for r in receipts]
            and study.PRIMARY == 5, "Changed study or observations")
    for key, name in study.TABLES.items():
        public = (HERE / "summary" / (name + ".csv")).read_text(encoding="utf8")
        fields = public.splitlines()[0].split(",")
        require(table([{k: r[k] for k in fields} for r in previous[key]]) == public,
                "Changed earlier airport results")
    return previous, pairs, reports


def calendar():
    for init in TRAIN + TEST:
        phase = "fit" if init in TRAIN else "check"
        for k, region in sorted(REGIONS.items()):
            for _, _, utc in clock.targets(init, region):
                yield phase, init.date().isoformat(), k, utc


def usable(times):
    return [m for m, fields in times.items() if len(fields) == 1 and next(iter(fields))[0] is not None]


def missing_kind(a, b):
    if a is None or b is None:
        return "neither" if a is None and b is None else "b_only" if a is None else "a_only"
    return "paired" if abs(a-b) <= 5 else "apart"


def bounds(low, high):
    require(low <= high, "Invalid gain bounds")
    return "supported" if low >= 5 else "below" if high < 5 else "unresolved"


def audit_hour(a, b, indexes, home):
    require(home in ("A", "B") and a["utc"] == b["utc"], "Unknown home or clock")
    candidates = []
    for r in (a, b):
        times = indexes[r["station"]].get(r["utc"], {})
        check = study.observed(dict(utc=r["utc"]), indexes[r["station"]])
        require(all(check[k] == r[k] for k in ("reason", "minutes", "observed")), "Different report")
        candidates.append(usable(times))
    count = sum(abs(i-j) <= 5 for i, j in product(*candidates))
    kind = missing_kind(a["minutes"], b["minutes"])
    # A missing reading can count as either zero or one qualifying hour.
    def calm(r):
        if r["observed"] is None:
            return 0, 1
        value = int(r["observed"] <= clock.LIMIT)
        return value, value
    (lo, hi), (lo2, hi2) = map(calm, (a, b) if home == "A" else (b, a))
    low, high = (-1, 1) if kind == "apart" else (lo2-hi, hi2-lo)
    return dict(kind=kind, alternatives=count-int(kind == "paired"), low=low, high=high)


def gap_summary(hours):
    require(len(hours) == 40 and all(h["alternatives"] >= 0 for h in hours), "Invalid five-day panel")
    counts = {k: sum(h["kind"] == k for h in hours)
              for k in ("paired", "apart", "a_only", "b_only", "neither")}
    require(sum(counts.values()) == 40, "Unknown reason")
    gain = sum(h["low"] for h in hours if h["kind"] == "paired")
    unknown = 40 - counts["paired"]
    low, high = gain-unknown, gain+unknown
    lo, hi = sum(h["low"] for h in hours), sum(h["high"] for h in hours)
    require(low <= lo <= hi <= high, "One-sided evidence widened bounds")
    # Each perfect new pair can raise the lower bound or lower the upper by two.
    needed_for = max(0, (5-low+1)//2)
    needed_against = max(0, (high-4+1)//2)
    return dict(**counts,
                recoverable=sum(h["kind"] != "paired" and h["alternatives"] > 0 for h in hours),
                gain_seen=gain, low=low, high=high, result=bounds(low, high),
                one_low=lo, one_high=hi, one_result=bounds(lo, hi),
                min_for=needed_for if needed_for <= unknown else "",
                min_against=needed_against if needed_against <= unknown else "")


def audit(previous, pairs, reports):
    index = {k: study.index(rows) for k, rows in reports.items()}
    homes = {(r["a"], r["b"]): r["home"] for r in previous["coverage"]}
    result = []
    for phase, inits, name in (("fit", TRAIN, "training"), ("check", TEST, "evaluation")):
        for a, b in pairs:
            rows = list(study.paired(previous[name], a, b))
            for init in inits:
                date = init.date().isoformat()
                group = [(x, y) for x, y in rows if x["init"] == y["init"] == date]
                targets = {t.isoformat() for _, _, t in clock.targets(init, REGIONS[a])}
                require({x["utc"] for x, _ in group} == targets, "Different original targets")
                summary = gap_summary([audit_hour(x, y, index, homes[a, b]) for x, y in group])
                if phase == "check":
                    old = [r for r in previous["moves"] if
                           (r["a"], r["b"], r["issue"], r["minutes"]) == (a, b, date, 5)]
                    require(len(old) == len(study.METHODS) and all(
                        r["matched"] == summary["paired"] and all(r[k] == summary[k]
                            for k in ("gain_seen", "low", "high", "result")) for r in old),
                        "Changed original move verdict")
                result.append(dict(phase=phase, issue=date, a=a, b=b, home=homes[a, b], **summary))
    return result


def within_hour(reports):
    """Keep the actual UTC hour. Do not round a report up to the next target."""
    hours = defaultdict(lambda: defaultdict(set))
    for when, *fields in reports:
        require(when.tzinfo is None and not when.second and not when.microsecond, "Use UTC minutes")
        hours[when.replace(minute=0)][when.minute].add(tuple(fields))
    return hours


def nearest(times, mark):
    if mark not in range(60):
        return None
    delta, _, _ = air.closest({m-mark: fields for m, fields in times.items()}, 5)
    return None if delta is None else mark+delta


def tap(times, mark):
    m = nearest(times, mark)
    stable = m is not None and all(nearest(times, mark+d) == m for d in (-2, -1, 1, 2))
    return dict(minute=m, stable=stable)


def choose(rows, omit=None):
    # A single mark for a field notebook, even when a station is missing.
    training = [r for r in rows if r["phase"] == "fit" and r["station"] != omit]
    require(training, "No October data")
    scores = {m: sum(r["matched"] for r in training if r["mark"] == m) for m in MARKS if 10 <= m <= 50}
    return max(scores, key=lambda m: (scores[m], -m))


def deviations(series, mark):
    """Show which way a two-minute shift matters. Never reselect the target."""
    groups = defaultdict(list)
    for phase, issue, k, target in calendar():
        times = series[k].get(target, {})
        baseline = nearest(times, mark)
        for delta in range(-2, 3):
            minute = nearest(times, mark+delta)
            groups[phase, issue, k, delta].append((baseline, minute))
    for (phase, issue, k, delta), group in groups.items():
        yield dict(phase=phase, issue=issue, station=k, mark=mark, shift=delta, hours=len(group),
                   matched=sum(m is not None for _, m in group),
                   same=sum(b is not None and b == m for b, m in group),
                   lost=sum(b is not None and m is None for b, m in group),
                   new=sum(b is None and m is not None for b, m in group))


def schedule(reports, pairs):
    series = {k: within_hour(rows) for k, rows in reports.items()}
    raw, groups = {}, defaultdict(list)
    for phase, issue, k, target in calendar():
        times = series[k].get(target, {})
        for m in MARKS:
            row = tap(times, m)
            key = k, target, m
            require(key not in raw, "Duplicate station target")
            raw[key] = row
            groups[phase, issue, k, m].append(row)
    results = []
    for (phase, issue, k, m), group in groups.items():
        require(len(group) == 40, "Wrong site calendar")
        results.append(dict(phase=phase, issue=issue, station=k, mark=m, hours=len(group),
                            matched=sum(r["minute"] is not None for r in group),
                            exact=sum(r["minute"] == m for r in group),
                            stable=sum(r["stable"] for r in group)))
    mark = choose(results)
    omitted = {k: choose(results, k) for k in sorted(REGIONS)}
    for r in results:
        r.update(chosen=int(r["mark"] == mark), without_site=int(r["mark"] == omitted[r["station"]]))
    joint = []
    for a, b in pairs:
        for init in TRAIN + TEST:
            chosen = [(raw[a, utc, mark]["minute"], raw[b, utc, mark]["minute"])
                      for _, _, utc in clock.targets(init, REGIONS[a])]
            both = [(i, j) for i, j in chosen if i is not None and j is not None]
            joint.append(dict(phase="fit" if init in TRAIN else "check", issue=init.date().isoformat(),
                              a=a, b=b, mark=mark, hours=len(chosen), near_tap=len(both),
                              paired=sum(abs(i-j) <= 5 for i, j in both),
                              apart=sum(abs(i-j) > 5 for i, j in both)))
    detail = [dict(station=k, utc=t.isoformat(), **v) for (k, t, m), v in raw.items() if m == mark]
    return dict(mark=mark, without=omitted, minutes=results, pairs=joint, selected=detail,
                taps=list(deviations(series, mark)))


def run():
    previous, pairs, reports = inputs()
    modules = ("meter_clock", "airport_turns", "airport_screen", "local_hours", "paired_errors")
    return dict(design=DESIGN, previous=PREVIOUS, receipts=previous["receipts"],
                python=platform.python_version(), node=clock.check_atlas_clock(),
                code={k: base.source.sha(HERE / (k+".py")) for k in modules},
                gaps=audit(previous, pairs, reports), **schedule(reports, pairs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE / "summary" / ("meter_"+key+".csv"): table(report[key]) for key in TABLES}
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
    print("Planned minute", report["mark"], "omitting each station", report["without"])
    print(table([r for r in report["gaps"] if r["phase"] == "check"]), end="")


if __name__ == "__main__":
    main()
