"""Optional, manually reviewed road reports for specific pairs of private camp pins."""
from datetime import date
import json
import re
import sys
from urllib.parse import urlsplit

FILE = "road-notes.json"
HOST = re.compile(r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}")


def checked(records, sites):
    """A report covers both directions between two explicit groups, never within a group."""
    pins = {s["id"]:(s["lat"],s["lon"]) for s in sites}
    if not isinstance(records,list):
        raise ValueError("Expected road reports")
    result = {}
    for r in records:
        if not isinstance(r,dict) or set(r)!={"title","note","reported","checked","sources","ends"}:
            raise ValueError("Unexpected report fields")
        for key,length in (("title",80),("note",500)):
            text = r[key]
            if not isinstance(text,str) or not 0<len(text)<=length or not text.isprintable() or text.strip()!=text:
                raise ValueError("Expected a short road note")
        reported,checked_on = (date.fromisoformat(r[k]) for k in ("reported","checked"))
        if (reported>checked_on or reported.isoformat()!=r["reported"] or checked_on.isoformat()!=r["checked"]):
            raise ValueError("Check report dates")
        if not isinstance(r["sources"],list) or not 1<=len(r["sources"])<=4:
            raise ValueError("Road report needs a source")
        for url in r["sources"]:
            if not isinstance(url,str) or not url.isascii() or not url.isprintable() or any(c in url for c in " \\"):
                raise ValueError("Bad source URL")
            u = urlsplit(url)
            if u.scheme!="https" or len(u.netloc)>253 or not HOST.fullmatch(u.netloc):
                raise ValueError("Expected a public HTTPS source")
        ends = r["ends"]
        if not isinstance(ends,list) or len(ends)!=2 or not all(isinstance(g,list) and g for g in ends):
            raise ValueError("Need two endpoint groups")
        seen = set()
        for group in ends:
            for point in group:
                if not isinstance(point,list) or len(point)!=3:
                    raise ValueError("Expected a frozen pin")
                key,lat,lon = point
                if key in seen or pins.get(key)!=(lat,lon):
                    raise ValueError("Recheck road note locations")
                seen.add(key)
        report = {k:v for k,v in r.items() if k!="ends"}
        for a,_,_ in ends[0]:
            for b,_,_ in ends[1]:
                if a+"|"+b in result:
                    raise ValueError("Consolidate duplicate reports for a drive")
                result[a+"|"+b] = result[b+"|"+a] = report
    return result


def attach(layers,folder,sites):
    path = folder/FILE
    if not path.exists():
        return
    try:
        layers["roadNotes"] = checked(json.loads(path.read_text(encoding="utf8")),sites)
    except (ValueError,TypeError,OSError,RecursionError):
        print("Road notes unavailable. Check report records and camp pins.",file=sys.stderr)
        layers["roadNotes"] = None
