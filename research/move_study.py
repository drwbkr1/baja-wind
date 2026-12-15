"""Offline station replay. Keep the two hypothetical starting locations separate."""
import argparse
from hashlib import sha256
import json
from math import fsum, isfinite
from pathlib import Path
import platform

from collect import require
import exposure_study as exposure
import grid_choice as grid
import prospective
import stability

DESIGN = "791f79094a7512d2ad64c945c55f0502144f601e6426574e4df9d002bf5763f3"
GRID = "20b1ae018db8cb694e9eb048bb8992e856d44f84f4b02cae5352a78018d82fff"
TERRAIN = "64b8c8c97af52d49f6c1a4587c3abe874b2c638e95393875da321ab1f15081c6"
PANEL = "bfea2b0d49bed6027c41abd27b3fb59fe177ed8923dd3d38048822d2eec0a9b2"
DOWNLOADS = "1551ce67a454ee88a96a6de3a1351ebabd78f841179aa9b2d3bfa2cbadb14fc1"
MARGINS = (0, 1, 2, 3, 5)
ORIGINS = ("favorite", "other")
FORECASTS = ("land", "nearest", "direction", "both", "land_offset", "nearest_offset", "station_hour")
METHODS = ("stay", "switch", *FORECASTS)


def frozen(path, expected):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, "Changed autumn report")
    return json.loads(data)


def gap(value):
    require(type(value) in (int, float) and isfinite(value), "Expected a finite mph difference")
    return 0 if abs(value) < 1e-9 else value


def key(row):
    return tuple(row[k] for k in ("init", "start", "a", "b"))


def join(grids, terrain):
    """Pair exact issue, target, ordered endpoints and coverage, including missing windows."""
    left = {key(r): r for r in grids}
    require(len(left) == len(grids) == len(terrain) == len(set(map(key, terrain))),
            "Duplicate or missing comparison")
    for t in terrain:
        r = left.get(key(t))
        require(r and r["km"] == t["km"] and r["common"] == t["common"]
                and r["measured"] == t["observed_gap"], "Unmatched wind comparisons")
        hours = r["common"]
        require(len(hours) == 3 and all(type(h) is int and 0 <= h <= 8 for h in hours)
                and (min(hours) >= 6) == (r["measured"] is not None), "Invalid observation coverage")
        p, q = r["predictions"], t["predicted_gap"]
        require((p["land"], p["land_offset"], p["station_hour"]) ==
                (q["raw"], q["offset"], q["station_hour"]), "Different shared baselines")
        merged = dict(p, direction=q["direction"], both=q["both"])
        yield dict(issue=r["init"][:10], start=r["start"], a=r["a"], b=r["b"], km=r["km"],
                   common=hours, observed=None if r["measured"] is None else gap(r["measured"]),
                   predictions={m: gap(merged[m]) for m in FORECASTS})


def panels(rebuild=False):
    design = Path(__file__).with_name("move_design.md").read_text(encoding="utf-8")
    require(sha256(design.encode()).hexdigest() == DESIGN, "Move design changed")
    # Read-only station holds and the same 14 original pilot receipts as both prior studies.
    xy, _, original, receipts = exposure.inputs(exposure.PILOT)
    if rebuild:
        grid.design()
        camps, _, sha = stability.panel(grid.ROOT / "panel.csv")
        stability.check_panel(grid.ROOT, sha)
        runs, files, _ = grid.read_pairs(grid.ROOT, xy, camps)
        issues = {init.isoformat() + "Z" for init in grid.ISSUES}
        autumn = [(f["file"], f["file_sha256"]) for f in files if f["init"] in issues]
        require(prospective.digest(autumn) == DOWNLOADS, "Different autumn forecast downloads")
        rows = grid.station_test(xy, original, runs)["decisions"]
        terrain = exposure.run()
    else:
        grids = frozen(grid.ROOT / f"report-{GRID[:16]}.json", GRID)
        require(grids["pilot"] == receipts, "Different grid pilot data")
        rows = grids["station"]["decisions"]
        terrain = frozen(exposure.ROOT / f"transfer-{TERRAIN[:20]}.json", TERRAIN)
    require(terrain["pilot"] == receipts, "Different terrain pilot data")
    require(len(rows) == 24, "Unexpected autumn panel")
    data = {}
    for name, study in terrain["studies"].items():
        paired = rows if name == "six" else [r for r in rows if "CABOPULMO" not in (r["a"], r["b"])]
        data[name] = list(join(paired, study["decisions"]))
    require(prospective.digest(data) == PANEL, "Station comparisons differ from the frozen replay")
    return data


def score(rows, origin, method, margin, minimum=6):
    """Signed gaps are A minus B. Positive savings mean less observed wind after moving."""
    require(origin in ORIGINS and method in METHODS and margin in MARGINS
            and minimum in (6, 8), "Unknown scenario")
    helped = hurt = tied = missed = no_order = missing = 0
    gains, losses, excess = [], [], []
    for row in rows:
        p = row["predictions"]
        usual = p["station_hour"]
        if not usual:
            no_order += 1
            continue
        # Starting at A means the benefit of switching to B is A minus B.
        sign = 1 if (usual < 0) == (origin == "favorite") else -1
        move = method == "switch" or (method != "stay" and sign * p[method] > margin)
        if min(row["common"]) < minimum:
            missing += 1
            continue
        benefit = sign * row["observed"]
        helped += move and benefit > 0
        hurt += move and benefit < 0
        tied += move and benefit == 0
        missed += not move and benefit > 0
        actual = benefit if move else 0
        gains.append(max(0, actual))
        losses.append(max(0, -actual))
        excess.append(max(0, benefit) - actual)
    n, moves = len(excess), helped + hurt + tied
    gain, loss = fsum(gains), fsum(losses)

    def average(total):
        return round(total / n, 4) if n else ""

    return dict(origin=origin, method=method, margin_mph=margin, possible=len(rows),
                no_order=no_order, missing=missing, n=n, moves=moves, helped=helped, hurt=hurt,
                tied=tied, missed=missed, gain_mph=average(gain), loss_mph=average(loss),
                net_mph=average(gain - loss), excess_mph=average(fsum(excess)),
                net_after_cost_mph=average(gain - loss - moves))


def groups(data):
    rows = data["six"]
    yield "all", rows, 6
    yield "complete", rows, 8
    yield "100km", [r for r in rows if r["km"] <= 100], 6
    yield "omit_cabo_pulmo", data["omit_cabo_pulmo"], 6
    for sector in ("north", "south"):
        yield sector, [r for r in rows if exposure.CENTERS[r["a"]] == sector], 6
    for issue in sorted({r["issue"] for r in rows}):
        yield issue, [r for r in rows if r["issue"] == issue], 6


def results(data):
    for group, rows, minimum in groups(data):
        for origin in ORIGINS:
            for margin in MARGINS:
                for method in METHODS:
                    yield dict(group=group, **score(rows, origin, method, margin, minimum))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Regenerate from the private source snapshots")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--csv", action="store_true", help="Print all aggregate results")
    action.add_argument("--save", action="store_true", help="Save a private replay report")
    args = parser.parse_args()
    data = panels(args.rebuild)
    table = list(results(data))
    if args.save:
        folder = grid.ROOT.parent / "move-v1"
        folder.mkdir(exist_ok=True)
        report = dict(design_sha256=DESIGN, reference_grid_sha256=GRID, reference_terrain_sha256=TERRAIN,
                      panel_sha256=PANEL, rebuilt=args.rebuild,
                      script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                      python=platform.python_version(), panels=data, results=table)
        raw = json.dumps(report, sort_keys=True, allow_nan=False, indent=2).encode()
        path = folder / ("report-" + sha256(raw).hexdigest()[:20] + ".json")
        grid.save_once(path, raw)
        print("Private report", path.name)
    if not args.csv:
        table = [r for r in table if r["group"] == "all" and r["margin_mph"] == 2]
    print(grid.table(table), end="")


if __name__ == "__main__":
    main()
