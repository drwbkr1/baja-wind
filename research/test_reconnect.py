"""Late forecast clocks, changed grids, review priority and repeated routes."""
import csv
from datetime import datetime
from unittest import TestCase

import reconnect as r


def example():
    first = datetime(2026,12,24)
    now = first+15*r.HOUR
    pair = [dict(id="a",state="BCS",lat=26.,lon=-112.),dict(id="b",state="BCS",lat=26.1,lon=-112.)]
    def grid(s,mph):
        return dict(lat=s["lat"],lon=s["lon"],speed=[mph*1.609344]*216,
                    gust=[15*1.609344]*216,direction=[270]*216)
    def wind():
        return {"a":grid(pair[0],14),"b":grid(pair[1],5)}
    prior = dict(init="2026-12-23T12:00:00Z",fetched="2026-12-23T20:00:00Z",data=wind(),hours=216)
    row = dict(radius=100,index=0,origin="a",target="b",date="Dec 24, 2026",
               now=int((now-r.daybreak.EPOCH).total_seconds()*1000))
    return row,first,now,pair,prior,("original",wind(),[dict(fetched="2026-12-24T16:00:00Z")])


class Reconnect(TestCase):
    def test_latest_full_initialization(self):
        start = datetime(2026,12,23)
        self.assertEqual(r.eligible(start+5*r.HOUR),start-12*r.HOUR)
        self.assertEqual(r.eligible(start+6*r.HOUR),start)
        self.assertEqual(r.eligible(start+17*r.HOUR),start)
        self.assertEqual(r.eligible(start+18*r.HOUR),start+12*r.HOUR)

    def test_receipt_must_be_late_and_not_pass_for_recovered(self):
        args = example()
        row = r.measure(*args)
        self.assertTrue(row["before_cutoff"])
        self.assertEqual((row["original"],row["net"],row["misses"]),(37,37,[]))
        receipt = args[-1][2][0]
        for t in ("2026-12-24T15:00:00Z","2026-12-25T00:00:00Z"):
            receipt["fetched"] = t
            with self.assertRaises(ValueError):
                r.measure(*args)
        row = r.measure(*args[:-1],("recovered",*args[-1][1:]))
        self.assertFalse(row["before_cutoff"])
        self.assertEqual(row["received"],receipt["fetched"])

    def test_exact_nine_on_eastern_clock(self):
        args = list(example())
        args[3][0]["state"] = "BC"
        args[2] += r.HOUR
        args[0]["now"] += 3600000
        args[-1][2][0]["fetched"] = "2026-12-24T16:00:01Z"
        row = r.measure(*args)
        self.assertTrue(row["edge"])
        self.assertFalse(row["before_cutoff"])

    def test_missing_or_shifted_forecasts_do_not_count_as_wind_failures(self):
        args = example()
        missing = r.measure(*args[:-1],("missing",None,[]))
        grids = args[-1][1]
        grids["a"]["lon"] += 0.1
        shifted = r.measure(*args)
        grids["a"]["lon"] = -112
        grids["b"]["gust"].pop()
        short = r.measure(*args)
        counts = r.summarize([missing,shifted,short])
        self.assertEqual((counts["missing"],counts["incompatible"]),(1,2))
        self.assertEqual((counts["scored"],counts["warning"],counts["routes"]),(0,0,0))

    def test_warning_first_and_count_shared_weather_once(self):
        args = example()
        row = r.measure(*args)
        args[-1][1]["b"]["speed"][15:17] = [55,55]
        warn = r.measure(*args)
        self.assertEqual(warn["status"],"warning")
        self.assertNotIn("net",warn)
        loss = dict(row,net=-1,misses=["daytime","worse-day"])
        summary = r.summarize([row,warn,loss,dict(loss,origin="c")])
        self.assertEqual((summary["routes"],summary["windows"],summary["shortfall_windows"]),(2,1,1))
        self.assertEqual((summary["warning"],summary["scored"],summary["both"]),(1,3,1))
        self.assertEqual((summary["initial_five"],summary["lost_five"],summary["turned_negative"]),(3,2,2))

    def test_public_accounting_preserves_original_gaps(self):
        def read(name):
            with (r.HERE/"summary"/(name+".csv")).open(encoding="utf8") as f:
                return list(csv.DictReader(f))
        rows = read("reconnect")
        self.assertEqual(len(rows),8)
        for orig in read("daybreak"):
            if orig["receipt"]!="all":
                continue
            group = [d for d in rows if d["radius"]==orig["radius"]]
            self.assertEqual([x["source"] for x in group],["all","original","recovered","missing"])
            total = group[0]
            self.assertEqual(total["expired"],orig["expired"])
            for key in ("expired","scored","warning","both","received_by_nine","lost_five"):
                self.assertEqual(int(total[key]),sum(int(row[key]) for row in group[1:]))
            for row in group:
                self.assertEqual(int(row["expired"]),sum(int(row[k]) for k in ("missing","incompatible","scored","warning")))
                self.assertLessEqual(int(row["received_windows"]),int(row["received_by_nine"]))
                self.assertLessEqual(int(row["both"]),int(row["scored"]))
