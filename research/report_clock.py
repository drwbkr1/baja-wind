"""Read the latest report clock in a station file without opening weather values."""
from datetime import datetime
import json
import sqlite3

LIMIT = 6*3600


def timestamp(value):
    if not isinstance(value,str):
        raise ValueError("Expected UTC text")
    t = datetime.fromisoformat(value)
    if t.tzinfo is not None or t.isoformat(timespec="seconds")!=value:
        raise ValueError("Noncanonical UTC clock")
    return t


def parse(record,checked):
    key,when,raw = record
    fetched = timestamp(when)
    day = key.rsplit("/",1)[-1]
    info = json.loads(raw)
    if day!=datetime.fromisoformat(day).date().isoformat() or day>when or fetched>checked:
        raise ValueError("Inconsistent receipt clock")
    n,latest = info["rows"],info["latest"]
    if type(n) is not int or n<0 or (n==0)!=(latest is None):
        raise ValueError("Inconsistent report count")
    return fetched,None if latest is None else timestamp(latest)


def inspect_file(records,checked):
    """Newest receipt first. Compare file contents, never age an old file into a delay."""
    if not records:
        return dict(state="missing")
    invalid = (ValueError,KeyError,TypeError,IndexError,OverflowError)
    try:
        fetched,last = parse(records[0],checked)
    except invalid:
        return dict(state="invalid")
    result = dict(received=records[0][1])
    if last is None:
        return dict(result,state="empty")
    result["report"] = last.isoformat()
    if last>fetched:
        return dict(result,state="future")
    advance = None
    if len(records)>1:
        try:
            previous,before = parse(records[1],checked)
        except invalid:
            pass  # A damaged predecessor cannot invalidate a known delay in the new file.
        else:
            if previous>=fetched:
                return dict(state="invalid")
            if before is not None and before<=previous:
                advance = "later" if last>before else "unchanged" if last==before else "earlier"
    seconds = int((fetched-last).total_seconds())
    return dict(result,state="delayed" if seconds>LIMIT else "within",lag_seconds=seconds,advance=advance)


def snapshot(db,core,panel,held,checked):
    result = {}
    for key in sorted(set(core)&set(panel)):
        if key in held:
            result[key] = dict(state="held")
            continue
        try:
            files = db.execute("""SELECT key,fetched_utc,info FROM raw WHERE key GLOB ?
                   ORDER BY fetched_utc DESC,key DESC LIMIT 2""",("obs/"+key+"/*",)).fetchall()
            result[key] = inspect_file(files,checked)
        except sqlite3.Error:
            result[key] = dict(state="invalid")
    return result


def advisories(clocks):
    return {k:v for k,v in clocks.items() if v["state"] not in ("within","held")}


def lines(clocks):
    if not clocks:
        return
    measured = [v for v in clocks.values() if "lag_seconds" in v]
    delayed = sum(v["state"]=="delayed" for v in measured)
    held = sum(v["state"]=="held" for v in clocks.values())
    yield (f"Core report times at download | {len(measured)} checked, {delayed} over 6 h behind, "
           f"{len(clocks)-len(measured)-held} unavailable, {held} held")
    reasons = {"empty":"no accepted report rows","future":"report time after download",
               "missing":"no accepted file","invalid":"check receipt metadata and UTC clock"}
    for key,row in advisories(clocks).items():
        if row["state"]!="delayed":
            yield f"  {key} | {reasons[row['state']]}"
            continue
        h,rest = divmod(row["lag_seconds"],3600)
        m,s = divmod(rest,60)
        change = {"earlier":"earlier than before","unchanged":"same time as before",
                  "later":"advanced",None:"no prior comparison"}[row["advance"]]
        yield (f"  {key} | Latest report {row['report']} | Download {row['received']} | "
               f"Lag {h}h {m:02}m {s:02}s, {change}")
