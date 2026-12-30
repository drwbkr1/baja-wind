"""Synthetic wind trade-offs and checks of the two public aggregate tables."""
import csv
import unittest

import split_wind as s


def read(name):
    with (s.HERE/"summary"/(name+".csv")).open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


class SplitWind(unittest.TestCase):
    def test_a_shared_change_is_not_the_worse_of_two_single_changes(self):
        # Here two hours sit just above the limit. There two sit right on it.
        result = s.decide([10,10,14,14,14],[9,9,6,6,6])
        self.assertEqual(result["gains"],dict(base=5,calmer=3,windier=3,split=1))
        self.assertTrue(result["calls"]["singles"])
        self.assertFalse(result["calls"]["all"])
        self.assertFalse(result["calls"]["split"])
        # Speeds two mph beyond the limit stay there with a one mph adjustment.
        reverse = s.decide([11]*3,[8]*3)
        self.assertTrue(reverse["calls"]["split"])
        self.assertFalse(reverse["calls"]["calmer"])
        self.assertFalse(reverse["calls"]["windier"])
        with self.assertRaises(ValueError):
            s.decide([float("nan")],[8])

    def test_new_forecasts_cannot_use_results_or_missing_hours(self):
        a,b = list(s.lh.SECTORS)[:2]
        init = s.sensor.TEST[0]
        rows = [dict(station=k,sector=s.lh.SECTORS[k],init=init,day=day,hour=hour,
                     speeds=dict(thursday=12 if k==a else 9,scaled=10 if k==a else 16))
                for k in (a,b) for day in s.sensor.FUTURE for hour in s.lh.HOURS]
        calls = [dict(init=init,origin=a,target=b,setup=12,gains=dict(thursday=21,scaled=21),
                      calls=dict(thursday=True,scaled=True))]
        result = s.predict(rows,calls)[0]
        self.assertEqual(result["scaled"]["gains"]["calmer"],-3)
        self.assertEqual(result["thursday"]["gains"]["calmer"],21)
        for broken in (rows[1:],rows[:-1]+[rows[-2]],[dict(rows[0],passed=1)]+rows[1:]):
            with self.assertRaises(ValueError):
                s.predict(broken,calls)
        with self.assertRaises(ValueError):
            s.predict(rows,[dict(calls[0],outcome="met")])

    def test_unchanged_calls_cancel_and_withdrawals_reverse_the_bounds(self):
        def case(lo,hi,keep):
            return dict(low=lo,high=hi,examples={"x":{"calls":{"base":True,"split":keep}}})
        rows = [case(17,33,True),case(-15,-12,False),case(18,18,False)]
        result = s.score(rows,"x","split")
        self.assertEqual((result["unclear"],result["dropped_loss"],result["dropped_met"]),(1,1,1))
        self.assertEqual((result["delta_low"],result["delta_high"]),(-6/18,-3/18))
        self.assertEqual(result["missed"],1)

    def test_public_station_reconciliation(self):
        key = lambda r: tuple(r[k] for k in ("thursday","sector","setup","method"))
        prior = {key(r):r for r in read("sensor_travel")}
        rows = read("split_stations")
        index = {(key(r),r["rule"]):r for r in rows}
        self.assertEqual(len(rows),len(index))
        self.assertEqual(len(rows),6*3*3*2*len(s.RULES))
        for r in rows:
            base = prior[key(r)]
            self.assertEqual(r["starts"],base["starts"])
            if r["rule"]=="base":
                for k in ("calls","met","short","unclear","missed","gain_low","gain_high"):
                    self.assertEqual(r[k],base[k])
            self.assertEqual(int(r["met"])+int(r["dropped_met"]),int(base["met"]))
            self.assertEqual(int(r["calls"]),sum(int(r[k]) for k in ("met","short","unclear")))
            self.assertLessEqual(int(r["loss"]),int(r["short"]))
            self.assertLessEqual(float(r["delta_low"]),float(r["delta_high"]))

    def test_never_pool_station_and_forecast_results(self):
        for old,new in zip(read("wind_test"),read("split_atlas"),strict=True):
            for k in ("week_utc","moves","cell_pairs"):
                self.assertEqual(old[k],new[k])
            for prefix,total,singles in (("","moves","either_short"),
                                         ("next_","next_short","either_and_next_short")):
                values = [int(new[prefix+k]) for k in ("neither","split_only","singles_only","both")]
                self.assertEqual(sum(values),int(old[total]))
                self.assertEqual(sum(values[2:]),int(old[singles]))


if __name__=="__main__":
    unittest.main()
