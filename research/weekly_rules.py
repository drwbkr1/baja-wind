"""Frozen v1 rules. The opening function has no access to any later forecast."""
from datetime import datetime, timedelta
from math import asin, cos, floor, radians, sin, sqrt

HOUR = timedelta(hours=1)
FIT = ("mixed","within")
METHODS = ("persist","split","previous_direct","previous_road")


def eligible(site):
    return site["kind"] in ("campground","dispersed") and site["review"]=="check_local"


def free(site):
    return site["fee_status"] in ("free_reported","free_verified")


def distance(a,b):
    y,x = radians(a["lat"]),radians(b["lat"])
    h = sin((y-x)/2)**2+cos(y)*cos(x)*sin(radians(a["lon"]-b["lon"])/2)**2
    return 12742*asin(sqrt(h))


def hours(run,site,date,shift=0):
    # Only local standard time dates are enrolled. Take all 24 hours.
    midnight = date+(8 if site["state"]=="BC" else 7)*HOUR
    lead,extra = divmod(midnight-datetime.fromisoformat(run["init"][:-1]),HOUR)
    if extra or lead<0 or lead+24>run["hours"]:
        raise ValueError("Missing forecast hours")
    cell = run["data"][site["id"]]
    out = []
    for i in range(lead,lead+24):
        speed,gust = [max(0,cell[k][i]/1.609344+shift) for k in ("speed","gust")]
        out.append(100-min(75,5*max(0,speed-5))-min(25,max(0,gust-15)))
    return out


def summary(run,site,first,shift=0):
    days = [hours(run,site,first+i*24*HOUR,shift) for i in range(5)]
    daylight = [sum(d[9:17])/8 for d in days]
    general = [.75*a+.25*sum(d[:9]+d[17:])/16 for a,d in zip(daylight,days)]
    return dict(days=daylight,day=sum(daylight)/5,general=sum(general)/5,
                hours=sum(v>=80 for d in days for v in d[9:17]))


def direct(home,away,km):
    changes = [b-a for a,b in zip(home["days"],away["days"],strict=True)]
    gain = away["day"]-home["day"]
    if (home["day"]>=80 or away["day"]<60 or gain<15+.05*km or
        away["general"]-home["general"]<10 or away["hours"]-home["hours"]<5 or
        sum(v>=10 for v in changes)<3 or min(changes)<-10):
        return None
    # Enumerate whole entries independently of the planner's algebraic cutoff.
    minimum = max(1,floor(km+.5))
    return max((n for n in range(minimum,1701) if gain>=15+.05*max(n,km)),default=0)


def roads(layers,key,cap):
    if cap is None:
        return "direct"
    if cap==0:
        return "no_entry"
    lengths = layers["roadGaps"].get(key,[])
    if len(lengths)!=4 or any(v is None or v[0]<1000 for v in lengths):
        return "missing"
    # Metres include straight approaches, rounded up. Equality fits.
    n = sum(total<=1000*cap for _,total in lengths)
    return "within" if n==4 else "mixed" if n else "over"


def predict(profile,monday,previous,current):
    sites = {s["id"]:s for s in profile["sites"] if eligible(s)}
    layers = profile["layers"]
    cells = profile["cells"]
    result = []
    for wait in (False,True):
        first = monday+24*(1+wait)*HOUR
        base = {k:summary(current,s,first) for k,s in sites.items()}
        for a,home in sites.items():
            choices = []
            for b,away in sites.items():
                km = distance(home,away)
                if cells[a]==cells[b] or km>100:
                    continue
                cap = direct(base[a],base[b],km)
                rank = floor(base[b]["day"]-.05*km+.5)
                choices.append((cap is None,-rank,not free(away),km,b,cap))
            choices.sort()
            for scope in ("free","beach_all"):
                row = dict(origin=a,scope=scope,wait=wait,kind="watch")
                result.append(row)
                for failed,_,paid,km,b,cap in choices:
                    if paid and scope=="free" or scope=="beach_all" and sites[b]["shore"]!="beach":
                        continue
                    if failed:
                        row["kind"] = "stay"
                        break
                    key = a+"|"+b
                    row.update(kind="move",target=b,cap=cap,opening=roads(layers,key,cap))
                    if row["opening"] in FIT:
                        split = direct(summary(current,home,first,-1),summary(current,sites[b],first,1),km)
                        old = None
                        if previous is not None:
                            limit = direct(summary(previous,home,first),summary(previous,sites[b],first),km)
                            old = roads(layers,key,limit)
                        row.update(previous=old,example=roads(layers,key,split))
                    break
    return result


def review(current,later,home,away,first,wait):
    # At 04 UTC Tuesday all local dates are still ahead. On a delayed
    # departure monitor Tuesday at home and Wednesday from 9 AM away.
    for site,indices in ((home,[-1] if wait else []),(away,range(5))):
        previous = False
        for day in indices:
            date = first+day*24*HOUR
            a,b = [hours(run,site,date) for run in (current,later)]
            if sum(a[9:17])-sum(b[9:17])>=160 and sum(b[9:17])<480:
                return True
            for h in range(9 if wait and day==0 else 0,17 if day==4 else 24):
                severe = a[h]-b[h]>=30 and b[h]<40
                if severe and previous:
                    return True
                previous = severe
    return False


def outcomes(profile,monday,rows,current,later):
    sites = {s["id"]:s for s in profile["sites"]}
    result = []
    for row in rows:
        if row.get("opening") not in FIT:
            result.append(None)
            continue
        first = monday+24*(1+row["wait"])*HOUR
        a,b = row["origin"],row["target"]
        home,away = sites[a],sites[b]
        if review(current,later,home,away,first,row["wait"]):
            result.append("warning")
        else:
            cap = direct(summary(later,home,first),summary(later,away,first),distance(home,away))
            result.append(roads(profile["layers"],a+"|"+b,cap))
    return result
