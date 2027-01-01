"""Historical, exact-issue wind and gust inputs for the better-days experiment."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import sqlite3

import acquire
import collect
from collect import require
from drive_update import HERE, DAY, lh, two
import prospective
import start_update as update

DESIGN = "0cefe59983ced496ef9af0e2867710ea49807ce0d8556ffc8df6c3612724df32"
ROOT = lh.ROOT.parent/"better-days-v1"
INBOX = ROOT/"forecasts"
EXTRA = tuple(sorted((*lh.EXTENSION,*(w+DAY for w in two.TEST))))
RECEIPTS = "b5697a3775ee25cb592030918ecc22e25ec92695e89601a3c2af4acd405e727c"


def check_design():
    require(sha256((HERE/"better_days_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Better days design changed")


def request(xy,issue):
    require(issue in EXTRA and issue+7*DAY<prospective.FIRST and
            prospective.digest(xy)==prospective.STATIONS,"Outside approved historical station panel")
    name,prior = (lh if issue in lh.EXTENSION else update).request(xy,issue)
    panel = {k:dict(lat=xy[k][0],lon=xy[k][1]) for k in sorted(lh.SECTORS)}
    url = collect.forecast_url(issue,panel)
    require(url==prior.replace("wind_direction_10m","wind_direction_10m%2Cwind_gusts_10m"),
            "Only gusts may be added to the original forecast request")
    return name,url,panel


def verify_grid(data,issue,order):
    payload = json.loads(data)
    grids = lh.validate(payload,issue,order)
    for k in lh.SECTORS:
        p = payload[order.index(k)]
        gust = grids[k]["wind_gusts_10m"]
        require(p["hourly_units"]["wind_gusts_10m"]=="km/h" and len(gust)==168 and
                all((i==0 and g is None) or type(g) in (float,int) and 0<=g<=500
                    for i,g in enumerate(gust)),"Bad historical gust field")
    return grids


def acquire_missing():
    check_design()
    with closing(sqlite3.connect((collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        xy = prospective.locations(db)
        require(not set(collect.holds(db)) & set(xy),"Station hold")
    INBOX.mkdir(parents=True,exist_ok=True)
    lock = INBOX/"design.json"
    if not lock.exists():
        with lock.open("x",encoding="utf8") as stream:
            json.dump(dict(design=DESIGN,recorded=datetime.now(timezone.utc).isoformat()),stream)
    require(json.loads(lock.read_bytes())["design"]==DESIGN,"Earlier design changed")
    for issue in EXTRA:
        name,url,panel = request(xy,issue)
        data = acquire.capture(INBOX,name,url)
        collect.parse_run(data,issue,panel)
        verify_grid(data,issue,list(panel))
    print("Captured seven historical station issues. Awaiting original series comparison.")


def load(xy,pilot):
    check_design()
    design = json.loads((INBOX/"design.json").read_bytes())
    records = [json.loads(line) for line in (INBOX/"manifest.jsonl").read_text().splitlines()]
    require(design["design"]==DESIGN and len(records)==len(EXTRA)==7,"Missing gust receipts")
    start = lh.timestamp(design["recorded"])
    grids = {}
    for issue in EXTRA:
        name,url,panel = request(xy,issue)
        r, = (r for r in records if r["file"]==name)
        raw = (INBOX/name).read_bytes()
        require(r["url"]==url and len(raw)==r["bytes"] and r["sha256"]==sha256(raw).hexdigest() and
                start<=lh.timestamp(r["fetched_utc"]),"Changed issue or receipt")
        collect.parse_run(raw,issue,panel)
        grid = verify_grid(raw,issue,list(panel))
        original = ((lh if issue in lh.EXTENSION else update).ROOT/name).read_bytes()
        prior = lh.validate(json.loads(original),issue,list(panel))
        require(all(grid[k][field]==prior[k][field] for k in prior for field in prior[k]),
                "Historical series disagree")
        grids[issue] = grid
    for issue in lh.ISSUES:
        name = issue.strftime("ifs_%Y%m%d_00.json")
        raw = (lh.study.PILOT/name).read_bytes()
        require(sha256(raw).hexdigest()==pilot[name]["sha256"],"Pilot changed")
        grids[issue] = verify_grid(raw,issue,acquire.PILOT+acquire.AIRPORTS)
    require(len(grids)==10,"Expected both issues in every week")
    fingerprint = two.digest([design,sorted(records,key=lambda r:r["file"])])
    require(fingerprint==RECEIPTS,"Changed historical inputs")
    return grids,fingerprint


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture",action="store_true")
    args = parser.parse_args()
    if args.capture:
        acquire_missing()
    xy,receipts,_,_ = lh.sources()
    grids,fingerprint = load(xy,receipts)
    print(len(grids),"issues with matching forecasts",fingerprint)
