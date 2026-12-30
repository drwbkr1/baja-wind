"""Optional, manually reviewed access evidence for private camp areas."""
from datetime import date
import json
import sys
from urllib.parse import urlsplit

from atlas_map import encode
from collect import now, require
from evaluate import distance
from lead_area import center, groups_of
from outlook import digest
from road_notes import HOST

FILE = "lead-evidence.json"


def key(group):
    """Bind to the full record, independent of its position in either export."""
    return digest(encode(group))


def checked(records, groups):
    require(isinstance(records, list), "Expected area reports")
    by_key = {key(g): i for i, g in enumerate(groups)}
    result = [None] * len(groups)
    for r in records:
        require(isinstance(r, dict) and set(r) == {
            "group", "kind", "place", "point", "note", "checked", "sources"
        }, "Check report fields")
        i = by_key.get(r["group"])
        require(i is not None and result[i] is None, "Recheck area identity")
        require(r["kind"] in ("paid_park", "locality", "boundary"), "Unknown reference")
        for field, limit in (("place", 80), ("note", 460)):
            text = r[field]
            require(isinstance(text, str) and 0 < len(text) <= limit and
                    text.isprintable() and text == text.strip(), "Check report text")
        day = date.fromisoformat(r["checked"])
        require(day.isoformat() == r["checked"] and day <= now().date(), "Check review date")
        point = r["point"]
        require(isinstance(point, list) and len(point) == 2 and
                all(type(v) in (float, int) for v in point) and
                -118.7 <= point[0] <= -109.1 and 22.7 <= point[1] <= 32.85, "Check reference")
        km = distance(center(groups[i]), tuple(reversed(point)))
        require(km <= groups[i]["radius_km"], "Reference outside the area")
        sources = r["sources"]
        require(isinstance(sources, list) and 1 <= len(sources) <= 5, "Missing sources")
        seen = set()
        for source in sources:
            require(isinstance(source, dict) and set(source) == {"title", "url"}, "Check source")
            title, url = source["title"], source["url"]
            require(isinstance(title, str) and 0 < len(title) <= 70 and
                    title.isprintable() and title == title.strip(), "Check source title")
            require(isinstance(url, str) and url.isascii() and url.isprintable() and
                    not any(c in url for c in " \\") and url not in seen, "Check source URL")
            parts = urlsplit(url)
            require(parts.scheme == "https" and len(parts.netloc) <= 253 and
                    HOST.fullmatch(parts.netloc), "Expected public HTTPS source")
            seen.add(url)
        # Leave research coordinates and group identifiers out of the rendered note.
        result[i] = dict(place=r["place"], kind=r["kind"], km=km, note=r["note"],
                         checked=r["checked"], sources=sources)
    return result


def attach(layers, folder):
    groups = groups_of(layers)
    path = folder / FILE
    if not groups or not path.exists():
        return
    try:
        records = json.loads(path.read_bytes())
        layers["leadEvidence"] = checked(records, groups)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print("Skipping access notes. Check private reports and camp areas.", file=sys.stderr)
