"""Prospective speed and three-day ordering benchmarks. All inputs are in memory."""
from collections import Counter, defaultdict
from datetime import time, timedelta
from functools import cache
from math import fsum, isfinite
from statistics import mean

from evaluate import distance

HOURS = range(16, 24)
METHODS = ("raw", "offset", "station_hour", "sector_hour")
OUTCOMES = ("correct", "reversed", "forecast_tie", "observed_tie", "both_tie")


def _index(rows, sectors):
    issues, speeds, observed = set(), {}, {}
    for row in rows:
        k, init, valid = row["station"], row["init"], row["valid"]
        if (k not in sectors or init.tzinfo or valid.tzinfo or init.time() != time()
                or valid.hour not in HOURS or valid.minute or valid.second or valid.microsecond
                or not 0 <= (valid - init).days < 7):
            raise ValueError("Expected a panel station and an hourly UTC target in the issue week")
        if (k, valid) in speeds:
            raise ValueError("Duplicate station hour")
        for field in ("speed", "observed"):
            x = row[field]
            if x is not None and (not isfinite(x) or x < 0):
                raise ValueError("Use nonnegative mph or None")
        issues.add(init)
        speeds[k, valid] = row["speed"]
        observed[k, valid] = row["observed"]
    issues = sorted(issues)
    if any((b-a).days < 7 for a, b in zip(issues, issues[1:])):
        raise ValueError("Overlapping issue weeks")
    return issues, speeds, observed


def _fit(training, sectors, locations, blocked_donors):
    samples, residuals = defaultdict(list), defaultdict(list)
    for row in training:
        k, speed, observed = row["station"], row["speed"], row["observed"]
        if speed is not None and observed is not None:
            samples[k, row["valid"].hour].append(observed)
            residuals[k].append(observed-speed)
    counts = {k: {str(h): len(samples[k,h]) for h in HOURS} for k in sorted(sectors)}
    eligible = [k for k in counts if min(counts[k].values()) >= 20]
    offsets = {k: mean(residuals[k]) for k in eligible}
    typical = {k: {h: mean(samples[k,h]) for h in HOURS} for k in eligible}

    @cache
    def spatial(k, excluded):
        if any(region not in excluded for region in blocked_donors):
            return {}
        # Weight station means, so a more complete station gets no extra votes.
        weights = {s: 1/max(1, distance(locations[k], locations[s]))
                   for s in eligible if sectors[s] not in excluded}
        if len(weights) < 2:
            return {}
        return {h: fsum(w * typical[s][h] for s, w in weights.items()) / fsum(weights.values())
                for h in HOURS}

    def predict(k, t, speed, excluded):
        adjusted = max(0, speed + offsets[k]) if k in offsets and speed is not None else None
        return dict(raw=speed, offset=adjusted, station_hour=typical.get(k, {}).get(t.hour),
                    sector_hour=spatial(k, excluded).get(t.hour))

    return counts, eligible, predict


def _reason(predicted, observed):
    if predicted["raw"] is None:
        return "missing_forecast"
    if predicted["station_hour"] is None:
        return "training_coverage"
    if predicted["sector_hour"] is None:
        return "sector_coverage"
    if observed is None:
        return "observation_coverage"
    return None


def _outcome(f, o):
    if f is None or o is None:
        return None
    if abs(f) < 1e-9:
        return "both_tie" if abs(o) < 1e-9 else "forecast_tie"
    if abs(o) < 1e-9:
        return "observed_tie"
    return "correct" if f*o > 0 else "reversed"


def _decision(init, start, times, pair, sectors, predict, speeds, observed):
    a, b, km = pair
    excluded = frozenset((sectors[a], sectors[b]))
    forecasts = [(predict(a, t, speeds.get((a,t)), excluded),
                  predict(b, t, speeds.get((b,t)), excluded)) for t in times]
    # Freeze all 24 forecast hours before looking at any observation coverage.
    gaps = {m: mean(x[m]-y[m] for x, y in forecasts)
            if all(x[m] is not None and y[m] is not None for x, y in forecasts) else None
            for m in METHODS}
    daily = [[], [], []]
    for t in times:
        if observed.get((a,t)) is not None and observed.get((b,t)) is not None:
            daily[(t-start).days].append(observed[a,t] - observed[b,t])
    counts = list(map(len, daily))
    actual = mean(map(mean, daily)) if min(counts) >= 6 else None
    return dict(init=init.isoformat(), start=start.date().isoformat(), window="1-3" if init == start else "4-6",
                a=a, b=b, km=km, common=counts, predicted_gap=gaps, observed_gap=actual,
                outcome={m: _outcome(gaps[m], actual) for m in METHODS}, reason=_reason(gaps, actual))


def evaluate(training, scoring, pairs, sectors, locations, *, blocked_donors=()):
    """Score all methods on common cases. Each issue starts at midnight UTC.

    Input speeds and observations are mph or None. A missing scoring slot in a
    represented week is a missing forecast. Retain an entirely failed issue by
    passing explicit null slots. Callers enforce receipt cutoffs and enrollment.
    Gaps are A minus B in mph, so negative means A is calmer. Each observed
    day has equal weight and needs six common hours. Ties enter n.
    """
    train_issues, _, _ = _index(training, sectors)
    issues, speeds, observed = _index(scoring, sectors)
    if train_issues and issues and (issues[0] - train_issues[-1]).days < 7:
        raise ValueError("Training must end before scoring starts")
    counts, eligible, predict = _fit(training, sectors, locations, blocked_donors)
    hours, decisions = [], []
    for init in issues:
        times = [init + timedelta(days=d, hours=h) for d in range(7) for h in HOURS]
        for k in sorted(sectors):
            for t in times:
                p = predict(k, t, speeds.get((k,t)), frozenset((sectors[k],)))
                y = observed.get((k,t))
                hours.append(dict(station=k, init=init.isoformat(), valid=t.isoformat(),
                                  predicted=p, observed=y, reason=_reason(p, y)))
        for first in (0, 3):
            start = init + timedelta(days=first)
            window = times[first*8:first*8+24]
            decisions.extend(_decision(init, start, window, pair, sectors, predict, speeds, observed)
                             for pair in pairs)

    common = _metrics(hours, decisions, METHODS)
    local = _metrics(hours, decisions, METHODS[:3])
    exclusions = {key: dict(Counter(r["reason"] for r in rows if r["reason"] is not None))
                  for key, rows in (("hours", hours), ("decisions", decisions))}
    return dict(training_counts=counts, eligible=eligible, hours=hours, decisions=decisions,
                **common, local=local, exclusions=exclusions)


def _metrics(hours, decisions, methods):
    available = [r for r in hours if r["observed"] is not None and
                 all(r["predicted"][m] is not None for m in methods)]
    comparisons = [r for r in decisions if all(r["outcome"][m] for m in methods)]
    speed, ranking = {}, {}
    for m in methods:
        errors = [r["predicted"][m]-r["observed"] for r in available]
        speed[m] = dict(n=len(errors), mae_mph=mean(map(abs, errors)) if errors else None,
                        bias_mph=mean(errors) if errors else None)
    for limit in (200, 100):
        near = [r for r in comparisons if r["km"] <= limit]
        ranking[str(limit)] = {}
        for m in methods:
            tally = Counter(r["outcome"][m] for r in near)
            ranking[str(limit)][m] = dict(n=len(near), **{key: tally[key] for key in OUTCOMES})
    return dict(speed=speed, ranking=ranking)
