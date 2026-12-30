"""Optional local guide evidence and offline imagery. Never change planner inputs."""
import base64
from collections import defaultdict
import hashlib
import json
from statistics import median
from urllib.parse import urlsplit


# Public, deterministic latitude bands; use one assignment per destination.
BANDS = ((29.5, "Northern Baja"), (26.5, "Midriff & central lagoons"),
         (24.8, "Loreto & Magdalena Bay"), (23.6, "La Paz & Los Barriles"),
         (0, "Cape region"))


def region(lat):
    return next(name for lower, name in BANDS if lat >= lower)


def safe_url(value):
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username or not value.isprintable():
        raise ValueError("Invalid source link")
    return value


def label(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 240 or not text.isprintable():
        raise ValueError("Invalid guide text")
    return text


def matches(item, site):
    return site and item["name"] == site["name"] and item["point"] == [site["lon"], site["lat"]]


def checked_image(item):
    raw = base64.b64decode(item["jpeg"], validate=True)
    if not (raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9")
            and hashlib.sha256(raw).hexdigest() == item["sha256"]):
        raise ValueError("Damaged image")
    return item["jpeg"]


def favorites(destinations, guides):
    """Count each editorial family once for a named match, including shared leads."""
    votes = defaultdict(dict)
    editors = {}
    groups = defaultdict(list)
    for guide in guides:
        url = safe_url(guide["url"])
        domain = urlsplit(url).hostname.removeprefix("www.")
        family = editors.setdefault(domain, label(guide["publisher"]).casefold().strip())
        for place in guide["picks"]:
            key = (guide["activity"], place)
            if key in destinations:
                votes[key].setdefault(family, dict(name=guide["publisher"], url=url))
    for (activity, place), (name, lat) in destinations.items():
        groups[region(lat), activity].append(dict(key=place, name=name,
                                                sources=list(votes[activity, place].values())))
    results = []
    for (area, activity), entries in groups.items():
        high = max(len(e["sources"]) for e in entries)
        if high < 2:
            continue
        winners = [e for e in entries if len(e["sources"]) == high]
        for entry in winners:
            results.append(dict(entry, region=area, activity=activity, tied=len(winners) > 1))
    return results


def attach_guide(layers, catalog, sites):
    candidates = {("camp", key): (site["name"], site["lat"]) for key, site in sites.items()
                  if key in catalog["camps"] and matches(catalog["camps"][key], site)}
    areas = defaultdict(list)
    for center in layers.get("diving", {}).get("items", []):
        areas[center["area"]].append(center["point"][1] / layers["diving"]["scale"])
    for area, values in areas.items():
        candidates["diving", area] = (area, median(values))
    birds = []
    for entry in catalog["birding"]:
        area = label(entry["area"])
        lon, lat = entry["point"]
        if not (-118 < lon < -109 and 22 < lat < 33) or ("birding", area) in candidates:
            raise ValueError("Expected distinct birding areas in Baja")
        candidates["birding", area] = (area, lat)
        birds.append(dict(area=area, point=[lon, lat], name=label(entry["name"]),
                          notes=label(entry["notes"]), provider=label(entry["provider"]),
                          url=safe_url(entry["url"])))
    guides = catalog["guides"]
    stars = favorites(candidates, guides)
    counts = {kind: len({g["publisher"].casefold().strip() for g in guides if g["activity"] == kind})
              for kind in ("camp", "diving", "birding")}
    layers["outings"] = dict(birding=birds, stars=stars, regions=[s for _, s in BANDS],
                             bands=[n for n, _ in BANDS], counts=counts,
                             checked=label(catalog["checked_utc"])[:10])


INVALID = (ValueError, TypeError, KeyError, IndexError, AttributeError, OSError)


def records(path):
    data = json.loads(path.read_text(encoding="utf8"))
    if data.get("version") != 1:
        raise ValueError("Unknown atlas supplement")
    return data


def attach(layers, folder, rows):
    sites = {s["id"]: s for s in rows}
    views = {}
    for filename, field in (("atlas-views.json", "views"), ("atlas-outings.json", "camps")):
        path = folder / filename
        if not path.exists():
            continue
        try:
            catalog = records(path)
            if field == "camps":
                items = catalog[field].values()
            else:
                items = iter(catalog[field])
        except INVALID:
            print("Skipped invalid", filename)
            continue
        for item in items:
            try:
                key = item["id"]
                if not matches(item, sites.get(key)):
                    continue
                if field == "views":
                    views.setdefault(key, {})["satellite"] = dict(jpeg=checked_image(item),
                                                                  gaps=bool(item["missing"]))
                else:
                    if "gallery" in item:
                        gallery = item["gallery"]
                        views.setdefault(key, {})["gallery"] = dict(url=safe_url(gallery["url"]),
                                                                    label=label(gallery["label"]))
                    if "photo" in item:
                        photo = item["photo"]
                        if photo["license"] not in {"by/2.0", "by/3.0", "by-sa/2.0", "by-sa/4.0"}:
                            raise ValueError("Unreviewed license")
                        views.setdefault(key, {})["photo"] = dict(jpeg=checked_image(photo), subject=label(photo["subject"]),
                            source=safe_url(photo["source"]), license=photo["license"], year=int(photo["year"]),
                            credit=label(photo["credit"]), note=label(photo["note"]), title=label(photo["title"]))
            except INVALID:
                print("Skipped invalid image or gallery in", filename)
        if field == "camps":
            try:
                attach_guide(layers, catalog, sites)
            except INVALID:
                print("Skipped invalid outing guide")
    if views:
        layers["campViews"] = views
