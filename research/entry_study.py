"""Sensitivity to conflicting place references. Never modify the atlas or rerank wind picks."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from math import floor, isfinite
from pathlib import Path

from collect import require
from paired_errors import table
import rnc_network as rn
import rnc_source as source
import rnc_study as base
from stability import save

HERE = Path(__file__).resolve().parent
FOLDER = base.sites.DATA/"review"/"entry-20261216"
DESIGN = "77cec48f84d8f675d33460b87edcdd11b8fc91ffba4cb68949f6477256f06ab2"
REFERENCES = "0c5df045204151d57c025cc81e85a4292b914c9b5c49f5e30d058fbda8d75f20"
LABELS = ("place","directions","faq")
STATES = ("within","over","endpoint","disconnected")


def sample():
    require(sha256((HERE/"entry_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Changed comparison design")
    raw = (FOLDER/"references.json").read_bytes()
    require(sha256(raw).hexdigest()==REFERENCES,"Changed endpoint evidence")
    refs = {k:tuple(v) for k,v in json.loads(raw).items()}
    rows,_,pins = base.sample()
    cases = [r for r in rows if r["side"]=="wider"]
    starts = {r["start"] for r in cases}
    ends = {r["end"] for r in cases}
    require(len(cases)==32 and len(starts)==4 and len(ends)==1 and
            not starts.intersection(refs) and set(refs)==set(LABELS) and
            refs["place"]==pins[next(iter(ends))] and len(set(refs.values()))==3 and
            all(29<lat<32 and -117<lon<-115 for lat,lon in refs.values()),"Unexpected locations")
    return cases,{(s,k) for s in starts for k in refs},{s:pins[s] for s in starts}|refs


def measure(validate):
    cases,pairs,pins = sample()
    with source.connect(source.prepare()) as conn:
        graph = rn.build(conn,pins)
        records = rn.measure(graph,pairs)
        del graph
        if validate:
            import rnc_verify
            rnc_verify.check(conn,pins,pairs,records)
    return dict(cases=cases,road=records,design=DESIGN,references=REFERENCES,
                package=source.GPKG_SHA,source=source.ZIP_SHA,credit=source.CREDIT)


def status(record,limit):
    state,m = record["state"],record["metres"]
    if state in ("endpoint","disconnected"):
        require(m is None,"Missing result with a length")
        return state
    require(state=="found" and type(m) in (float,int) and isfinite(m) and m>=0,"Invalid length")
    return base.classify(m/1000,limit)


def classify(states):
    seen = set(states)
    require(len(states)==3 and seen<=set(STATES),"Expected all three references")
    finite = seen.intersection(("within","over"))
    split = len(finite)==2
    category = ("none" if not finite else "partial" if seen!=finite else
                "split" if split else "all_"+next(iter(finite)))
    return category,split


def count(group,index,radius,mode):
    counts = Counter()
    divided,partial = set(),set()
    for case in group:
        origin = case["start"]
        records = [index[origin,k,radius,mode] for k in LABELS]
        states = [status(r,case["limit"]) for r in records]
        # Post-hoc check. Apply nearest whole kilometres to all available lengths.
        nearest = {floor(r["metres"]/1000+.5)>case["limit"] for r in records if r["metres"] is not None}
        if len(nearest)==2:
            counts["nearest_split"]+=1
        for k,s in zip(LABELS,states):
            counts[k,s]+=1
        category,split = classify(states)
        counts[category]+=1
        if category=="partial":
            partial.add(origin)
        if split:
            counts["any_split"]+=1
            divided.add(origin)
    outcomes = ("all_within","all_over","split","partial","none","any_split","nearest_split")
    paired = dict(calls=len(group),drives=base.distinct(group),
                  **{k:counts[k] for k in outcomes},
                  split_drives=len(divided),partial_drives=len(partial))
    single = [dict(reference=k,**{s:counts[k,s] for s in STATES}) for k in LABELS]
    return paired,single


def summarize(report):
    cases,rows = report["cases"],report["road"]
    index = {(r["start"],r["end"],r["radius"],r["mode"]):r for r in rows}
    origins = {c["start"] for c in cases}
    require(len(rows)==len(index)==len(origins)*len(LABELS)*len(rn.RADII)*len(rn.MODES) and
            len({(c["start"],c["first"],c["last"]) for c in cases})==len(cases) and
            len({c["end"] for c in cases})==1,"Unexpected or duplicate inputs")
    with (HERE/"summary"/"rnc.csv").open(encoding="utf8",newline="") as f:
        prior = {(r["sample"],float(r["radius_km"])):r for r in csv.DictReader(f) if r["offer"]=="wider"}
    paired,single = [],[]
    for name in ("first_five","all_windows"):
        group = [r for r in cases if name=="all_windows" or (r["first"],r["last"])==(1,5)]
        for radius in rn.RADII:
            before = prior[name,radius]
            for mode in rn.MODES:
                keys = dict(sample=name,radius_km=radius,mode=mode)
                counts,by_ref = count(group,index,radius,mode)
                require(all(by_ref[0][s]==int(before[mode+"_"+s]) for s in STATES) and
                        counts["drives"]==int(before["pairs"]),"Original sample changed")
                paired.append(dict(**keys,**counts))
                single.extend(dict(**keys,**r) for r in by_ref)
    return {"entry_pairs":table(paired),"entry_refs":table(single)}


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--validate",action="store_true",help="Repeat all graph searches in reverse")
    p.add_argument("--verify",action="store_true",help="Check both published tables")
    p.add_argument("--save",action="store_true",help="Save private replay evidence")
    args = p.parse_args()
    result = measure(args.validate)
    for key,values in summarize(result).items():
        if args.verify:
            require((HERE/"summary"/(key+".csv")).read_text(encoding="utf8")==values,"Changed totals")
        print(key)
        print(values,end="")
    if args.save:
        print("Private evidence",save(FOLDER,result).name)
