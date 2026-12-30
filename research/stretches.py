"""Uninterrupted outdoor time in the autumn drive replay. Runs offline."""
import argparse
from itertools import groupby

from collect import require
import lead_study as lead
from lead_study import HERE, digest, stability, table

DESIGN = "c57c9b81f355892cdf2255f670382e441670455e3adac3f44a7e61109ee1a71f"
REPORT = HERE/"summary"/"stretches.csv"
ROOT = lead.drive_study.OUTPUT.parent/"stretches-v1"


def runs(hours):
    """Separate non-adjacent hours. The hour minus its index is constant in a stretch."""
    require(hours==sorted(set(hours)) and all(type(h) is int and 9<=h<17 for h in hours),
            "Invalid local slots")
    return [[h for _,h in chunk] for _,chunk in groupby(enumerate(hours),lambda item:item[1]-item[0])]


def column(hours,start):
    slots = [h for h in hours if h>=start]
    best = max(runs(slots),key=len,default=None)
    longest = dict(start=best[0],end=best[-1]+1) if best else None
    return {"from":start,"slots":slots,"longest":longest}


def audit(pair,setup,reference,dates):
    """Match the atlas slots and exact earliest longest interval to the hourly reconstruction."""
    here,away = pair
    rows = [dict(date=date,stay=column(a[2],9),move=column(b[2],setup if i==0 else 9))
            for i,(date,a,b) in enumerate(zip(dates,here,away,strict=True))]
    def count(side):
        return sum(any(h+1 in r[side]["slots"] for h in r[side]["slots"]) for r in rows)
    n = count("move")
    require(reference==dict(rows=rows,stay=count("stay"),low=n,high=n,unknown=False),
            "Atlas stretches disagree with hourly reconstruction")


def contrast(comparison,length):
    """Each date counts once. Separately keep all hours in qualifying stretches."""
    def tally(row,side):
        return sum(len(g) for g in runs(row[side]["slots"]) if len(g)>=length)
    dates = [(tally(r,"stay"),tally(r,"move")) for r in comparison["rows"]]
    added = sum(a==0 and b>0 for a,b in dates)
    lost = sum(b==0 and a>0 for a,b in dates)
    return dict(days=added-lost,added=added,lost=lost,hours=sum(b-a for a,b in dates))


def comparison(rows,summary,length):
    fields = ("days","week","setup","road","openings","proposed","passed","pairs","cell_pairs")
    out = {k:summary[k] for k in fields}
    out.update(min_hours=length)
    out.update(dict.fromkeys(("more","equal","fewer","dates_added","dates_lost","swap","more_hours",
                              "ahead_without_more","next_both","next_days_only","next_pass_only",
                              "next_neither","next_review"),0))
    count = 0
    for r in rows:
        if r["days"]!=out["days"] or out["week"] not in ("all",r["week"]):
            continue
        for t in r.get("tests",[]):
            if not (t["pass"] and t["hour"]==out["setup"] and bool(t["km"])==(out["road"]=="plus50")):
                continue
            count += 1
            first = contrast(t["opening"],length)
            diff = first["days"]
            out["more" if diff>0 else "fewer" if diff<0 else "equal"] += 1
            out["dates_added"] += first["added"]
            out["dates_lost"] += first["lost"]
            out["swap"] += diff==0 and first["added"]>0
            out["more_hours"] += first["hours"]>0
            out["ahead_without_more"] += diff<=0 and t["first"]["earlyLead"]==r["dates"][0]
            if diff<=0:
                continue
            update = t["update"]
            days = contrast(update["following"],length)["days"]>0
            if update["pass"]:
                out["next_both" if days else "next_pass_only"] += 1
            else:
                out["next_days_only" if days else "next_neither"] += 1
            out["next_review"] += update["review"]
    require(count==out["passed"],"Passed-drive denominator changed")
    return out


def run():
    require(digest((HERE/"stretches_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed design")
    report = lead.run(audit)
    require(lead.REPORT.read_text(encoding="utf8")==table(report["counts"]),"Prior results changed")
    report.update(stretches_design=DESIGN,stretches_code=digest((HERE/"stretches.py").read_bytes()),
                  stretches=[comparison(report["rows"],summary,length)
                             for summary in report["counts"] for length in (2,3)])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    data = table(report["stretches"])
    if args.verify or (args.save and REPORT.exists()):
        require(REPORT.read_text(encoding="utf8")==data,"Changed stretches table")
    if args.save:
        if not REPORT.exists():
            with REPORT.open("x",encoding="utf8",newline="") as stream:
                stream.write(data)
        ROOT.mkdir(exist_ok=True,parents=True)
        print("Private report",stability.save(ROOT,report).name)
    print(table([r for r in report["stretches"] if r["week"]=="all" and
                 (r["setup"]==12 or r["road"]=="direct" and r["min_hours"]==2)]),end="")


if __name__=="__main__":
    main()
