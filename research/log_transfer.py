"""Replay synthetic exports from the eight published WindLog versions through Stage 151."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import checkins

HERE = Path(__file__).resolve().parent
TABLE = HERE/"summary"/"log_transfer.csv"
DESIGN = "03ef2cb45479cfcdbcf6e8794ae264282455e882458667dc5e1e7a48086d9995"
COMMITS = (
    "f3aae9502b6e966b426543002a8363ec0ec3d421",
    "073973f589badca4e2180131bdf181edfd43bc3d",
    "04df79e258f97ecdbd1e48917a4e18ec76e1780e",
    "349757da40b9c2ad8b93ab03ece2440d49126ea0",
    "5c99e39e9f52e5240371e3a595b9640134f0a4fc",
    "4ee7f4eaddcaf7e873f1eb7be56a5c4abe6493a9",
    "25b1d7478fa588f059a47d230684c8c8129714ec",
    "c70e85dac22aa4c80a13de36404028b606969831",
)


def require(ok):
    if not ok:
        raise ValueError("Check the transfer replay and the pinned source revisions")


def verify(commit,replay):
    i = COMMITS.index(commit)
    n = 4 if i>=2 else 2
    original = replay["source"]
    copies = replay["copies"]
    require(len(original)==14*n and len(copies)==2 and all(rows==original for rows in copies))
    unique = checkins.unique_reports([dict(version=1,rows=rows) for rows in [original,*copies]])
    require(unique==original)
    scenarios = {8:"active",9:"active",17:"missing",18:"failed",19:"previous",20:"late",21:"conflict"}
    times = Counter()
    for r in unique:
        t = checkins.utc(r["recorded"])
        state = r["camp"]["state"]
        offset = 8 if state=="BC" and t.hour>=9 else 7
        require(t.date().isoformat()=="2026-11-01" and r["match"]==scenarios[t.hour])
        require(r["localHour"]==(t.hour-offset)%24 and r["offset"]==f"GMT-{offset}")
        require(("reason" in r)==(i>=6 and t.minute==47))
        require(("meter" in r)==(i>=3 and t.minute==47))
        require(("meterExposure" in r)==(i>=7 and t.minute==47))
        require((r["wind"] is not None)==(t.hour in (8,9,19)))
        if r["wind"]:
            f = r["wind"]
            require(checkins.utc(f["init"]).hour==0 and checkins.utc(f["fetched"]).hour==7 and
                    f["speedKmh"]==14 and f["gustKmh"]==31 and f["fromDeg"]==10)
        times[state,r["camp"]["precision"],t.hour,t.minute] += 1
    expected = Counter((s,p,h,m) for s in ("BC","BCS") for p in (("site","pin") if i>=2 else ("site",))
                       for h in scenarios for m in (30,47))
    require(times==expected)
    first = checkins.first_by_hour(unique)
    meters = checkins.first_by_hour(unique,meters=True)
    require(len(first)==n*7 and len(meters)==(n*7 if i>=3 else 0))
    require(all("meter" not in r for r in first))
    for copy in copies:
        require(checkins.first_by_hour(copy)==first and checkins.first_by_hour(copy,meters=True)==meters)
    return dict(revision=commit[:7],unique=len(unique),already=len(unique)//4,added=3*len(unique)//4,
                unmatched=sum(r["wind"] is None for r in unique),first=len(first),meters=len(meters),
                within=sum(checkins.meter_timing(r)=="within_hour" for r in meters),
                reasons=sum("reason" in r for r in unique),exposures=sum("meterExposure" in r for r in unique))


def run():
    require(sha256((HERE/"log_transfer_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN)
    results = []
    for commit in COMMITS:
        # Read only the two public modules from the exact revision. No checkout, fetch or installation.
        with TemporaryDirectory(prefix="wind-log-replay-") as folder:
            for name in ("wind_log.js","wind.js"):
                raw = subprocess.check_output(["git","--no-replace-objects","show",commit+":research/"+name],cwd=HERE)
                (Path(folder)/name).write_bytes(raw)
            data = subprocess.check_output(["node","log_transfer.js",folder],cwd=HERE,timeout=60)
            results.append(verify(commit,json.loads(data)))
    out = StringIO()
    writer = csv.DictWriter(out,fieldnames=results[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    return out.getvalue()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text = run()
    if args.verify or args.save and TABLE.exists():
        require(TABLE.read_text(encoding="utf8")==text)
    elif args.save:
        with TABLE.open("x",encoding="utf8",newline="") as stream:
            stream.write(text)
    print(text,end="")
