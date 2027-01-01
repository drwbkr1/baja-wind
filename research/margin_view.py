"""Build the offline outing comparison from reviewed public tables."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE/"margin_view.html"
DIGESTS = {"choices":"c651ac2f1cce5e16a3b01d65c64c21f8a709550b3cb5b19bf3a180127204b3b2",
           "events":"027b4a87093dd57f2bc9dc6a688d188ce4d3b496603a39e91d928324bc7ac7e7",
           "outing_transfer":"2fdbfa7cf63299ecf463902cd055233060a716bd779f26dce40b9d1c7889bf31",
           "outing_neighbors":"31a79b1a58e57efb8ef1e55762f8cb165d9ddc994e25d230b6ad19fa771428e8"}


def read(name):
    base = name if name.startswith("outing_") else "shared_margin_"+name
    text = (HERE/"summary"/(base+".csv")).read_text(encoding="utf8")
    if sha256(text.encode()).hexdigest()!=DIGESTS[name]:
        raise ValueError("Unreviewed outing counts")
    return csv.DictReader(io.StringIO(text))


def build():
    result = {}
    for row in read("choices"):
        key = row["period"]+row["setup"]
        name = row["station"] if row["issue"]=="all" else row["issue"]
        values = {k:int(v) for k,v in row.items() if k not in ("method","period","issue","station","setup")}
        result.setdefault(key,{}).setdefault(name,{})[row["method"]] = values
    for row in read("events"):
        result[row["period"]+row["setup"]]["all"]["events"] = {
            k:int(v) for k,v in row.items() if k not in ("period","setup")}
    for row in read("outing_transfer"):
        method = row["method"]
        if row["group"]=="omit" or method not in (
            "region","nearest","local","upwind","region_clock","nearest_clock","local_clock"):
            continue
        sample = result["extension"+row["setup"]][row["member"]]
        base = sample["first"]
        if (int(row["offers"]),int(row["resolved"]))!=(base["offers"],base["success"]+base["failure"]):
            raise ValueError("Inconsistent first starts")
        history = sample.setdefault("history",{})
        history[method] = float(row["brier"])
        if method=="nearest":
            history["low"],history["high"] = float(row["low"]),float(row["high"])
        if method=="nearest_clock":
            history["clockLow"],history["clockHigh"] = float(row["paired_low"]),float(row["paired_high"])
    for row in read("outing_neighbors"):
        sample = result["extension"+row["setup"]][row["station"]]
        sample["history"].update(near=row["near"],km=float(row["km"]))
    return result


def populated():
    start = '<script id="counts" type="application/json">'
    left,body = PAGE.read_text(encoding="utf8").split(start)
    _,right = body.split("</script>",1)
    data = json.dumps(build(),separators=(",",":")).replace("<","\\u003c")
    return left+start+data+"</script>"+right


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    page = populated()
    if args.write:
        PAGE.write_text(page,encoding="utf8",newline="\n")
    if PAGE.read_text(encoding="utf8")!=page:
        raise ValueError("Stale outing chart")
    print("Checked offline outing chart",sha256(page.encode()).hexdigest())
