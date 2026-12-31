"""Offline sensitivity of the autumn comparison to self-selected reporting times."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from math import fsum
import platform

from meter_clock import PREVIOUS, study
from airport_turns import HERE, base, clock
from collect import require
from paired_errors import table
from stability import save

ROOT = study.ROOT.parent / "report-choice-v1"
DESIGN = "4c0fee5de3cc39e0e3e578a443cd3a7ee7a3709e434b52ad8af561b1079c3b84"
RULES = ("available", "uniform", "calm", "windy", "forecast")
METHODS = ("raw", "offset", "hour", "clock", "vector")
TABLES = ("errors", "rates", "appointments")


def weight(rule, row):
    """Response mass in tenths. Missing targets cannot be reported."""
    if row["observed"] is None:
        return 0
    if rule == "available":
        return 10
    if rule == "uniform":
        return 5
    favored = {"calm": row["observed"] <= clock.LIMIT, "windy": row["observed"] > clock.LIMIT,
               "forecast": row["pred"]["raw"] > clock.LIMIT}
    return 8 if favored[rule] else 2


def errors(rows):
    usable = [r for r in rows if r["observed"] is not None]
    require(usable, "No reports")
    for rule in RULES:
        weights = [weight(rule, r) for r in usable]
        total = sum(weights)

        def average(values):
            return fsum(w*x for w, x in zip(weights, values, strict=True))/total

        measured = average(r["observed"] for r in usable)
        for method in METHODS:
            residual = [r["pred"][method]-r["observed"] for r in usable]
            yield dict(rule=rule, method=method, targets=len(rows), usable=len(usable),
                       expected=total/10, measured=measured, bias=average(residual),
                       mae=average(map(abs, residual)))


def counts(values):
    return sum(x is not None for x in values), sum(x for x in values if x is not None)


def classify(n, gain):
    return "empty" if not n else "above" if 40*gain >= 5*n else "below"


def schedules(days):
    """Exact frequencies of (number matched, net gain) for planned visits."""
    require(len(days) == 5 and all(len(d) == 8 and all(x in (None, -1, 0, 1) for x in d)
                                  for d in days), "Expected five complete calendars")
    fixed = Counter(counts(column) for column in zip(*days, strict=True))
    random = Counter({(0, 0): 1})
    for day in days:
        nxt = Counter()
        for (n, gain), freq in random.items():
            for value in day:
                nxt[n + (value is not None), gain + (value or 0)] += freq
        random = nxt
    require(random.total() == 8**5 and fixed.total() == 8, "Lost appointments")
    return dict(random=random, fixed=fixed)


def calendar(pairs):
    """One row per original slot. Only the home report can prompt a visit."""
    by_slot = {}
    for home, dest in pairs:
        gap = study.observed_gap(home, dest, study.PRIMARY)
        key = home["day"], home["hour"]
        require(key not in by_slot and all(home[k] == dest[k] for k in ("utc","init","day","hour")),
                "Misaligned appointment")
        by_slot[key] = home, -gap["calm"] if gap is not None else None
    keys = [(d, h) for d in range(1,6) for h in clock.HOURS]
    require(set(by_slot) == set(keys), "Missing original slot")
    return [by_slot[k] for k in keys]


def compare(slots):
    values = [value for _, value in slots]
    n, gain = counts(values)
    require(n and len(slots) == 40, "No paired comparison")
    ref = classify(n, gain)
    results = {}
    for rule in RULES:
        weights = [(weight(rule, home), value) for home, value in slots if value is not None]
        mass = sum(w for w, _ in weights)
        net = sum(w*v for w, v in weights)
        results[rule] = (mass, Fraction(40*net, mass), classify(mass, net))
    plans = schedules([values[i:i+8] for i in range(0, 40, 8)])
    return ref, results, plans


def summarize(windows):
    rates, trials, detail = [], Counter(), []
    bounds = Counter()
    for identity, slots, original in windows:
        ref, results, plans = compare(slots)
        n, net = counts([v for _, v in slots])
        low, high = net-(40-n), net+(40-n)
        status = "supported" if low >= 5 else "below" if high < 5 else "unresolved"
        require((n, net, low, high, status) == tuple(original[k] for k in
                ("matched","gain_seen","low","high","result")), "Different original outcome")
        bounds[status] += 1
        for kind, freq in plans.items():
            for (matched, delta), times in freq.items():
                trials[kind, matched, ref, classify(matched, delta)] += times
        detail.append(dict(**identity, reference=ref, matched=n, verdict=status, rules={
            rule: dict(tenths=mass, gain40=float(rate), category=label)
            for rule, (mass, rate, label) in results.items()}))
    for rule in RULES:
        rows = [r["rules"][rule] for r in detail]
        rates.append(dict(rule=rule, windows=len(rows), paired=sum(r["matched"] for r in detail),
                          expected=sum(r["tenths"] for r in rows)/10,
                          mean_gain40=fsum(r["gain40"] for r in rows)/len(rows),
                          above=sum(r["category"] == "above" for r in rows),
                          up=sum(r["category"] == "above" and x["reference"] == "below"
                                 for x, r in zip(detail, rows)),
                          down=sum(r["category"] == "below" and x["reference"] == "above"
                                   for x, r in zip(detail, rows)),
                          supported=bounds["supported"], below=bounds["below"], unresolved=bounds["unresolved"]))
    appointments = [dict(plan=kind, matched=n, reference=ref, apparent=app, schedules=times)
                    for (kind, n, ref, app), times in sorted(trials.items())]
    return dict(rates=rates, appointments=appointments, detail=detail)


def windows(previous):
    rows = previous["evaluation"]
    for meta in previous["coverage"]:
        a, b, home = (meta[k] for k in ("a","b","home"))
        require(home in ("A","B"), "No October home")
        for init in study.TEST:
            issue = init.date().isoformat()
            original, = [r for r in previous["moves"] if (r["a"], r["b"], r["issue"], r["minutes"],
                         r["method"], r["home"]) == (a, b, issue, 5, "raw", home)]
            slots = calendar((x, y) if home == "A" else (y, x)
                             for x, y in study.paired(rows, a, b) if x["init"] == issue)
            yield dict(a=a, b=b, home=home, issue=issue), slots, original


def run():
    note = (HERE / "report_choice_design.md").read_text(encoding="utf8")
    require(sha256(note.encode()).hexdigest() == DESIGN, "Changed selection design")
    previous = base.checked_report(study.ROOT, "replay", PREVIOUS)
    # Reconstruct the parent from its original receipts, including all five predictions.
    rerun = json.loads(json.dumps(study.run(), allow_nan=False))
    for key in ("design", "screen", "receipts", "issues", "training", "evaluation", "coverage", "moves"):
        require(previous[key] == rerun[key], "Changed autumn input " + key)
    require(len(previous["evaluation"]) == 720 and len(previous["coverage"]) == 4
            and study.PRIMARY == 5, "Changed calendar")
    return dict(design=DESIGN, previous=PREVIOUS, python=platform.python_version(), node=rerun["node"],
                numpy=rerun["numpy"], code=dict(rerun["code"], report_choice=base.source.sha(HERE / "report_choice.py")),
                errors=list(errors(previous["evaluation"])), **summarize(windows(previous)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE / "summary" / ("choice_"+key+".csv"): table(report[key]) for key in TABLES}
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
    print(table(report["rates"]), end="")
    print(table(report["errors"]), end="")


if __name__ == "__main__":
    main()
