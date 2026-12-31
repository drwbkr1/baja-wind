"""Local atlas build receipts. No forecast downloads or device activity tracking."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

import camp_history
from atlas_output import Output, WAITS
from collect import require
import outlook

ROOT = Path(__file__).resolve().parents[1]/"data"/"sites"
KIND = "atlas-build-v1"
AGE = timedelta(hours=24)


def clock():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def stamp(t):
    return t.isoformat(timespec="microseconds")+"Z"


def read_time(text):
    require(isinstance(text,str) and text.endswith("Z"), "UTC time required")
    value = datetime.fromisoformat(text[:-1])
    require(value.tzinfo is None and text in (stamp(value),value.isoformat(timespec="seconds")+"Z"),
            "Invalid UTC clock")
    return value


def encode(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def weather(forecast):
    if not forecast:
        return None
    return dict(init=forecast["init"],fetched=forecast["fetched"],failed=forecast["failed"],
                sha256=outlook.digest(encode(forecast["data"])))


def record(folder, key, event, data):
    # Each event is a new file. A crash cannot turn a start into a success.
    body = dict(kind=KIND,key=key,event=event,**data)
    payload = encode(dict(body=body,sha256=outlook.digest(encode(body))))
    path = folder/"builds"/(key+"."+event+".json")
    camp_history.publish(path,payload)


class Build:
    """A receipt failure must not prevent a working offline atlas from being installed."""
    def __init__(self, folder, refresh):
        self.folder = folder
        self.key = uuid4().hex
        self.refresh = refresh
        self.phase = "roster"
        self.version = None
        self.forecast = None
        self.installed = None
        self.outputs = {"html":Output(folder/"index.html"),"geojson":Output(folder/"campsites.geojson")}

    def save(self,event,data):
        try:
            record(self.folder,self.key,event,data)
            return True
        except OSError:
            print("Atlas build history unavailable. Check local storage.",file=sys.stderr)
            return False

    def __enter__(self):
        self.logged = self.save("start",dict(started=stamp(clock()),refresh=self.refresh))
        return self

    def companion(self,content):
        output = self.outputs["geojson"]
        output.install(content)
        output.verify(outlook.digest(content))

    def install(self,page):
        # Check the actual embedded JSON before replacing a working map.
        # In particular, a missing template substitution must not count.
        text = page.decode("utf8")
        marker = "forecast:fileForecast}="
        payload, _ = json.JSONDecoder().raw_decode(text,text.index(marker)+len(marker))
        require(payload["forecast"] == self.forecast, "Atlas forecast did not match the selected issue")
        self.phase = "install"
        output = self.outputs["html"]
        expected = outlook.digest(page)
        output.install(page)
        self.phase = "readback"
        output.verify(expected)
        self.installed = dict(confirmed=stamp(clock()),sha256=expected)
        self.phase = "confirmed"
        print("Atlas files verified.",*(f"{k} {v.mode} ({v.waits} retries)" for k,v in self.outputs.items()))

    def __exit__(self,typ,value,traceback):
        if self.logged:
            self.save("finish",dict(finished=stamp(clock()),phase=self.phase,version=self.version,
                                    weather=weather(self.forecast),page=self.installed,
                                    outputs={k:v.receipt() for k,v in self.outputs.items()},
                                    error=typ is not None))


def read_event(path,key,event):
    item = json.loads(path.read_bytes())
    body = item["body"]
    require(outlook.digest(encode(body)) == item["sha256"] and body["kind"] == KIND
            and body["key"] == key and body["event"] == event, "Damaged build event")
    return body


def events(folder, cutoff, historical):
    root = folder/"builds"
    files = list(root.glob("*.json"))
    keys = set()
    for path in files:
        require(re.fullmatch(r"[0-9a-f]{32}\.(start|finish)\.json",path.name), "Bad event name")
        keys.add(path.name.split(".")[0])
    for key in sorted(keys):
        start = read_event(root/(key+".start.json"),key,"start")
        began = read_time(start["started"])
        require(type(start["refresh"]) is bool, "Bad mode")
        if began > cutoff:
            require(historical, "Future build receipt")
            continue
        end = root/(key+".finish.json")
        result = read_event(end,key,"finish") if end.exists() else None
        if result:
            finished = read_time(result["finished"])
            require(began <= finished and type(result["error"]) is bool, "Bad finish")
            if finished > cutoff:
                require(historical, "Future confirmation")
                result = None
        if not result:
            yield began, start["refresh"], None
            continue
        # Older receipts describe the page without a per-file action or retry count.
        if "outputs" in result:
            outputs = result["outputs"]
            require(isinstance(outputs,dict) and set(outputs)=={"html","geojson"},"Bad atlas outputs")
            for entry in outputs.values():
                require(isinstance(entry,dict) and entry["mode"] in ("pending","unchanged","replaced")
                        and type(entry["waits"]) is int and 0<=entry["waits"]<=len(WAITS),
                        "Bad atlas output receipt")
            installed = result["phase"] in ("readback","confirmed")
            require((outputs["html"]["mode"]!="pending")==installed and
                    (result["phase"] not in ("install","readback","confirmed") or
                     outputs["geojson"]["mode"]!="pending"),"Inconsistent atlas output receipt")
        if result["page"] is not None:
            page = result["page"]
            require(result["phase"] == "confirmed" and began <= read_time(page["confirmed"]) <= finished
                    and re.fullmatch(r"[0-9a-f]{64}",page["sha256"]), "Invalid build receipt")
        else:
            require(result["error"] and result["phase"] in ("roster","forecast","render","install","readback"),
                    "Missing build result")
        yield began, start["refresh"], result


def audit(folder, rows, cutoff, historical=False):
    _,_,version = outlook.request_points(rows)
    totals = Counter()
    # Only original files count. A research recovery is never a publication.
    originals = {t:p for t,p in camp_history.inventory(folder,version,clock()).items()
                 if p and t <= cutoff}
    validated = {}
    confirmed = {}
    last = problem = None
    for began,refresh,result in events(folder,cutoff,historical):
        totals["refresh" if refresh else "offline"] += 1
        if not result:
            problem = max(problem or began,began)
            totals["unfinished"] += 1
            continue
        page = result["page"]
        actions = result.get("outputs")
        if actions and any(v["waits"] for v in actions.values()):
            totals["retried"] += 1
            totals["recovered"] += int(page is not None)
        if not page:
            problem = max(problem or began,read_time(result["finished"]))
            if result["phase"]=="readback":
                totals["recheck" if actions and actions["html"]["mode"]=="unchanged" else "unconfirmed"] += 1
            else:
                totals["failed"] += 1
            continue
        if actions:
            totals[actions["html"]["mode"]] += 1
        at = read_time(page["confirmed"])
        wind = result["weather"]
        if result["version"] != version:
            state = "other_roster"
        elif wind is None:
            state = "map_only"
        else:
            init, fetched = read_time(wind["init"]), read_time(wind["fetched"])
            require(init <= fetched <= at and type(wind["failed"]) is bool, "Invalid weather clock")
            if wind["failed"]:
                state = "fallback"
            elif at >= init + AGE:
                state = "expired"
            else:
                if init not in validated and init in originals:
                    validated[init] = weather(outlook.cached_issue(folder,rows,init))
                if validated.get(init) != wind:
                    state = "unmatched"
                else:
                    state = "ready"
                    if init not in confirmed or at < confirmed[init][0]:
                        confirmed[init] = at, began, fetched
        totals[state] += 1
        if result["error"]:
            totals["after_install_error"] += 1
        if last is None or at > last[0]:
            last = at, state, result
    print("Through",stamp(cutoff),"UTC")
    print("Build attempts",totals["refresh"],"refresh and",totals["offline"],"offline")
    print("Unfinished",totals["unfinished"],"failed before replacement",totals["failed"],
          "unconfirmed after replacement",totals["unconfirmed"],"failed rechecks",totals["recheck"],
          "errors after confirmation",totals["after_install_error"])
    print("Recorded page actions. Unchanged",totals["unchanged"],"replaced",totals["replaced"],
          "builds with file retries",totals["retried"],"confirmed after retry",totals["recovered"])
    print("Verified pages by status",*(k+"="+str(totals[k]) for k in
          ("ready","expired","fallback","map_only","other_roster","unmatched")))
    for init,(at,began,fetched) in sorted(confirmed.items()):
        label = "earlier or same-second receipt"
        if fetched > began:
            label = f"received during build, confirmed within {(at-fetched).total_seconds():.6f} s of stamp"
        print("IFS",stamp(init),"received",stamp(fetched),"first confirmed",stamp(at),label)
    print(len(confirmed),"distinct issues confirmed usable at build time")
    if not last:
        print("Local publication unknown. No confirmed file by this cutoff.")
        return False
    at,state,result = last
    print("Last confirmed file",stamp(at),state)
    matches = True
    if historical:
        print("Recorded builds only. Opening or transferring the file is unknown.")
    else:
        matches = outlook.digest((folder/"index.html").read_bytes()) == result["page"]["sha256"]
        print("Current file matches last confirmation" if matches else "Current file differs from last confirmation")
    if problem and problem >= at:
        print("A later attempt lacks a verified replacement.")
        return False
    fresh = state == "ready" and cutoff < read_time(result["weather"]["init"])+AGE
    if not fresh:
        print("No current forecast verified in that file.")
    return matches and fresh and not result["error"]


if __name__ == "__main__":
    import sites
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--by",metavar="UTC",help="Read only completed evidence through this UTC time, ending in Z")
    args = parser.parse_args()
    try:
        cutoff = read_time(args.by) if args.by else clock()
        require(cutoff <= clock(), "Future cutoff")
        ok = audit(ROOT,sites.read_sites(ROOT/"campsites.csv"),cutoff,args.by is not None)
    except outlook.CACHE_ERRORS + (IndexError,RecursionError):
        print("Cannot verify atlas history. Check the UTC time, local receipts and original forecasts.",file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(0 if ok else 1)
