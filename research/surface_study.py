"""Surface sensitivity of the fixed December beach decisions, including gaps."""
import argparse
from pathlib import Path

from collect import require
from outlook import digest
from paired_errors import table
import reach_study as reach
import sites
from stability import save
import surface_layer as s

PLAN = "7d0417955a036b24bf0d9a6b2f6b25968499e26992e8f387071ae915307f71e1"
HERE = Path(__file__).resolve().parent


def compare(row, paths):
    """Reproduce browser choices by minimizing over every retained result."""
    case = {k:row[k] for k in ("scope","index","origin","target","limit")}
    if isinstance(paths,str):
        require(row["surface"] is None and row["values"][0]==paths,"Missing link treated as a trip")
        return dict(case,status=paths)
    limit = row["limit"]*s.KM
    def pick(maximum):
        return min((v for v in paths if v[0]<=maximum),
                   key=lambda v:(v[1],v[0],v[2]), default=None)
    shortest = min(paths)
    chosen = pick(limit+s.KM-1)
    exact = pick(limit)
    if chosen is None:
        require(row["surface"] is None,"Over-limit surface comparison")
        return dict(case,status="over")
    expected = dict(shortest=shortest,least=chosen,rounded=chosen[0]>limit,shortRounded=shortest[0]>limit)
    require(row["surface"]==expected,"Different surface choice")
    less = shortest[1]-chosen[1]
    extra = chosen[2]-shortest[2]
    return dict(case,status="fits",shortest=shortest,least=chosen,exact=exact,
                reduced=less>=s.KM,more_unknown=extra>=s.KM,combined_lower=less-extra>=s.KM,
                rounding_loss=exact is None,rounding_change=exact is not None and exact!=chosen)


def summarize(rows, scope):
    group = [r for r in rows if r["scope"]==scope]
    counts = {key:sum(r["status"]==key for r in group)
              for key in ("fits","over","endpoint","disconnected")}
    require(sum(counts.values())==len(group),"Incomplete map classification")
    fits = [r for r in group if r["status"]=="fits"]
    reduced = [r for r in fits if r["reduced"]]
    def drives(records):
        return len({(r["origin"],r["target"]) for r in records})
    def issues(records):
        return len({r["index"] for r in records})
    return dict(scope=scope,moves=len(group),drives=drives(group),issues=issues(group),**counts,
                fit_drives=drives(fits),fit_issues=issues(fits),
                reduced=len(reduced),reduced_drives=drives(reduced),reduced_issues=issues(reduced),
                more_unknown=sum(r["more_unknown"] for r in reduced),
                combined_lower=sum(r["combined_lower"] for r in reduced),
                rounding_loss=sum(r["rounding_loss"] for r in fits),
                rounding_change=sum(r["rounding_change"] for r in fits))


def run():
    require(digest((HERE/"surface_design.md").read_text(encoding="utf8").encode())==PLAN, "Changed design")
    roster = reach.repeat.inputs()[0]["sites"]
    data = s.read(sites.ROOT,roster)
    text, original = reach.run(data["links"])
    require(text==(HERE/"summary/reach.csv").read_text(encoding="utf8"),"Different original trips")
    rows = [compare(r,data["links"][r["origin"]+"|"+r["target"]])
            for r in original["rows"] if r["scope"]!="backup"]
    summary = [summarize(rows,scope) for scope in ("beach","beach_all")]
    files = ["surface_layer.py","surface_study.py","rnc_network.py","rnc_verify.py",
             "reach_study.py","reach_study.js","planner.js","wind.js"]
    report = dict(plan=PLAN,baseline=original["plan"],roster=data["roster"],source=data["source"],
                  surface=digest(s.encode(data)),credit=data["credit"],forecasts=original["manifest"],
                  inputs={k:digest((HERE/k).read_bytes()) for k in files},rows=rows)
    return table(summary),report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    text,report = run()
    path = HERE/"summary"/"surfaces.csv"
    if args.verify or (args.save and path.exists()):
        require(path.read_text(encoding="utf8")==text,"Different surface results")
    if args.save:
        if not path.exists():
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(text)
        folder = sites.DATA/"experiments"/"surfaces-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private comparison",save(folder,report).name)
    print(text,end="")
