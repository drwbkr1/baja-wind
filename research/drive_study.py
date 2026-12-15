"""Offline replay of alternate drives in the autumn development sample."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import subprocess

from collect import require
from outlook import digest
import sites
import stability

DESIGN = "45ae3e22d5f7314dde81156dc5ed9856c0cc15580c72ef32fd85627997c4ae56"
FOLLOWUP = "65d765391719482600e68bfe0de6be22e70afae074a8655483fe1eafa415d75f"
SNAPSHOT = "c2be2399f5206b670fddf4c398a0b62774ad502eb3e63b14dc9ad85b484d6c35"
REVIEW = sites.DATA/"review"/"campsites-access-20261215.csv"
OUTPUT = sites.DATA/"experiments"/"drive-v1"
RADII = [100, 200]
TESTS = [[50, 12], [0, 12], [100, 12], [50, 15]]
FIELDS = ("week_utc", "starts", "radius_km", "extra_km", "setup", "origins", "watch", "stay", "move",
          "another", "another_cell", "lead_pass", "lead_repeat", "lead_warning", "other_pass",
          "other_repeat", "other_warning", "distinct_cell", "closer", "only_other", "only_repeat",
          "other_net_hours", "recheck_net_hours", "recheck_road_only", "triples")
PAIRED = ("week_utc", "starts", "radius_km", "lead_extra_km", "other_extra_km", "lead_short",
          "with_another", "other_pass", "other_repeat", "other_warning", "triples")


def inputs():
    design = Path(__file__).with_name("drive_design.md").read_text(encoding="utf-8")
    require(digest(design.encode())==DESIGN, "Drive design changed")
    followup = Path(__file__).with_name("drive_followup.md").read_text(encoding="utf-8")
    require(digest(followup.encode())==FOLLOWUP, "Follow-up design changed")
    source, data = stability.prepare(stability.ROOT)
    require(not source["omitted_weeks"] and len(data["weeks"])==8, "All eight weeks required")
    review = digest(REVIEW.read_bytes())
    snapshot = digest(json.dumps([source["panel_sha256"], review, source["issues"]], sort_keys=True).encode())
    require(snapshot==SNAPSHOT, "Input differs from original review and forecast receipts")
    revised = stability.reviewed_panel(data["sites"], REVIEW)
    require(digest(REVIEW.read_bytes())==review, "Review changed during load")
    eligible = [s for s in revised if s["review"]=="check_local"]
    require(len(revised)==24 and len(eligible)==23, "Unexpected panel size")
    for week in data["weeks"]:
        for issue in week:
            issue["data"] = {s["id"]:issue["data"][s["id"]] for s in eligible}
    names = ("drive_study.py", "drive_study.js", "drive_design.md", "drive_followup.md")
    code = {name:digest(Path(__file__).with_name(name).read_bytes()) for name in names}
    return dict(source=source, reviewed_sha256=review, design_sha256=DESIGN, code_sha256=code,
                followup_sha256=FOLLOWUP, snapshot_sha256=snapshot), dict(sites=eligible, weeks=data["weeks"])


def run():
    manifest, data = inputs()
    result = subprocess.run(["node", str(Path(__file__).with_suffix(".js"))],
                            input=json.dumps(data, allow_nan=False).encode(), capture_output=True,
                            check=True, timeout=120)
    report = json.loads(result.stdout)
    require(report["scenarios"]==TESTS and report["radii"]==RADII and report["delay"]==10,
            "Changed comparison settings")
    expected = {(w[i]["init"], s["id"], radius) for w in data["weeks"] for i in (0, 2, 4, 6)
                for s in data["sites"] for radius in RADII}
    rows = report["rows"]
    observed = {(r["init"].replace(".000Z", "Z"), r["origin"], r["radius"]) for r in rows}
    require(len(rows)==len(expected) and observed==expected, "Missing or duplicate start")
    report["manifest"] = manifest
    return report


def classify(row, case):
    """One opening contributes at most one alternative, regardless of how many qualify."""
    kind, drives = row["kind"], case["drives"]
    require(kind in ("stay", "watch", "move") and (kind=="move")==bool(drives),
            "Inconsistent opening move")
    counts = dict.fromkeys(FIELDS[5:-1], 0)
    counts["origins"] = counts[kind] = 1
    passing = [d for d in drives[1:] if d["pass"]]
    chosen = min(passing, key=lambda d:d["direct"], default=None)
    require(case["selected"]==(chosen["id"] if chosen else None), "Wrong alternate drive")
    require(len({d["id"] for d in drives})==len(drives), "Duplicate drive")
    for d in drives:
        require(d["cell"]!=row["homeCell"] and d["id"]!=row["origin"], "Same origin or cell")
        require(d["pass"]==(not d["misses"]), "Inconsistent trip result")
        selected = d is chosen or d is drives[0]
        require(("update" in d)==(d["pass"] and selected), "Missing or extra recheck")
        if "update" in d:
            require(d["update"]["pass"]==(not d["update"]["misses"]), "Inconsistent recheck")
    if not drives:
        return counts, None
    lead = drives[0]
    counts["another"] = len(drives)>1
    counts["another_cell"] = any(d["cell"]!=lead["cell"] for d in drives[1:])
    for label, drive in (("lead", lead), ("other", chosen)):
        if drive and drive["pass"]:
            counts[label+"_pass"] = 1
            counts[label+"_repeat"] = drive["update"]["pass"]
            counts[label+"_warning"] = drive["update"]["review"]
    if not chosen:
        return counts, None
    counts["distinct_cell"] = chosen["cell"]!=lead["cell"]
    counts["closer"] = lead["direct"]-chosen["direct"]>10
    counts["only_other"] = not lead["pass"]
    counts["only_repeat"] = not lead["pass"] and chosen["update"]["pass"]
    counts["other_net_hours"] = chosen["net"]
    counts["recheck_net_hours"] = chosen["update"]["net"]
    counts["recheck_road_only"] = chosen["update"]["misses"]==["road"]
    return counts, (row["homeCell"], lead["cell"], chosen["cell"])


def comparisons(row, paired):
    """Pair assumptions inside one opening, never across issues or radii."""
    require([[c["extra"],c["hour"]] for c in row["comparisons"]]==TESTS, "Missing travel case")
    noon = {}
    candidates = None
    for case in row["comparisons"]:
        order = [(d["id"],d["cell"],d["direct"]) for d in case["drives"]]
        require(candidates is None or order==candidates, "Different drives across travel cases")
        candidates = order
        counts, triple = classify(row, case)
        if not paired:
            yield (case["extra"],case["hour"]), counts, triple
        elif case["hour"]==12:
            noon[case["extra"]] = counts, triple
    for lead_km, (lead, _) in noon.items():
        for other_km, (other, triple) in noon.items():
            short = lead["move"] and not lead["lead_pass"]
            counts = dict(lead_short=short, with_another=short and lead["another"])
            for field in ("other_pass", "other_repeat", "other_warning"):
                counts[field] = short and other[field]
            yield (lead_km, other_km), counts, triple if short else None


def weekly(rows, paired=False):
    fields = PAIRED if paired else FIELDS
    counts = defaultdict(lambda:dict.fromkeys(fields[5:-1], 0))
    origins = defaultdict(set)
    cells = defaultdict(set)
    for row in rows:
        start = datetime.fromisoformat(row["init"])
        require(datetime.fromisoformat(row["next"])==start+timedelta(hours=12), "Wrong follow-up")
        week = (start.date()-timedelta(days=start.weekday())).isoformat()
        group = "mon" if not start.weekday() else "tue-thu"
        for settings, indicators, triple in comparisons(row, paired):
            key = week, group, row["radius"], *settings
            source = (start, row["origin"])
            require(source not in origins[key], "Repeated starting camp and issue")
            origins[key].add(source)
            for field, value in indicators.items():
                counts[key][field] += value
            if triple:
                cells[key].add(triple)
    require(len(counts)==8*2*len(RADII)*(9 if paired else len(TESTS)), "Incomplete set of week totals")
    for key, values in sorted(counts.items()):
        require(len(origins[key])==(23 if key[1]=="mon" else 69), "Incomplete opening group")
        yield dict(zip(fields[:5], key), **values, triples=len(cells[key]))


def table(rows, fields=FIELDS):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--save", action="store_true", help="Save only a private report")
    actions.add_argument("--paired", action="store_true", help="Print the unequal detour follow-up")
    args = parser.parse_args()
    report = run()
    summary = list(weekly(report["rows"]))
    paired = list(weekly(report["rows"], paired=True))
    if args.save:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        print("Private report", stability.save(OUTPUT, report).name)
    elif args.paired:
        print(table(paired, PAIRED), end="")
    else:
        print(table(summary), end="")


if __name__=="__main__":
    main()
