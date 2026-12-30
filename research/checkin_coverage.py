"""Check browser captures against the original forecast files at fixed local times."""
import argparse
from collections import Counter
from datetime import datetime
import json
import subprocess

from beach_change import eligible
from checkins import validate, hourly
from collect import require
from outlook import digest
from paired_errors import table
from repeat_study import HERE, HOUR, inputs, stamp

PLAN = "d30e6e37e16725d81d1615681448b14a3f51d5a08cb8f9660dccc9b2accf0108"


def expected(files, when):
    start = when.replace(minute=0)
    available = [f for f in files if stamp(f["fetched"]) <= when]
    if not available:
        return "missing", None, None
    current = max(available, key=lambda f: f["fetched"])
    if stamp(current["init"])+24*HOUR <= when:
        return "old", None, None
    # Independent of browser adjacency logic. Search all timely, unexpired originals.
    early = [f for f in available if stamp(f["fetched"]) < start < stamp(f["init"])+24*HOUR]
    if not early:
        return "late", None, current
    chosen = max(early, key=lambda f: f["init"])
    return ("active" if chosen == current else "previous"), chosen, current


def values(f, site_id, when):
    g = f["data"][site_id]
    i = (when-stamp(f["init"]))//HOUR
    speed, gust = g["speed"][i], g["gust"][i]
    return dict(cellLat=g["lat"], cellLon=g["lon"], speedKmh=speed, gustKmh=gust,
                fromDeg=g["direction"][i], score=hourly(speed, gust, 5, 15))


def verify(source, report):
    files = [f for f in source["runs"] if f]
    require([f["fetched"] for f in files] == sorted(f["fetched"] for f in files), "Receipt order")
    rows = report["rows"]
    observed = {(row["camp"]["id"], validate(row).replace(tzinfo=None)):row for row in rows}
    require(len(observed) == len(rows), "Repeated simulation")
    for state, offset in (("BC", 8), ("BCS", 7)):
        camps = [s for s in source["sites"] if s["state"] == state and eligible(s)]
        require(camps, "Missing camps")
        for minute in (0, 30, 59):
            counts = Counter()
            flips = 0
            for date in range(18, 29):
                for h in range(9, 17):
                    when = datetime(2026, 12, date, h, minute)+offset*HOUR
                    kind, chosen, current = expected(files, when)
                    counts[kind] += 1
                    for s in camps:
                        row = observed.pop((s["id"], when))
                        require(row["match"] == kind and row["localHour"] == h, "Different clock or issue")
                        if chosen is None:
                            require(row["wind"] is None, "Unexpected forecast")
                            continue
                        f = row["wind"]
                        wanted = values(chosen, s["id"], when)
                        require((f["init"], f["fetched"]) == (chosen["init"], chosen["fetched"]) and
                                all(f[k] == v for k,v in wanted.items()), "Changed wind or score")
                        if kind == "previous":
                            now_score = values(current, s["id"], when)["score"]
                            flips += (now_score >= 80) != (f["score"] >= 80)
            yield dict(state=state, minute=minute, hours=sum(counts.values()), active=counts["active"],
                       previous=counts["previous"], late_only=counts["late"],
                       unavailable=counts["old"]+counts["missing"], camps=len(camps),
                       previous_camp_hours=len(camps)*counts["previous"], changed_band=flips)
    require(not observed, "Unexpected simulation")


def run():
    require(digest((HERE/"checkin_coverage_design.md").read_text(encoding="utf8").encode()) == PLAN,
            "Changed design")
    source,_ = inputs()
    result = subprocess.run(["node","checkin_coverage.js"], cwd=HERE, input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE, check=True, timeout=90)
    return table(list(verify(source, json.loads(result.stdout))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    text = run()
    if args.verify:
        require((HERE/"summary"/"checkin_coverage.csv").read_text(encoding="utf8") == text, "Changed counts")
    print(text, end="")
