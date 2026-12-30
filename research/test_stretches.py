"""Public checks for the paired outdoor time comparison."""
import csv
import unittest
import stretches as study


def read(path):
    with path.open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


class OutdoorTime(unittest.TestCase):
    def test_gaps_ties_and_late_setup(self):
        times = [9,10,11,14,15,16]
        self.assertEqual(study.column(times,9)["longest"],dict(start=9,end=12))
        self.assertEqual(study.column(times,10)["longest"],dict(start=14,end=17))
        self.assertIsNone(study.column(times,17)["longest"])
        for slots in ([9,9],[9,11,10],[17],[8],[10.5]):
            with self.assertRaises(ValueError):
                study.runs(slots)

    def test_hours_and_calendar_days_can_have_different_signs(self):
        def trial(stay,move):
            return {"rows":[dict(stay=dict(slots=a),move=dict(slots=b)) for a,b in zip(stay,move)]}
        one = trial([[9,10],[15,16]],[[9,11,13],[9,10,11,13,14,15]])
        self.assertEqual(study.contrast(one,2),dict(days=-1,added=0,lost=1,hours=2))
        self.assertEqual(study.contrast(one,3),dict(days=1,added=1,lost=0,hours=6))
        two = trial([[9,10],[]],[[16],[9,10]])
        self.assertEqual(study.contrast(two,2),dict(days=0,added=1,lost=1,hours=0))

    def test_reconstructed_hours_and_start_times_must_agree(self):
        pair = [[(0,0,[9,10])],[(0,0,[10,11,14,15])]]
        row = dict(date="date",stay=study.column([9,10],9),move=study.column([10,11,14,15],11))
        example = dict(rows=[row],stay=1,low=1,high=1,unknown=False)
        study.audit(pair,11,example,["date"])
        row["move"]["longest"] = dict(start=10,end=12)
        with self.assertRaises(ValueError):
            study.audit(pair,11,example,["date"])

    def test_public_counts_reconcile_to_the_old_openings_and_each_week(self):
        key = lambda r: tuple(r[k] for k in ("days","setup","road","week"))
        earlier = {key(r):r for r in read(study.lead.REPORT)}
        rows = read(study.REPORT)
        lookup = {(key(r),r["min_hours"]):r for r in rows}
        self.assertEqual(len(lookup),len(rows))
        self.assertEqual(set(lookup),{(k,n) for k in earlier for n in ("2","3")})
        for (k,n),row in lookup.items():
            for field in ("openings","proposed","passed","pairs","cell_pairs"):
                self.assertEqual(row[field],earlier[k][field])
            v = {f:int(x) for f,x in row.items() if f not in ("week","road","days","setup","min_hours")}
            self.assertEqual(v["passed"],v["more"]+v["equal"]+v["fewer"])
            self.assertLessEqual(v["swap"],v["equal"])
            self.assertLessEqual(v["more_hours"],v["passed"])
            self.assertLessEqual(v["ahead_without_more"],int(earlier[k]["day_one"]))
            self.assertLessEqual(v["next_review"],int(earlier[k]["review"]))
            self.assertEqual(v["more"],v["next_both"]+v["next_days_only"]+
                             v["next_pass_only"]+v["next_neither"])
            self.assertLessEqual(v["next_both"]+v["next_pass_only"],int(earlier[k]["repeat"]))
            if k[-1]=="all":
                weeks = [r for (w,m),r in lookup.items() if w[:-1]==k[:-1] and m==n and w[-1]!="all"]
                self.assertEqual(len(weeks),8)
                for field,value in v.items():
                    if field not in ("pairs","cell_pairs"):
                        self.assertEqual(sum(int(w[field]) for w in weeks),value)


if __name__=="__main__":
    unittest.main()
