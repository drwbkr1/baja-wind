"""First consecutive windy readings in the frozen autumn station experiment."""
import argparse
from datetime import timedelta
from hashlib import sha256
from math import fsum
from pathlib import Path
import platform

from benchmark import HOURS, _index
from collect import require
import exposure_study as study
from exposure_sources import sha
from move_study import TERRAIN, frozen
from paired_errors import table
import sampling
from stability import save

HERE = Path(__file__).parent
DESIGN = "2bc799eedeb81d1f138e669eb00d2d0b796feca411b4f08c03cc1bda3c8f4958"
METHODS = ("raw", "direction", "both", "offset", "station_hour", "never")
REFERENCES = ("nominal", "matched_nominal", "majority", "unanimous")
LIMIT = 9


def onset(flags):
    """The index counts scheduled slots, not elapsed hours. Reset at each date."""
    require(len(flags) in (8, 40) and all(type(v) is bool for v in flags), "Missing or invalid flag")
    return next((i for i, v in enumerate(flags) if i % 8 != 7 and v and flags[i+1]), None)


def reference(report, clock):
    """sampling.reference gives the fraction at or below the speed cutoff."""
    require(clock in REFERENCES, "Unknown clock")
    n, f = report["nominal"], report["forward"]
    if n is None or (clock != "nominal" and f is None):
        return None
    if clock in ("nominal", "matched_nominal"):
        return n == 0
    return f < .5 if clock == "majority" else f == 0


def run():
    design = (HERE/"spell_design.md").read_text(encoding="utf-8")
    require(sha256(design.encode()).hexdigest() == DESIGN and sampling.LIMIT == LIMIT and
            tuple(HOURS) == tuple(range(16, 24)), "Study design changed")
    xy, _, rows, receipts = study.inputs(study.PILOT)
    original = frozen(study.ROOT/f"transfer-{TERRAIN[:20]}.json", TERRAIN)
    require(original["pilot"] == receipts and len(rows) == 7*56*6 and
            _index(rows, study.CENTERS)[0] == [*sampling.TRAIN, *sampling.ISSUES],
            "Different source or incomplete panel")
    test = {(r["station"], r["valid"]): r for r in rows if r["init"] in sampling.ISSUES}
    prepared = []
    for panel, stations in (("six", set(xy)), ("omit_cabo_pulmo", set(xy)-{"CABOPULMO"})):
        saved = original["studies"][panel]["hours"]
        pred = sampling.forecasts(saved, test, stations, sampling.histories(rows))
        for init in sampling.ISSUES:
            for k in sorted(stations):
                week = [[init+timedelta(days=i, hours=h) for h in HOURS] for i in range(1, 6)]
                for times in [*week, sum(week, [])]:
                    raw = [test[k, t]["speed"] for t in times]
                    forecasts = {m: onset([pred[k, t][m] == 0 for t in times]) for m in METHODS[:-1]}
                    forecasts["never"] = None
                    prepared.append(dict(station=k, panel=panel, sector=study.CENTERS[k],
                                         issue=init.date().isoformat(), times=times, predicted=forecasts,
                                         mean_mph=fsum(raw)/len(raw)))
    obs = sampling.reports(test)
    for row in prepared:
        labels = {}
        times = row.pop("times")
        for clock in REFERENCES:
            flags = [reference(obs[row["station"], t], clock) for t in times]
            if None not in flags:
                labels[clock] = onset(flags)
        row.update(observed=labels, days=len(times)//8, first_utc=times[0].isoformat())
    require(len(prepared) == 198, "Incomplete windows")
    names = ("spell_study", "sampling", "benchmark", "exposure_study", "exposure_sources",
             "collect", "evaluate", "move_study", "prospective", "acquire", "paired_errors")
    return dict(design=DESIGN, pilot=study.RECEIPT_DIGEST, transfer=TERRAIN,
                software={name: sha(HERE/(name+".py")) for name in names},
                python=platform.python_version(), cases=prepared)


def outcome(p, y):
    pred, actual = p is not None, y is not None
    both = pred and actual
    same = both and p//8 == y//8
    return dict(predicted=pred, observed=actual, both=both, missed=actual and not pred,
                false_call=pred and not actual, clear=not pred and not actual,
                earlier_day=both and p//8 < y//8, later_day=both and p//8 > y//8,
                same_day=same, exact=same and p == y, within_one=same and abs(p-y) <= 1)


def summarize(rows, clock):
    matched = [r for r in rows if clock in r["observed"]]
    base = dict(possible=len(rows), n=len(matched))
    methods = {}
    for method in METHODS:
        pairs = [outcome(r["predicted"][method], r["observed"][clock]) for r in matched]
        methods[method] = pairs
    scores = [dict(base, method=m, **{k: sum(r[k] for r in pairs) for k in outcome(None, None)})
              for m, pairs in methods.items()]
    change = dict(base)
    for name in ("within_one", "false_call"):
        pairs = list(zip(methods["direction"], methods["both"], strict=True))
        change[name+"_gained"] = sum(b[name] and not a[name] for a, b in pairs)
        change[name+"_lost"] = sum(a[name] and not b[name] for a, b in pairs)
    # Prediction-only counts keep cases with missing reports. Score on the matched subset.
    low = [r for r in rows if r["mean_mph"] <= LIMIT]
    hidden = [r for r in low if r["predicted"]["raw"] is not None]
    usable = [r for r in hidden if clock in r["observed"]]
    low_matched = [r for r in low if clock in r["observed"]]
    change.update(low_mean=len(low), hidden=len(hidden), low_matched=len(low_matched),
                  low_observed=sum(r["observed"][clock] is not None for r in low_matched),
                  hidden_matched=len(usable), hidden_observed=sum(r["observed"][clock] is not None for r in usable))
    return scores, change


def overlap(result):
    """Follow-up on identical totals. Compare identities only on common support."""
    eligible = [r for r in result["cases"] if r["days"] == 1 and r["panel"] == "six" and
                all(c in r["observed"] for c in REFERENCES)]
    hits = [{(r["station"], r["first_utc"]) for r in eligible
             if outcome(r["predicted"]["raw"], r["observed"][c])["within_one"]} for c in REFERENCES[1:]]
    return dict(matched=len(eligible), each=list(map(len, hits)),
                all_three=len(set.intersection(*hits)), any_clock=len(set.union(*hits)))


def summaries(result):
    methods, changes = [], []
    for n in (1, 5):
        rows = [r for r in result["cases"] if r["days"] == n]
        for panel in ("six", "omit_cabo_pulmo"):
            group = [r for r in rows if r["panel"] == panel]
            for clock in REFERENCES:
                subsets = [("all", group)]
                if panel == "six" and clock == "nominal":
                    for key in ("sector", "issue"):
                        for val in sorted({r[key] for r in group}):
                            subsets.append((val, [r for r in group if r[key] == val]))
                for label, subset in subsets:
                    base = dict(days=n, panel=panel, reference=clock, subset=label)
                    scores, change = summarize(subset, clock)
                    methods.extend(dict(base, **row) for row in scores)
                    changes.append(dict(base, **change))
    return {"spells": methods, "spell_changes": changes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--csv", choices=("spells", "spell_changes"))
    args = parser.parse_args()
    result = run()
    tables = summaries(result)
    if args.verify:
        for name, rows in tables.items():
            require((HERE/"summary"/(name+".csv")).read_text(encoding="utf-8") == table(rows),
                    "Different "+name+" table")
            print(name, len(rows), "rows reproduced")
    elif args.csv:
        print(table(tables[args.csv]), end="")
    else:
        print("Raw daily starts within one hour across observation definitions", overlap(result))
        for rows in tables.values():
            print(table([r for r in rows if r["subset"] == "all" and r["panel"] == "six" and
                         r["reference"] == "nominal"]), end="")
        if args.save:
            root = study.ROOT.parent/"spells-v1"
            root.mkdir(parents=True, exist_ok=True)
            print("Private report", save(root, result).name)
