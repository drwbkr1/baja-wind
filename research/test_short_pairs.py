"""Synthetic clock choices, independent groups and optional display evidence."""
import csv
from hashlib import sha256
import json
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import short_pairs as p
import station_context as context


def series(x):
    return [x]*448


def marks():
    return {i:{"a":series(True),"b":series(True)} for i in range(-20,21,10)}


class ShortPairs(TestCase):
    def test_halfway_choice_before_availability_and_exact_target(self):
        masks = marks()
        airport = {"a":series(-15)}
        self.assertEqual(p.slots("b","a",airport,masks,"earlier")["hours"],448)
        self.assertEqual(p.slots("a","b",airport,masks,"drop")["hours"],0)
        masks[-20]["b"] = series(False)
        self.assertEqual(p.slots("a","b",airport,masks,"earlier")["hours"],0)
        airport["a"] = series(-10)
        self.assertEqual(p.slots("b","a",airport,masks,"drop")["hours"],448)
        self.assertEqual(p.slots("a","b",airport,masks,"target")["hours"],0)
        airport["a"] = series(0)
        self.assertEqual(p.slots("a","b",airport,masks,"target")["windows"],16)
        airport["a"] = series(None)
        self.assertEqual(p.slots("a","b",airport,masks,"earlier")["hours"],0)

    def test_two_airports_use_both_clocks(self):
        airports = {"a":series(-19),"b":series(-14)}
        self.assertEqual(p.slots("a","b",airports,{},"drop")["windows"],16)
        self.assertEqual(p.slots("a","b",airports,{},"target")["hours"],0)
        airports["b"] = series(-13)
        self.assertEqual(p.slots("a","b",airports,{},"earlier")["hours"],0)
        airports["b"] = series(21)
        with self.assertRaises(ValueError):
            p.slots("a","b",airports,{},"earlier")

    def test_each_day_and_sunday(self):
        masks = marks()
        for i in (0,1,8,9,48,49,50):
            masks[0]["b"][i] = False
        self.assertEqual(p.slots("a","b",{},masks,"target"),
                         dict(hours=441,days=55,windows=16,complete=15))
        masks[0]["a"][2] = False
        self.assertEqual(p.slots("a","b",{},masks,"earlier"),
                         dict(hours=440,days=54,windows=15,complete=15))

    def test_group_reuse_and_first_failure(self):
        groups = dict(a=1,b=1,c=2,d=3,e=4)
        def row(a,b,**overrides):
            r = dict(a=a,b=b,recent=1,recurring=1,coverage=1,siting=1,shared_point=int(a=="a" and b=="b"),
                     different_group=int(groups[a]!=groups[b]))
            return {**r,**overrides}
        rows = [row("a","b"),row("a","c"),row("b","d"),row("c","e",recent=0),
                row("d","e",recurring=0,coverage=0,siting=0),row("a","e",siting=0)]
        counts = p.count_pairs(rows,groups)
        self.assertEqual([r["pairs"] for r in counts],[6,5,5,4,3,5,4,4,3,2])
        self.assertEqual((counts[4]["disjoint"],counts[-1]["disjoint"]),(2,1))

    def test_summary_replays_from_public_files(self):
        def rows(name):
            return list(csv.DictReader((p.HERE/"summary"/("short_pairs_"+name+".csv"))
                                       .read_text(encoding="utf8").splitlines()))
        sites = {s["station"]:s for s in rows("sites")}
        pairs = rows("overlap")
        self.assertEqual((len(sites),len(pairs)),(33,24))
        self.assertEqual(len({tuple(sorted((r["a"],r["b"]))) for r in pairs}),24)
        for r in pairs:
            a,b = (sites[r[k]] for k in ("a","b"))
            self.assertEqual(int(r["recent"]),a["recent"]==b["recent"]=="1")
            self.assertEqual(int(r["siting"]),a["geography"]==b["geography"]=="pass")
            self.assertEqual(int(r["coverage"]),a["timing"]==b["timing"]=="pass")
            self.assertEqual(int(r["recurring"]),int(r["windows"])>=12)
            self.assertLessEqual(int(r["target_hours"]),int(r["drop_hours"]))
            self.assertLessEqual(int(r["drop_hours"]),int(r["hours"]))
            self.assertLessEqual(int(r["complete"]),int(r["windows"]))
        for r in rows("counts"):
            checks = p.STEPS[1:p.STEPS.index(r["step"])+1]
            filtered = [x for x in pairs if (x["recent"]=="1" or r["sample"]=="all")
                        and all(x[k]=="1" for k in checks)]
            self.assertEqual(int(r["pairs"]),len(filtered))
            self.assertEqual(int(r["shared_point"]),sum(int(x["shared_point"]) for x in filtered))
        self.assertEqual(sha256(context.SITES.read_text(encoding="utf8").encode()).hexdigest(),context.GUIDE)
        self.assertEqual(context.CATALOG,p.coast.ROSTER)
        self.assertEqual(sha256((p.HERE/"short_pairs_design.md").read_text(encoding="utf8").encode()).hexdigest(),
                         p.DESIGN)

    def test_unreviewed_evidence_falls_back(self):
        panel = {"a":dict(lat=1,lon=2,agency="SMN")}
        text = "station,agency,recent,timing,geography\na,SMN,0,coverage,inland|elevation\n"
        h = lambda s:sha256(s.encode()).hexdigest()
        with TemporaryDirectory() as temp, mock.patch.multiple(context,
                SITES=p.Path(temp)/"table.csv",CATALOG=h(json.dumps(panel,sort_keys=True)),GUIDE=h(text)):
            self.assertEqual(context.coastal_notes(panel),{})
            context.SITES.write_text(text,encoding="utf8")
            self.assertEqual(context.coastal_notes(panel),{"a":["inland","elevation"]})
            self.assertEqual(context.coastal_notes({"a":dict(panel["a"],lon=3)}),{})
            context.SITES.write_text(text.replace("elevation","island"),encoding="utf8")
            self.assertEqual(context.coastal_notes(panel),{})
