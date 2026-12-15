"""Offline validation of paired comparisons and the aggregate-only tables."""
import csv
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
import unittest

import drive_study as study


def demo():
    row = dict(origin="private-start", homeCell="private-home", kind="move", comparisons=[])
    for extra, hour in study.TESTS:
        drives = []
        for name, direct, threshold in [("lead", 52, 50), ("other", 21, 0)]:
            ok = extra<=threshold
            d = dict(id="private-"+name, cell="shared", direct=direct, net=4,
                     misses=[] if ok else ["road"])
            d["pass"] = ok
            if ok:
                d["update"] = {"pass":False, "review":True, "misses":["road"], "net":3}
            drives.append(d)
        row["comparisons"].append(dict(extra=extra, hour=hour, drives=drives,
                                        selected=drives[1]["id"] if drives[1]["pass"] else None))
    return row


class DriveStudy(unittest.TestCase):
    def test_pairing_does_not_substitute_a_later_forecast(self):
        row = demo()
        base = {settings:counts for settings,counts,_ in study.comparisons(row, False)}
        self.assertEqual(base[0,12]["another"], 1)
        self.assertEqual(base[0,12]["another_cell"], 0)
        self.assertEqual(base[0,12]["distinct_cell"], 0)
        self.assertEqual(base[0,12]["closer"], 1)
        self.assertEqual(base[0,12]["other_net_hours"], 4)
        self.assertEqual(base[0,12]["recheck_net_hours"], 3)
        self.assertEqual(base[0,12]["recheck_road_only"], 1)
        pairs = {settings:counts for settings,counts,_ in study.comparisons(row, True)}
        self.assertEqual(len(pairs), 9)
        self.assertEqual(pairs[100,0], dict(lead_short=1, with_another=1, other_pass=1,
                                            other_repeat=0, other_warning=1))
        self.assertEqual(pairs[0,100]["lead_short"], 0)
        self.assertEqual(pairs[100,100]["other_pass"], 0)

    def test_invalid_cases_stop_the_export(self):
        for edit in (
            lambda c:c.pop(),
            lambda c:c[0]["drives"][0].pop("update"),
            lambda c:c[1].update(selected=None),
            lambda c:c[1]["drives"][0].update(cell="elsewhere"),
            lambda c:c[1]["drives"][0].update(cell="private-home"),
            lambda c:c[1]["drives"][0].update(id="private-other"),
        ):
            row = demo()
            edit(row["comparisons"])
            with self.assertRaises(ValueError):
                list(study.comparisons(row, True))

    def test_weekly_counts_cluster_forecast_triples_and_exclude_private_fields(self):
        sample = demo()
        rows = []
        for w in range(8):
            for day in range(4):
                t = datetime(2026,10,5)+timedelta(weeks=w,days=day)
                for radius in study.RADII:
                    for i in range(23):
                        rows.append(dict(sample, origin="private-"+str(i), radius=radius,
                                         init=t.isoformat(), next=(t+timedelta(hours=12)).isoformat()))
        result = list(study.weekly(rows))
        self.assertEqual(len(result), 128)
        self.assertNotIn("private", study.table(result))
        self.assertNotIn("shared", study.table(result))
        for row in result:
            self.assertEqual(row["triples"], int(row["extra_km"]==0))
        with self.assertRaises(ValueError):
            list(study.weekly(rows[:-1]))
        with self.assertRaises(ValueError):
            list(study.weekly(rows+[rows[0]]))
        bad = deepcopy(rows[0])
        bad["next"] = bad["init"]
        with self.assertRaises(ValueError):
            list(study.weekly([bad]))

    def test_public_tables_preserve_diagonal_and_margins(self):
        def read(name, fields):
            with (Path(__file__).parent/"summary"/name).open(encoding="utf-8") as f:
                reader = csv.DictReader(f)
                self.assertEqual(reader.fieldnames, list(fields))
                return [tuple([r["week_utc"], r["starts"]]+[int(r[k]) for k in fields[2:]]) for r in reader]
        main = read("drives.csv", study.FIELDS)
        cross = read("drive_detours.csv", study.PAIRED)
        base = {r[:5]:dict(zip(study.FIELDS, r)) for r in main}
        self.assertEqual(len(main), len(base))
        self.assertEqual(len(base), 128)
        self.assertEqual(len(cross), 288)
        self.assertEqual(len({r[:5] for r in cross}), 288)
        for row in base.values():
            self.assertEqual(row["origins"], row["stay"]+row["watch"]+row["move"])
            self.assertLessEqual(row["other_repeat"], row["other_pass"])
            self.assertLessEqual(row["other_pass"], row["another"])
            self.assertLessEqual(row["triples"], row["other_pass"])
        for week,group,radius,a,b,short,available,other,repeat,warning,triples in cross:
            x = base[week,group,radius,a,12]
            self.assertEqual(short, x["move"]-x["lead_pass"])
            self.assertLessEqual(other, min(available, base[week,group,radius,b,12]["other_pass"]))
            self.assertLessEqual(max(repeat,warning,triples), other)
            if a==b:
                self.assertEqual((other,repeat), (x["only_other"],x["only_repeat"]))


if __name__=="__main__":
    unittest.main()
