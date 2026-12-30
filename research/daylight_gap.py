"""Daytime availability of timely campsite files and simulated on-demand downloads."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta
from statistics import median
import sqlite3

from cache_study import gaps
from collect import require
from outlook import digest, eligible_run
from paired_errors import table
import repeat_study as replay
from repeat_study import HERE, HOUR, SLOTS, stamp
import sites

PLAN = "cb74381f06dae1c483f06f082bb1ec09a8b6bf62dd46ad5cb7d7b99c847c8609"
DAY = timedelta(days=1)


def receipts(runs):
    """Station collection is a separate process. Read only its start times."""
    path = (sites.DATA/"archive"/"wind.sqlite3").resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(path, uri=True)) as conn:
        starts = [datetime.fromisoformat(t) for t, in conn.execute(
            "SELECT started_utc FROM collection_runs WHERE started_utc>=? AND started_utc<?",
            ((SLOTS[0]+6*HOUR).isoformat(), stamp(runs[-1]["fetched"]).isoformat()))]
    for hour in (0, 12):
        slots = [(t, stamp(f["fetched"]) if f else None)
                 for t,f in zip(SLOTS,runs,strict=True) if t.hour==hour]
        delays = [int((r-t-6*HOUR).total_seconds()) for t,r in slots if r]
        # The first slot has no preceding issue in the sample.
        pairs = [(t,r) for t,r in slots if t>SLOTS[0]]
        present = {t for t,f in zip(SLOTS,runs,strict=True) if f}
        actual = [(t,r) for t,r in pairs if t-12*HOUR in present]
        yield dict(init_utc=f"{hour:02}", expected=len(slots), received=len(delays),
                   with_collector_start=sum(any(t+6*HOUR<=x<t+18*HOUR for x in starts) for t,_ in slots),
                   minimum_delay_s=min(delays), median_delay_s=int(median(delays)), maximum_delay_s=max(delays),
                   with_previous_slot=len(pairs),
                   before_previous_expiry=sum(1 for t,r in pairs if r and r<t+12*HOUR),
                   previous_received=len(actual),
                   before_received_expiry=sum(1 for t,r in actual if r and r<t+12*HOUR))


def intersections(intervals, windows):
    for a,b in intervals:
        for x,y in windows:
            if a<y and b>x:
                yield max(a,x), min(b,y)


def seconds(intervals):
    return sum(int((b-a).total_seconds()) for a,b in intervals)


def scenarios(start, end, missing, state, west):
    """Fixed UTC offsets for this December only. All internal intervals are half-open UTC."""
    first = (start-west*HOUR).replace(hour=0,minute=0,second=0,microsecond=0)+west*HOUR
    days = []
    while first<end:
        days.append(first)
        first += DAY
    windows = [(d+9*HOUR,d+17*HOUR) for d in days]
    total = seconds(intersections([(start,end)], windows))
    longest = max(missing,key=lambda p:p[1]-p[0],default=None)
    baseline = seconds(intersections(missing,windows))
    for hour in (None,9,12,16):
        extra = []
        if hour is not None:
            for d in days:
                when = d+hour*HOUR
                if any(a<=when<b for a,b in missing):
                    extra.append((when, eligible_run(when)+DAY))
        # Allow one successful download to cover several gaps or part of tomorrow.
        remaining = gaps(start,end,extra)
        loss = list(intersections(list(intersections(missing,remaining)),windows))
        left = seconds(loss)
        main = seconds(intersections(loss,[longest])) if longest else 0
        yield dict(state=state, local_hour="none" if hour is None else hour, downloads=len(extra),
                   daytime_s=total, affected_dates=len({(a-west*HOUR).date() for a,b in loss}),
                   missing_s=left, longest_gap_daytime_s=main, other_gaps_daytime_s=left-main,
                   restored_s=baseline-left)


def run():
    require(digest((HERE/"daylight_gap_design.md").read_text(encoding="utf8").encode())==PLAN,
            "Changed design")
    source,_ = replay.inputs()
    runs = source["runs"]
    start, end = SLOTS[0]+6*HOUR, stamp(runs[-1]["fetched"])
    original = [(stamp(f["fetched"]), t+DAY) for t,f in zip(SLOTS,runs,strict=True) if f]
    missing = gaps(start,end,original)
    require(len(missing)==7 and seconds(missing)==454459,"Changed coverage")
    rows = [row for state,west in (("BC",8),("BCS",7))
            for row in scenarios(start,end,missing,state,west)]
    return {"daylight_receipts.csv":table(list(receipts(runs))),"daylight_gap.csv":table(rows)}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    for name,content in run().items():
        if args.verify:
            require((HERE/"summary"/name).read_text(encoding="utf8")==content,"Changed "+name)
        print(content,end="")
