"""Offline paired beach searches. Private rosters, public grouped counts."""
import argparse
import json
from pathlib import Path
import subprocess

import beach_change as beach
from collect import require
from evaluate import distance
from offer_study import scores, compare
from outlook import digest
from paired_errors import table
import sites
from stability import save

HERE = Path(__file__).resolve().parent
REVIEW = sites.DATA/"review"/"fees-20261216"
DESIGN = "aad48bb90c1cee6e053fdcd67dc7857f0b031c4aeae386424c2adc798050dea7"
OLD = ("f3a0c50789eaa75e5ae50b51d30f9e9bd78b95827c812f328025805ac4ae247f", beach.HASHES["after"][1])
NEW = ("741c424d646297afe31e6354366ea01e0698e4bce1b0bb276da3950fd25aced9",
       "cb89b88170b6208258072a422c05a4823488fdf04bb03c565e0f35d6f86d5aeb")
DIRECTIONS = ("either","north","south")


def gulf(s):
    return s["state"]=="BC" and s["coast"]=="Gulf"


def inputs():
    design = (HERE/"gulf_design.md").read_text(encoding="utf8")
    require(digest(design.encode())==DESIGN,"Changed design")
    old,first = beach.verified_pair(REVIEW/"before"/"campsites.csv",sites.ROOT,OLD)
    folder = REVIEW/"sites"
    new,last = beach.verified_pair(folder/"campsites.csv",folder,NEW)
    require(len(old)==60 and len(new)==62 and new[:len(old)]==old,"Earlier camps changed")
    require(first["init"]==last["init"] and first["fetched"]<last["fetched"],"Different issue or receipt order")
    require(all(last["data"][k]==g for k,g in first["data"].items()),"Earlier forecast changed")
    require(all(gulf(s) and s["fee_status"]=="paid" and s["shore"]=="beach" and beach.eligible(s)
                for s in new[len(old):]),"Unexpected addition")
    return dict(before=dict(sites=old,run=first),after=dict(sites=new,run=last))


def independent(origin, candidates, daily, row):
    """Rank a prefiltered pool independently using the original hourly series."""
    key = row["origin"]
    dates = slice(row["start"]-1,row["end"])
    def estimate(k):
        s,km = candidates[k]
        north = s["lat"]-origin["lat"]
        back = (row["direction"]=="north" and north<-.1 or row["direction"]=="south" and north>.1)
        return compare(daily[key][dates],daily[k][dates],km,backtrack=back)
    values = {k:estimate(k) for k in candidates}
    choices = sorted(values,key=lambda k:(not values[k]["wind"],-values[k]["rank"],
                     not candidates[k][0]["fee_status"].startswith("free_"),values[k]["km"],k))
    best = values[choices[0]] if choices else None
    move = bool(best and best["wind"])
    return dict(kind="move" if move else "stay" if best else "watch",choices=choices,
                target=choices[0] if move else key,noon=move and best["noon"],afternoon=move and best["afternoon"])


def check(rows, before, after):
    old = {s["id"] for s in before["sites"] if beach.eligible(s)}
    by_id = {s["id"]:s for s in after["sites"] if beach.eligible(s)}
    require(len(old)==30 and len(by_id)==32 and sum(gulf(by_id[k]) for k in old)==4,"Starts changed")
    run = after["run"]
    cells = {k:(g["lat"],g["lon"]) for k,g in run["data"].items()}
    daily = {k:scores(s,run) for k,s in by_id.items()}
    expected = {(k,i,j,d) for k,s in by_id.items() for d in (DIRECTIONS if gulf(s) else ("either",))
                for i in range(1,7) for j in range(i+1,8)}
    xy = lambda s:(s["lat"],s["lon"])
    for row in rows:
        key = row["origin"]
        case = (key,row["start"],row["end"],row["direction"])
        require(case in expected,"Duplicate or unexpected comparison")
        expected.remove(case)
        origin = by_id[key]
        local = {}
        for k,s in by_id.items():
            km = distance(xy(s),xy(origin))
            if km<=100 and cells[k]!=cells[key]:
                local[k] = (s,km)
        all_beach = {k:v for k,v in local.items() if v[0]["shore"]=="beach"}
        cases = dict(expanded=all_beach)
        if key in old:
            cases["corrected"] = {k:v for k,v in all_beach.items() if k in old}
            cases["legacy"] = {k:v for k,v in local.items() if k in old and v[0]["fee_status"].startswith("free_")}
            cases["free"] = {k:v for k,v in all_beach.items() if k in cases["legacy"]}
        for case,pool in cases.items():
            require(row[case]==independent(origin,pool,daily,row),"Scope, order, decision or setup mismatch")
    require(not expected,"Incomplete replay")
    return old,by_id,cells


def counts(rows, case, previous, by_id, cells):
    plans = [r[case] for r in rows]
    moves = [p for p in plans if p["kind"]=="move"]
    fees = [by_id[p["target"]]["fee_status"] for p in moves]
    pairs = {(r["origin"],k) for r in rows for k in r[case]["choices"]}
    result = dict(starts=len({r["origin"] for r in rows}), searches=len(rows),
                  choices=len(pairs), same_coast=sum(by_id[a]["coast"]==by_id[b]["coast"] for a,b in pairs),
                  points=len({(a,cells[b]) for a,b in pairs}),
                  watches=sum(p["kind"]=="watch" for p in plans), stays=sum(p["kind"]=="stay" for p in plans),
                  moves=len(moves), paid=fees.count("paid"), uncertain=sum(f in ("variable","unknown") for f in fees),
                  drives=len({(r["origin"],r[case]["target"]) for r in rows if r[case]["kind"]=="move"}),
                  noon=sum(p["noon"] for p in moves), afternoon=sum(p["afternoon"] for p in moves))
    changes = dict(comparison_added=0,comparison_lost=0,lead_changed=0,move_added=0,move_lost=0)
    if previous:
        for row in rows:
            a,b = row[previous],row[case]
            changes["comparison_added"] += a["kind"]=="watch" and b["kind"]!="watch"
            changes["comparison_lost"] += a["kind"]!="watch" and b["kind"]=="watch"
            changes["lead_changed"] += bool(a["choices"] and b["choices"] and a["choices"][0]!=b["choices"][0])
            changes["move_added"] += a["kind"]!="move" and b["kind"]=="move"
            changes["move_lost"] += a["kind"]=="move" and b["kind"]!="move"
    return {**result,**(changes if previous else dict.fromkeys(changes,""))}


def summarize(rows, old, by_id, cells):
    for group,keys in (("original",old),("BC_Gulf",{k for k in old if gulf(by_id[k])}),("added",by_id.keys()-old)):
        stages = ("expanded",) if group=="added" else ("legacy","corrected","expanded","free")
        for direction in (("either",) if group=="original" else DIRECTIONS):
            sample = [r for r in rows if r["origin"] in keys and r["direction"]==direction]
            for period,subset in (("first_five",[r for r in sample if (r["start"],r["end"])==(1,5)]),
                                 ("all_windows",sample)):
                for case in stages:
                    previous = {"corrected":"legacy","expanded":"corrected"}.get(case) if group!="added" else None
                    yield dict(group=group,direction=direction,period=period,case=case,
                               **counts(subset,case,previous,by_id,cells))


def replay(source):
    out = subprocess.run(["node","gulf_study.js"],cwd=HERE,check=True,input=json.dumps(source).encode(),
                         stdout=subprocess.PIPE,timeout=120)
    rows = json.loads(out.stdout)
    result = table(list(summarize(rows,*check(rows,**source))))
    return result,rows


def report(archive=False):
    result,rows = replay(inputs())
    if archive:
        save(REVIEW,dict(design=DESIGN,before=OLD,after=NEW,rows=rows))
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--archive",action="store_true",help="preserve private case-level output")
    args = parser.parse_args()
    output = report(args.archive)
    if args.verify:
        require((HERE/"summary"/"gulf.csv").read_text(encoding="utf8")==output,"Different counts")
    print(output,end="")
