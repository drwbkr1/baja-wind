"""Synthetic cases and public count checks. No operational archive is needed."""
import csv
from pathlib import Path
import unittest

from pick_fit import decision, first_miss, order, position, tally, view_of, VIEWS, POSITIONS
from offer_study import compare


def camp(free=True, beach=False):
    return dict(precision="site",shore="beach" if beach else "other",
                fee_status="free_reported" if free else "paid")


def stay(value, general=None, hours=0):
    return [(value, value if general is None else general, list(range(hours)))]*2


def summary(name):
    with (Path(__file__).parent/"summary"/(name+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


class Cards(unittest.TestCase):
    def test_rounding_then_beach_and_separate_points(self):
        pool = dict(a=camp(),b=camp(beach=True),c=camp(False))
        scores = dict(a=stay(78.49),b=stay(77.5),c=stay(78.4,82))
        cells = dict(a=1,b=1,c=2)
        ranked = order(pool,scores,"daytime")
        self.assertEqual(ranked,["b","a","c"])
        self.assertEqual(order(pool,scores,"general")[0],"c")
        view = view_of("wide",ranked,pool,cells,dict(a=20,b=30,c=120),dict(a="target",b="alternative",c="scope"))
        self.assertEqual(view["cards"],[["b","alternative"],["c","scope"]])
        self.assertFalse(view["all_far"])
        self.assertEqual(position(view["cards"],"a",cells),"peer")
        self.assertEqual(position([],"a",cells),"hidden")

    def test_fee_before_distance_and_exact_radius(self):
        pool = dict(a=camp(),b=camp(),c=camp(False),d=camp(),e=camp())
        daily = dict.fromkeys(pool,stay(85,hours=5))
        daily["a"] = stay(40)
        km = dict(a=0,b=100,c=200,d=100.1,e=5)
        cells = dict(a=1,b=2,c=3,d=4,e=1)
        kind,target,roles = decision(pool,daily,cells,"a",km)
        self.assertEqual((kind,target),("move","b"))
        self.assertEqual(roles,dict(a="home",b="target",c="scope",d="radius",e="shared-grid"))
        km["b"] = 101
        self.assertEqual(decision(pool,daily,cells,"a",km)[0],"watch")

    def test_first_miss_and_pass(self):
        for start,end,reason in [
            (stay(81),stay(50),"already-comfortable"),
            (stay(42),stay(55),"destination"),
            (stay(60),stay(70),"daytime"),
            (stay(45,68),stay(75),"general"),
            (stay(45),stay(75),"hours"),
            (stay(45),stay(75,hours=1),None)
        ]:
            self.assertEqual(first_miss(start,end,compare(start,end,40)),reason)

    def test_net_zero_can_hide_one_lost_and_one_gained(self):
        def case(before,after):
            def item(pos):
                return dict(position=pos,cards=[["x","target"]] if pos=="one" else [],all_far=False)
            return dict(kind="move",origin="a",target="x",views=dict(wide=item(before),near=item(after)))
        counts = tally([case("one","hidden"),case("peer","one")],"near")
        self.assertEqual([counts[k] for k in ["paired","gained","lost","drives"]],[2,1,1,1])


class PublishedCounts(unittest.TestCase):
    def test_issues_and_totals(self):
        rows = summary("pick_fit")
        issues = summary("pick_fit_issues")
        self.assertEqual((len(rows),len(issues)),(18,87))
        for view in VIEWS:
            group = [r for r in issues if r["view"]==view]
            self.assertEqual(len({r["init"] for r in group}),29)
            valid = [r for r in group if r["available"]=="1"]
            self.assertEqual(len(valid),20)
            self.assertTrue(all(not r["move"] for r in group if r["available"]=="0"))
            total = next(r for r in rows if (r["days"],r["metric"],r["view"])==("5","daytime",view))
            for key in ("searches","all_far","move","watch","stay","gained","lost","exact",*POSITIONS):
                self.assertEqual(sum(int(r[key]) for r in valid),int(total[key]))
        for r in rows:
            self.assertEqual(sum(int(r[k]) for k in POSITIONS),int(r["move"]))
            self.assertEqual(int(r["one"]),int(r["first_target"]))
            self.assertEqual(sum(int(v) for k,v in r.items() if k.startswith("first_")),640)

    def test_overlap_with_earlier_first_pick_study(self):
        issues = {(r["init"],r["view"]):r for r in summary("pick_fit_issues")}
        matches = 0
        for row in summary("pick_distance"):
            if row["issue"]=="all" or row["scope"]=="beach":
                continue
            view = "near" if row["scope"]=="all" else "near_free"
            current = issues[row["issue"],view]
            for key in ("move","stay","watch"):
                self.assertEqual(row[key],current[key])
            for key in ("empty","home","shared","short"):
                self.assertEqual(row[key],current["first_"+key])
            self.assertEqual(row["named"],current["first_target"])
            self.assertEqual(row["fee"],current["first_scope"])
            self.assertEqual(int(row["qualifies"]),int(current["first_target"])+int(current["first_alternative"]))
            if view=="near":
                self.assertEqual(row["all_far"],issues[row["issue"],"wide"]["all_far"])
            matches += 1
        self.assertEqual(matches,32)


if __name__=="__main__":
    unittest.main()
