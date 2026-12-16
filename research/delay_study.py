"""Stress a missed opening on archived forecasts. No network or browser decisions."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from collect import require
from outlook import digest
import stability
import warning_study as study

HERE = Path(__file__).resolve().parent
DESIGN = "589117a8615ff2720b036805f01e82d788ed5fae6f0617cf26ade0e9a9f50441"
REPORT = HERE / "summary" / "missed_check.csv"
H = study.H


def verify_detection(row, week):
    """Independently scan untreated valid hours after the skipped issue."""
    first = row.get("first")
    if first:
        target, days = row["target"], row["days"]
        offset = (row["reviewAt"]-row["init"])//H-24*days-17  # checked in study.audit
        for i in range(first["i"]+1, 2*days+2):
            windows, _ = study.independently_scan(week[0]["data"][target], week[i]["data"][target],
                                                   offset, days, i)
            if windows:
                expected, actual = windows[0], row.get("resumed", {})
                require(actual.get("i")==i and actual["type"]==expected["type"]
                        and actual["hours"]==[row["init"]+h*H for h in expected["leads"]]
                        and all(abs(actual[k]-expected[k])<1e-9 for k in ("before","after")),
                        "Incorrect first warning after missing a check")
                return
    require("resumed" not in row, "Unexpected recovery")


def lead(row, notice):
    return row["first"]["hours"][0] - row["init"] - H*(10+12*notice["i"])


def outcome(row):
    if "first" not in row:
        return "quiet"
    if not row["later"]:
        return "censored"
    if "resumed" not in row:
        return "none"
    first, other = row["first"], row["resumed"]
    if lead(row,other) <= 0:
        return "at_or_after"
    if first["type"]==other["type"] and first["hours"]==other["hours"]:
        return "same"
    return "overlap" if set(first["hours"]).intersection(other["hours"]) else "different"


def summarize(rows):
    table = []
    for days in (3,5):
        sample = [r for r in rows if r["days"]==days]
        for week in [None]+sorted({r["init"] for r in sample}):
            group = [r for r in sample if week is None or r["init"]==week]
            counts = dict(days=days,week="all" if week is None else
                          datetime.fromtimestamp(week/1000,timezone.utc).date().isoformat())
            warned = [r for r in group if "first" in r]
            later = [r for r in warned if r["later"]]
            early = [r for r in later if "resumed" in r and lead(r,r["resumed"])>0]
            for label, subset in (("plans",group),("warned",warned),("followup",later),("early",early)):
                study.count_group(counts,label,subset)
            counts["original_early"] = sum(lead(r,r["first"])>0 for r in warned)
            counts["next_check"] = sum("resumed" in r and r["resumed"]["i"]==r["first"]["i"]+1
                                       for r in later)
            for key in ("same","overlap","different","at_or_after","none","censored"):
                counts[key] = sum(outcome(r)==key for r in warned)
            require(counts["early"]==counts["same"]+counts["overlap"]+counts["different"] and
                    counts["followup"]==counts["early"]+counts["at_or_after"]+counts["none"],
                    "Inconsistent denominators")
            table.append(counts)
    return table


def run():
    require(digest((HERE/"delay_design.md").read_text(encoding="utf-8").encode())==DESIGN,
            "Study design changed")
    manifest, data, _ = study.inputs()
    manifest["extra"] = study.load_extra(data)
    manifest["design"] = DESIGN
    manifest["code"] = {k:digest((HERE/k).read_bytes()) for k in
                        ("warning_study.js","warning_study.py","delay_study.js","delay_study.py",
                         "wind.js","planner.js","stability.js")}
    result = subprocess.run(["node",str(HERE/"delay_study.js")],check=True,
                            stdout=subprocess.PIPE,timeout=120,input=json.dumps(data,allow_nan=False).encode())
    report = json.loads(result.stdout)
    weeks = {round(datetime.fromisoformat(w[0]["init"]).timestamp()*1000):w for w in data["weeks"]}
    roster = {s["id"]:s for s in data["sites"]}
    expected = {(t,k,n) for t in weeks for k in roster for n in (3,5)}
    require(len(expected)==368, "Incomplete study panel")
    for row in report["rows"]:
        key = row["init"], row["origin"], row["days"]
        require(key in expected,"Missing or repeated plan")
        expected.remove(key)
        study.audit(row, weeks[row["init"]], roster)
        verify_detection(row, weeks[row["init"]])
    require(not expected, "Missing plans")
    baseline = study.table(study.summarize(report["rows"])["plans"])
    require(baseline==(HERE/"summary"/"warning_plans.csv").read_text(encoding="utf-8"),
            "Regular schedule no longer reproduces original findings")
    return dict(**report, manifest=manifest, counts=summarize(report["rows"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--verify",action="store_true")
    action.add_argument("--csv",action="store_true")
    action.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    if args.save:
        folder = study.ROOT.parent/"delay-v1"
        folder.mkdir(parents=True,exist_ok=True)
        print("Private report",stability.save(folder,report).name)
    if args.verify:
        require(REPORT.read_text(encoding="utf-8")==study.table(report["counts"]), "Changed results")
    print(study.table([r for r in report["counts"] if args.csv or r["week"]=="all"]),end="")


if __name__=="__main__":
    main()
