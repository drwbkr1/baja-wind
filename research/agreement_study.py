"""Check the travel limits of a fixed move across adjacent forecast receipts."""
import argparse
from datetime import datetime
import json
from math import floor, isclose
import subprocess

from collect import require
from evaluate import distance
from outlook import digest
from paired_errors import table
import repeat_study as repeat
from repeat_study import HERE, sites
from stability import save

PLAN = "268cdb31c703ab067f9e2c4b2298c0daf81c29ba3096bf7f6e96fb72e24e0a27"
HOURS = range(9,18)


def expected(home, away, km):
    """Use unrounded scores and test every whole km, independently of the browser."""
    test = repeat.compare(home, away, km)
    gain = test["gain"]
    minimum = max(1, floor(km+.5))
    roads = [d for d in range(minimum,1701) if test["wind"] and gain >= 15+.05*max(km,d)]
    extra = {h:test["hours"]-sum(t<h for t in away[0][2]) for h in HOURS}
    setups = [h for h in HOURS if test["wind"] and extra[h] >= len(home)]
    return dict(gain=gain, km=max(roads,default=None), setup=max(setups,default=None),
                low=extra[17], high=extra[9], extra=extra, wind=test["wind"])


def verify(row, moves, source, pool):
    key = tuple(row[k] for k in ("origin","index","scope","wait"))
    original = moves.pop(key)
    require(row["target"]==original["target"] and row["dates"]==original["dates"], "Changed drive")
    a,b = pool[row["origin"]], pool[row["target"]]
    km = distance((a["lat"],a["lon"]),(b["lat"],b["lon"]))
    require(row["added"]==floor(km+.5)+25, "Wrong detour")
    first = datetime.strptime(row["dates"][0],"%b %d, %Y").date()
    joint = row["joint"]
    checks = {}
    distances = {None,row["added"]}
    for name, offset in (("current",0),("previous",-1)):
        run = source["runs"][row["index"]+offset]
        home, away = (repeat.days(run,s,first) for s in (a,b))
        data = expected(home,away,km)
        view = joint[name]
        require(all(data[k]==view[k] for k in ("km","setup","low","high")) and
                isclose(data["gain"],view["gain"],abs_tol=1e-8) and
                data["wind"]==(view["miss"] is None), "Different limits")
        if data["km"] is not None:
            distances.update((data["km"],data["km"]+1))
        checks[name] = home,away,data
    current,previous = checks["current"][2], checks["previous"][2]
    require(current["wind"] and previous["wind"]==original["previous"]["pass"], "Changed basic test")
    shared = None
    if previous["wind"]:
        joint_km = None if None in (previous["km"],current["km"]) else min(previous["km"],current["km"])
        shared = dict(km=joint_km, setup=min(previous["setup"],current["setup"]))
    require(joint["shared"]==shared and not joint["setupMiss"] and not joint["distanceMiss"],
            "Incorrect combined cutoff")
    remaining = {(d,h) for d in distances for h in HOURS}
    for trial in row["trials"]:
        d,h = trial["km"],trial["hour"]
        require((d,h) in remaining, "Repeated or unexpected trial")
        remaining.remove((d,h))
        def passed(which):
            here,there,stats = checks[which]
            return repeat.compare(here,there,max(km,d or 0))["wind"] and stats["extra"][h] >= 5
        now = passed("current")
        require(trial["current"]==now and trial["both"]==(now and passed("previous")),
                "Travel check differs from hourly scores")
    require(not remaining, "Incomplete trials")


def summarize(rows):
    def counts(items):
        return len(items),len({(r["origin"],r["target"]) for r in items}),len({r["index"] for r in items})
    def prior_tighter(j,field):
        a,b = j["previous"][field],j["current"][field]
        return b is not None and (a is None or a<b)
    for scope in ("free","beach_all"):
        for wait in (False,True):
            group = [r for r in rows if r["scope"]==scope and r["wait"]==wait]
            both = [r for r in group if r["joint"]["shared"]]
            keys = dict(scope=scope, first_day=1+int(wait))
            for name,subset in [
                ("moves",group), ("agreed",both),
                ("setup_matters",[r for r in both if r["joint"]["shared"]["setup"]<17]),
                ("earlier_setup",[r for r in both if prior_tighter(r["joint"],"setup")]),
                ("shorter_road",[r for r in both if prior_tighter(r["joint"],"km")])]:
                keys[name], keys[name+"_drives"], keys[name+"_issues"] = counts(subset)
            for scenario,added,hour in (("direct",False,9),("later",False,15),
                                         ("detour",True,9),("both",True,15)):
                selected,kept,lost = [],[],[]
                for r in group:
                    km = r["added"] if added else None
                    test, = (t for t in r["trials"] if t["hour"]==hour and t["km"]==km)
                    if test["current"]:
                        selected.append(r)
                        if test["both"]:
                            kept.append(r)
                        elif r["joint"]["shared"]:
                            lost.append(r)
                out = dict(**keys,scenario=scenario)
                for name,subset in (("current",selected),("joint",kept),("lost_agreement",lost)):
                    out[name],out[name+"_drives"],out[name+"_issues"] = counts(subset)
                yield out


def run():
    require(digest((HERE/"agreement_design.md").read_text(encoding="utf8").encode())==PLAN,
            "Changed design")
    original, record = repeat.run()
    require(original==(HERE/"summary/repeat.csv").read_text(encoding="utf8"), "Changed original comparison")
    source,manifest = repeat.inputs()
    require(manifest==record["files"], "Different run receipts")
    pool = {s["id"]:s for s in source["sites"]}
    selected = [r for r in record["rows"] if r["kind"]=="move"]
    keys = ("origin","index","scope","wait")
    moves = {tuple(r[k] for k in keys):r for r in selected}
    payload = dict(sites=source["sites"],runs=source["runs"],
                   moves=[{k:r[k] for k in (*keys,"target","dates")} for r in selected])
    result = subprocess.run(["node","agreement_study.js"],cwd=HERE,input=json.dumps(payload).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=120)
    rows = json.loads(result.stdout)
    require(len(rows)==len(moves)==len(selected), "Changed move count")
    for r in rows:
        verify(r,moves,source,pool)
    require(not moves,"Unverified drive")
    files = ("agreement_study.js","agreement_study.py","repeat_study.py","repeat_study.js",
             "planner.js","wind.js","offer_study.py","evaluate.py","outlook.py","sites.py")
    report = dict(plan=PLAN,previous=record["plan"],roster=record["roster"],files=manifest,
                  receipts=record["receipts"],inputs={n:digest((HERE/n).read_bytes()) for n in files},
                  rows=rows)
    return table(list(summarize(rows))),report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    text,report = run()
    path = HERE/"summary"/"agreement.csv"
    if args.verify or (args.save and path.exists()):
        require(text==path.read_text(encoding="utf8"), "Different travel results")
    if args.save:
        if not path.exists():
            with path.open("x",encoding="utf8",newline="") as out:
                out.write(text)
        folder = sites.DATA/"experiments"/"agreement-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private evidence",save(folder,report).name)
    print(text,end="")
