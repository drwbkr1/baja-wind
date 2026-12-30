"""Inspect campsite cache gaps. Optional late downloads stay outside every operational forecast."""
import argparse
from datetime import datetime, timedelta
import gzip
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import time
from urllib.request import urlopen

from collect import now, require
import outlook as atlas

ROOT = Path(__file__).resolve().parents[1]/"data"/"sites"
STEP = timedelta(hours=12)
AGE = timedelta(hours=24)
KIND = "retrospective-camps-v1"


def key(init, version):
    return f"{init:%Y%m%d_%H}_{version}"


def inventory(folder, version, clock):
    """Expected slots for this exact request set, starting at its first completed filename."""
    files = {}
    for p in (folder/"forecasts").glob("*_"+version+".json.gz"):
        t = datetime.strptime(p.name[:11],"%Y%m%d_%H")
        require(t.hour in (0,12) and p.name==key(t,version)+".json.gz","Unexpected cache name")
        files[t] = p
    if not files:
        return {}
    last = atlas.eligible_run(clock)
    require(max(files)<=last,"Check UTC clock and cache")
    slots = {}
    t = min(files)
    while t<=last:
        slots[t] = files.get(t)
        t += STEP
    return slots


def refresh_notice(folder, rows, clock):
    """Only flag a break directly before the newest file, without fetching older runs."""
    _,_,version = atlas.request_points(rows)
    slots = inventory(folder, version, clock)
    if not slots:
        return
    latest = max(t for t,p in slots.items() if p)
    t = latest-STEP
    while t in slots and not slots[t]:
        t -= STEP
    count = (latest-t)//STEP-1
    if count:
        print("Original campsite issues missing before this run:",count)
        print("Review research coverage separately with python research/camp_history.py")


def publish(path, data):
    """Publish complete bytes once. A concurrent or previous receipt cannot be replaced."""
    path.parent.mkdir(exist_ok=True,parents=True)
    name = None
    try:
        with NamedTemporaryFile(dir=path.parent,prefix=".capture-",delete=False) as tmp:
            name = Path(tmp.name)
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.link(name,path)
    finally:
        if name:
            name.unlink(missing_ok=True)


def validate(record, init, points, i, cells, earliest, clock):
    require(record["archive_kind"]==KIND and record["init"]==init.isoformat()+"Z"
            and record["points_sha256"]==atlas.digest(json.dumps(points).encode())
            and record["index"]==i,"Wrong historical issue, roster or batch")
    batch = record["batch"]
    fetched = datetime.strptime(batch["fetched"],"%Y-%m-%dT%H:%M:%SZ")
    require(init+AGE<=earliest<=fetched<=clock,"Invalid historical receipt")
    group = points[i*atlas.BATCH:(i+1)*atlas.BATCH]
    return fetched,atlas.checked_batch(batch,init,group,cells)


def read_late(folder, rows, init, retrieve=None):
    """Return a historical record only after every independent batch has passed validation."""
    targets,points,version = atlas.request_points(rows)
    require(points and init.hour in (0,12) and init==init.replace(minute=0,second=0,microsecond=0),
            "Expected a full campsite issue")
    name = key(init,version)
    require(not (folder/"forecasts"/(name+".json.gz")).exists(),"Original issue exists")
    require(now()>=init+AGE,"Still in live window")
    archive = folder/"history"/KIND/name
    receipts,series,cells = [],[],{}
    last = init+AGE
    for i,start in enumerate(range(0,len(points),atlas.BATCH)):
        path = archive/f"batch-{i:03d}.json.gz"
        if path.exists():
            data = path.read_bytes()
            record = json.loads(gzip.decompress(data))
            last,grids = validate(record,init,points,i,cells,last,now())
        elif retrieve is None:
            return None
        else:
            url = atlas.request_url(init,points[start:start+atlas.BATCH])
            raw = retrieve(url)
            batch = dict(fetched=now().isoformat()+"Z",url=url,body=raw.decode("utf8"),sha256=atlas.digest(raw))
            record = dict(archive_kind=KIND,init=init.isoformat()+"Z",index=i,batch=batch,
                          points_sha256=atlas.digest(json.dumps(points).encode()))
            last,grids = validate(record,init,points,i,cells,last,now())
            data = atlas.pack(record)
            publish(path,data)
        series.extend(grids)
        receipts.append(dict(fetched=record["batch"]["fetched"],digest=atlas.digest(data)))
    grids = dict(zip(points,series,strict=True))
    # Deliberately different schema from the live atlas and its forecast loader.
    return dict(archive_kind=KIND,init=init.isoformat()+"Z",receipts=receipts,
                grids={k:grids[point] for k,point in targets.items()})


class Requests:
    """One attempt per batch. Stop on failure, retain valid batches and avoid bursts."""
    def __init__(self):
        self.next_at = 0

    def __call__(self, url):
        time.sleep(max(0,self.next_at-time.monotonic()))
        self.next_at = time.monotonic()+8
        with urlopen(url,timeout=60) as response:
            return response.read()


def audit(folder, rows, limit=0):
    _,_,version = atlas.request_points(rows)
    clock = now()
    slots = inventory(folder,version,clock)
    require(slots,"No matching campsite archive")
    print("UTC",clock.isoformat(),"·",len(slots),"expected since",min(slots).isoformat(),flush=True)
    request = Requests()
    recovered = original = incomplete = pending = 0
    for init,path in reversed(slots.items()):
        if path:
            atlas.cached_issue(folder,rows,init)
            original += 1
            continue
        if init+AGE>clock:
            pending += 1
            print(init.isoformat(),"still within 24 hours. Refresh the atlas first.")
            continue
        record = read_late(folder,rows,init)
        if not record and limit:
            print(init.isoformat(),"requesting historical issue",flush=True)
            read_late(folder,rows,init,request)
            record = read_late(folder,rows,init)
            limit -= 1
        if record:
            recovered += 1
            print(init.isoformat(),"research only, completed",record["receipts"][-1]["fetched"],flush=True)
        else:
            incomplete += 1
            print(init.isoformat(),"missing or partial")
    print("Original",original,"· research only",recovered,"· missing or partial",incomplete,
          "· still within 24 hours",pending)
    return int(bool(incomplete or pending))


if __name__=="__main__":
    import sites
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recover",type=int,default=0,metavar="N",
                        help="Request at most N missing issues for the current rounded points, newest first.")
    args = parser.parse_args()
    if args.recover<0:
        parser.error("Use a nonnegative limit")
    try:
        raise SystemExit(audit(ROOT,sites.read_sites(ROOT/"campsites.csv"),args.recover))
    except Exception as error:
        # A provider exception may include an entire private request URL.
        print("Campsite history check stopped:",type(error).__name__,
              "· review the local files or retry later. Original archive unchanged.")
        raise SystemExit(2)
