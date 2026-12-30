import unittest

import parking_study as study


class ParkingTests(unittest.TestCase):
    def setUp(self):
        self.camps = [dict(id=k, lat=i, lon=0, precision="area", kind="dispersed", review="check_local")
                      for i, k in enumerate("abcde")]
        self.camps[1]["precision"] = "site"
        self.camps[2]["kind"] = "overnight"
        self.camps[3]["review"] = "hold"
        self.pairs = {s["id"]: dict(pin=[s["lat"], 0], globalLand=False, localLand=False)
                      for s in self.camps}
        self.pairs["b"]["localLand"] = True
        self.pairs["e"].update(globalLand=True, localLand=True)

    def test_only_arrival_candidates_count(self):
        self.assertEqual(study.screens(self.camps, self.pairs),
                         dict(area=["a"], both=["a"], either=["a", "b"]))

    def test_even_excluded_stops_need_the_frozen_pin(self):
        self.pairs["d"]["pin"][0] += 1
        with self.assertRaisesRegex(ValueError, "Changed pin"):
            study.screens(self.camps, self.pairs)
        del self.pairs["d"]
        with self.assertRaisesRegex(ValueError, "Pair coverage"):
            study.screens(self.camps, self.pairs)

    def test_repeated_drive_and_shared_forecast(self):
        base = dict(kind="move", first="b", origin="a", index=1, passing=["b"], other_cells=0)
        rows = [dict(base, after="watch"), dict(base, index=2, after="stay"),
                dict(base, index=3, passing=["b", "c"], after="move", same_cell=True, noon=False),
                dict(base, index=3, origin="d", passing=["b", "e"], other_cells=1,
                     after="move", same_cell=False, noon=True),
                dict(base, first="e", after="move"), dict(kind="stay")]
        self.assertEqual(study.counts(rows, ["b"]),
                         dict(searches=6, moves=5, affected=4, issues=3, origins=2, destinations=1,
                              drives=2, with_other_drive=2, with_other_point=1, replacements=2,
                              shared=1, noon=1, stay=1, watch=1))

    def test_equal_counts_can_hide_unrelated_moves(self):
        source = dict(screens={"area": ["b"]}, sites=[dict(id="c", fee_status="paid")])
        rows = [dict(screen="area", scope=scope, index=1, dates=["day"], origin="a", kind="move",
                     first="b", hours=7, after="watch", remaining=0) for scope in study.SCOPES]
        rows[-1].update(after="move", target="c", remaining=1, same_cell=False, noon=True, newHours=10)
        study.verify_example(rows, source)
        rows[-1]["origin"] = "d"
        with self.assertRaisesRegex(ValueError, "same move"):
            study.verify_example(rows, source)
        rows[-1]["origin"] = "a"
        source["sites"][0]["fee_status"] = "unknown"
        with self.assertRaisesRegex(ValueError, "Paid replacement"):
            study.verify_example(rows, source)
