"""Historical completion bounds for the fixed December archive, independent of live receipts."""
import argparse
from datetime import datetime, timedelta
import json
from statistics import median

from collect import require
from early_wind import active
from morning import CUTS
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, inputs, offset, stamp
from sites import DATA

SOURCE = "6fa59436edd1c025a124a9d8a7870c1e89df0618a2ab6c6fe844a4e67cff8c33"


def bounds(runs, reports):
    # Logged process completion bounds the replacement from above. Its
    # timestamp is not the file's modification time or a browser receipt.
    by_issue = {r["init"]:r for r in reports}
    require(len(by_issue) == len(reports), "Duplicate report")
    completed = {}
    delays = []
    for file in runs:
        if not file:
            continue
        init = file["init"]
        require(init in by_issue, "Missing build report")
        row = by_issue.pop(init)
        require(row["fetched"] == file["fetched"] and row["sites"] == len(file["data"]) == 62 and
                row["hours"] == file["hours"] == 216 and row["exit_code"] == 0, "Mismatched report")
        finish = datetime.strptime(row["reported"],"%Y-%m-%dT%H:%M:%S.%fZ")
        delay = finish-stamp(file["fetched"])
        require(delay >= timedelta(0) and not delay.microseconds % 1000, "Bad finish time")
        delays.append(delay // timedelta(milliseconds=1))
        completed[init] = finish
    require(delays and not by_issue, "Unexpected reports")
    return completed, delays


def openings(runs, completed, hour, minute):
    counts = dict(evenings=0,received=0,reported=0)
    margins = []
    for day in range(18,29):
        for state in ("BC","BCS"):
            midnight = datetime(2026,12,day+1)+offset({"state":state})
            evening, morning = midnight-4*HOUR, midnight+timedelta(hours=hour,minutes=minute)
            saved = active(runs,evening)
            if not saved or completed[saved["init"]] > evening:
                continue
            counts["evenings"] += 1
            update = active(runs,morning)
            if not update or update["init"] <= saved["init"]:
                continue
            counts["received"] += 1
            margin = morning-completed[update["init"]]
            if margin >= timedelta(0):
                counts["reported"] += 1
                margins.append(margin // timedelta(milliseconds=1))
    return dict(**counts,min_margin_ms=min(margins,default=None))


def run():
    raw = (DATA/"experiments"/"atlas-build-v1"/"reports.json").read_bytes()
    require(digest(raw) == SOURCE,"Changed report extract")
    runs = inputs()[0]["runs"]
    completed, delays = bounds(runs,json.loads(raw))
    print(len(delays),"successful reports from",len(runs),"scheduled issues")
    print("Milliseconds from final receipt stamp to result log",
          "min",min(delays),"median",median(delays),"max",max(delays))
    return table([dict(local=label,**openings(runs,completed,*cut)) for label,cut in CUTS.items()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text = run()
    if args.verify:
        require(text == (HERE/"summary"/"build_bounds.csv").read_text(encoding="utf8"),"Changed results")
    print(text,end="")
