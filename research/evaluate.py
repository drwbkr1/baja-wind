"""Exploratory station comparison. All dates in UTC, all reported speeds in mph."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timedelta
from itertools import combinations
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from statistics import mean, median

from acquire import AIRPORTS, PILOT, START, get_stations

END = START + timedelta(weeks=8)
SPLIT = START + timedelta(weeks=4)
CORE = ["CABOPULMO", "TODOSSANTOS_EMA", "LA_PAZ", "SANQUINTIN", "PLAYASROSARITO", "SAN_FELIPE"]
KMH = 1.609344
HOURS = [START + timedelta(days=d, hours=h) for d in range(56) for h in range(16, 24)]


def write(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def distance(a, b):
    lat, lon = map(radians, a)
    y, x = map(radians, b)
    return 12742 * asin(sqrt(sin((y-lat)/2)**2 + cos(lat)*cos(y)*sin((x-lon)/2)**2))


def number(s, limit):
    try:
        x = float(s)
        return x if 0 <= x <= limit else None
    except ValueError:
        return None


def station(path, meta):
    with path.open(encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    if rows[3][1] != meta["estado"] or any(
        abs(float(rows[j][1])-float(meta[k])) > .001 for j, k in [(5,"latitud"), (6,"longitud")]
    ):
        raise ValueError(f"Check station identity for {path.name}")
    headers = [x.lower() for x in rows[9]]
    assert headers[1] == "fecha utc"
    si = headers.index("rapidez de viento (km/h)")
    gi = headers.index("rapidez de ráfaga (km/h)")
    di = next(i for i, x in enumerate(headers) if x.startswith("dirección del viento"))
    hours, duplicate = {}, set()
    for r in rows[10:]:
        dt = datetime.fromisoformat(r[1])
        t = dt.replace(minute=0, second=0)
        if not (START <= t < END and 16 <= t.hour <= 23 and dt-t < timedelta(minutes=1)):
            continue
        if t in hours:
            duplicate.add(t)
        hours[t] = (number(r[si], 150), number(r[gi], 200), number(r[di], 360))
    for t in duplicate:
        hours.pop(t)
    obs = {t: v[0]/KMH for t, v in hours.items() if v[0] is not None}
    summary = dict(station=path.stem, state=meta["estado"], agency=meta["organismo"],
                   first_utc=min(r[1] for r in rows[10:]), last_utc=max(r[1] for r in rows[10:]),
                   duplicate_hours=len(duplicate), speed_hours=len(obs),
                   zero_hours=sum(s == 0 for s in obs.values()),
                   gust_hours=sum(v[1] is not None for v in hours.values()),
                   direction_hours=sum(v[2] is not None for v in hours.values()),
                   core=path.stem in CORE)
    return summary, obs, hours


def airport_summary(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    result = []
    for k in AIRPORTS:
        subset = [r for r in rows if r["station"] == k and START <= datetime.fromisoformat(r["valid"]) < END]
        result.append(dict(station=k, reports=len(subset),
                           speed_reports=sum(number(r["sknt"], 120) is not None for r in subset),
                           gust_reports=sum(number(r["gust"], 150) is not None for r in subset)))
    return result


def forecasts(folder, local=False, features=None):
    keys = ["SAN_FELIPE", "SN_FELIPE_SEMAR"] if local else PILOT
    fc = {k: {} for k in keys}
    cells = {}
    for week in range(8):
        init = START + timedelta(weeks=week)
        prefix = "local_" if local else ""
        runs = json.loads((folder / (prefix + init.strftime("ifs_%Y%m%d_00.json"))).read_bytes())
        assert len(runs) == (2 if local else len(PILOT + AIRPORTS))
        for i, k in enumerate(keys):
            r = runs[i]
            assert r.get("location_id", i) == i and r["utc_offset_seconds"] == 0
            assert r["hourly_units"]["wind_speed_10m"] == "km/h"
            xy = (r["latitude"], r["longitude"])
            assert cells.setdefault(k, xy) == xy
            h = r["hourly"]
            assert len(h["time"]) == len(h["wind_speed_10m"]) == 168
            for lead, (dt, v) in enumerate(zip(h["time"], h["wind_speed_10m"])):
                t = datetime.fromisoformat(dt)
                assert t == init + timedelta(hours=lead)
                if t.hour >= 16 and v is not None:
                    fc[k][t] = v/KMH
                    if features is not None:
                        angle = h["wind_direction_10m"][lead]
                        gust = h["wind_gusts_10m"][lead]
                        features[k, t] = dict(
                            station=k, init_utc=init, valid_utc=t, lead_hours=lead,
                            cell_lat=xy[0], cell_lon=xy[1],
                            forecast_mph=round(v/KMH, 4), from_deg=angle,
                            eastward_mph=None if angle is None else round(-v*sin(radians(angle))/KMH, 4),
                            northward_mph=None if angle is None else round(-v*cos(radians(angle))/KMH, 4),
                            gust_mph=None if gust is None else round(gust/KMH, 4))
    return fc, cells


def scores(data):
    errors = [f-o for f, o in data]
    return dict(hours=len(data), bias_mph=round(mean(errors), 2),
                mae_mph=round(mean(map(abs, errors)), 2),
                at_least_5_mph_off=sum(abs(e) >= 5 for e in errors))


def compare(obs, fc, sites, key):
    rows = []
    for site in sites:
        for t in HOURS:
            if t in fc[site] and t in obs[site]:
                rows.append((site, t, fc[site][t], obs[site][t]))
    groups = {}
    for k, t, f, o in rows:
        groups.setdefault(key(k, t), []).append((f, o))
    return [dict(group=label, **scores(pairs)) for label, pairs in groups.items()]


def ranking(obs, fc, sites, xy):
    """Freeze each forecast over all 24 hours before checking paired observations."""
    rows = []
    for week in range(8):
        for offset in (0, 3):
            start = START + timedelta(weeks=week, days=offset)
            times = [t for t in HOURS if start <= t < start + timedelta(days=3)]
            for a, b in combinations(sites, 2):
                gap = mean(fc[a][t]-fc[b][t] for t in times)
                valid = [t for t in times if t in obs[a] and t in obs[b]]
                if any(sum(t.date() == (start+timedelta(days=d)).date() for t in valid) < 6 for d in range(3)):
                    continue
                actual = mean(obs[a][t]-obs[b][t] for t in valid)
                rows.append(dict(start=start.date(), lead_days="1-3" if offset == 0 else "4-6",
                                 site_a=a, site_b=b, km=round(distance(xy(a),xy(b)), 2), matched=len(valid),
                                 forecast_gap_mph=round(gap, 4), observed_gap_mph=round(actual, 4),
                                 group="under_2" if abs(gap)<2 else "2_to_4" if abs(gap)<4 else "4_plus",
                                 outcome="tie" if abs(actual)<1e-9 or abs(gap)<1e-9 else
                                 "correct" if actual*gap>0 else "reversed"))
    return rows


def baseline(obs, fc):
    """Use the first four weeks to estimate each station's bias and hour-of-day mean."""
    results = []
    for k in CORE:
        train = [t for t in HOURS if t < SPLIT and t in obs[k] and t in fc[k]]
        test = [t for t in HOURS if t >= SPLIT and t in obs[k] and t in fc[k]]
        correction = mean(obs[k][t]-fc[k][t] for t in train)
        typical = {h:mean(obs[k][t] for t in train if t.hour == h) for h in range(16,24)}
        results.append(dict(station=k, train=len(train), test=len(test),
                            raw_mae=round(mean(abs(fc[k][t]-obs[k][t]) for t in test), 3),
                            adjusted_mae=round(mean(abs(max(0,fc[k][t]+correction)-obs[k][t]) for t in test), 3),
                            hour_mean_mae=round(mean(abs(typical[t.hour]-obs[k][t]) for t in test), 3)))
    return results


def verify(folder):
    for line in (folder / "manifest.jsonl").read_text().splitlines():
        r = json.loads(line)
        if hashlib.sha256((folder / r["file"]).read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError("Changed input " + r["file"])


def main(folder, out):
    verify(folder)
    stations = get_stations(folder)
    obs, coverage, readings, features = {}, [], {}, {}
    for k, meta in stations.items():
        row, obs[k], readings[k] = station(folder / (k+".csv"), meta)
        coverage.append(row)
    if any(len(obs[k]) < 400 for k in CORE):
        raise ValueError("Insufficient pilot coverage. Rolling reports may have expired. Use the archived snapshot.")
    write(out / "coverage.csv", coverage)
    write(out / "airports.csv", airport_summary(folder / "metar.csv"))
    fc, cells = forecasts(folder, features=features)
    def xy(k):
        return tuple(float(stations[k][x]) for x in ("latitud","longitud"))
    stats = compare(obs, fc, PILOT, lambda k,t: k)
    for r in stats:
        k = r["group"]
        r.update(core=k in CORE, cell_offset_km=round(distance(xy(k), cells[k]), 2))
    write(out / "stations.csv", stats)
    lead = compare(obs, fc, CORE, lambda k,t: (t-START).days%7+1)
    lead += compare(obs, fc, CORE, lambda k,t: "all")
    print(lead)
    write(out / "lead.csv", lead)
    pairs = ranking(obs, fc, CORE, xy)
    write(out / "pairs.csv", pairs)
    print(Counter((r["group"],r["outcome"]) for r in pairs))
    print("Within 200 km", Counter((r["group"],r["outcome"]) for r in pairs if r["km"] <= 200))
    near, near_cells = forecasts(folder, True)
    assert near["SAN_FELIPE"] == fc["SAN_FELIPE"]
    assert len(set(near_cells.values())) == 2
    local = ranking(obs, near, list(near), xy)
    write(out / "san_felipe.csv", local)
    write(out / "baseline.csv", baseline(obs,fc))
    a, b = "BAHIADELORETO", "LORETO"
    assert cells[a] == cells[b] and fc[a] == fc[b]
    diffs = [abs(obs[a][t]-obs[b][t]) for t in HOURS if t in obs[a] and t in obs[b]]
    print("Loreto separation km / common hours / median absolute difference mph",
          distance(xy(a),xy(b)), len(diffs), median(diffs))
    table = []
    for (k,t), row in features.items():
        if t in obs[k]:
            _, gust, angle = readings[k][t]
            table.append(dict(**row, observed_mph=round(obs[k][t], 4),
                              observed_from_deg=angle, core=k in CORE,
                              reported_gust_mph=None if gust is None else round(gust/KMH, 4)))
    write(folder / "matched.csv", table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    main(args.folder, args.out)
