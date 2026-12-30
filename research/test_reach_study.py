import unittest

from reach_study import category, counts, coverage


class ReachTests(unittest.TestCase):
    def test_radius_and_daytime_have_different_boundaries(self):
        for km,limit,expected in ((100,100,"within"),(101,101,"over_radius"),
                                  (100,99,"over_cutoff"),(101,100,"over_both"),
                                  ("endpoint",50,"endpoint"),("disconnected",110,"disconnected")):
            with self.subTest(km=km,limit=limit):
                self.assertEqual(category(km,limit),expected)

    def test_missing_and_repeated_drives_stay_distinct(self):
        def case(i,target,km,up,limit,noon):
            trial = km if isinstance(km,str) else dict(move=km<=limit,noon=noon)
            return dict(index=i,origin="a",target=target,limit=limit,values=[km],ceiling=[up],trials=[trial])
        rows = [case(0,"b",109,110,120,True),case(1,"b",109,110,105,False),
                case(1,"c",100,101,120,False),case(1,"d","endpoint","endpoint",90,False),
                case(2,"e","disconnected","disconnected",88,False)]
        self.assertEqual(counts(rows,0),dict(moves=5,drives=4,issues=3,within=1,over_radius=1,
                         over_both=1,over_cutoff=0,endpoint=1,disconnected=1,beyond=2,
                         beyond_drives=1,road_pass=2,noon_pass=1,rounding_changes=1))
        self.assertEqual(counts([],0)["moves"],0)

    def test_partition_preserves_reverse_drives_and_rejects_overlap(self):
        pins = {k:dict(lat=30,lon=lon) for k,lon in zip("abcd",(-116,-115,-114,-110))}
        opposite = {"a|b","b|a","a|c","c|a"}
        other = {"b|c","c|b"}
        coverage(pins,opposite,other)
        for changed in ({"b|c"}, other|{"a|b"}, other|{"b|d"}, other|{"b|b"}):
            with self.assertRaises(ValueError):
                coverage(pins,opposite,changed)
