"""Synthetic alignment, lead boundaries and missing updates."""
from datetime import datetime, timedelta
import unittest

from hour_agreement import choose, follow, horizon, pairs, scores, tally, transitions


class HourAgreement(unittest.TestCase):
    def test_singletons_earliest_ties_and_day_boundary(self):
        self.assertIsNone(choose([80,79.99]*4))
        self.assertEqual(choose([80,80,79.9,82,83,40,50,80]),dict(start=9,end=11))
        self.assertEqual(choose([80,80,50,56,60,89,80,92]),dict(start=14,end=17))

    def test_bands_use_preceding_hour_before_rounding(self):
        # The prior 12 UTC issue's lead 90 is Dec 21 at 06 UTC.
        start=datetime(2026,12,21,6)
        record=dict(index=1,start=start,before=[85,75,79.95,80,84.9,85,74.9,50],now=[79,80,80,80,79,79,80,80])
        groups={(r["previous_lead"],r["score_band"]):r for r in transitions([record])}
        self.assertEqual(groups["hourly","other"]["lost"],1)
        self.assertEqual(groups["entering","near"]["gained"],2)
        self.assertEqual(groups["entering","near"]["lost"],1)
        self.assertEqual(groups["entering","other"]["gained"],2)
        self.assertEqual([horizon(h) for h in [90,91,102,103]],["hourly","entering","entering","coarser"])

    def test_uses_valid_time_and_same_point(self):
        start=datetime(2026,12,21,16)
        grid=dict(lat=25,lon=-112,speed=[0]*216,gust=[0]*216)
        grid["gust"][16]=36*1.609344
        current=dict(init="2026-12-20T12:00:00Z",fetched="2026-12-20T20:00:00Z",data={"x":grid})
        after=dict(init="2026-12-21T00:00:00Z",fetched="2026-12-21T15:59:59Z",hours=216,data={"x":grid})
        row=dict(index=0,id="x",start=start)
        self.assertEqual(follow(row,[current,after]),("paired",[79]+[100]*7))
        self.assertEqual(follow(row,[current]),("outside",None))
        self.assertEqual(follow(row,[current,None,after]),("missing",None))
        self.assertEqual(pairs([current,None,after]),[])
        late=dict(after,fetched="2026-12-21T16:00:00Z")
        self.assertEqual(follow(row,[current,late]),("late",None))
        wrong=dict(after,data={"x":dict(grid,lon=-111)})
        with self.assertRaises(ValueError):
            follow(row,[current,wrong])
        with self.assertRaises(ValueError):
            scores(after,"x",start+timedelta(minutes=5))

    def test_count_withdrawals_and_both_shift_directions(self):
        a,b,c=dict(start=9),dict(start=11),None
        early=[80,80,79,79,0,0,0,0]
        late=[79,79,80,80,0,0,0,0]
        rows=[dict(single=x,shared=y,follow=("paired",values)) for x,y,values in
              [(a,b,late),(a,b,early),(a,b,[80]*8),(a,b,[0]*8),(a,c,late),
               (a,c,early),(a,a,early),(c,c,late)]]
        rows.append(dict(single=a,shared=c,follow=("late",None)))
        t=tally(rows)
        self.assertEqual([t[k] for k in ("dates","paired","drop","paired_drop","single_pass","shared_pass")],
                         [9,8,3,2,4,3])
        for key in ("shift_gain","shift_loss","shift_both","shift_neither","drop_pass","drop_fail"):
            self.assertEqual(t[key],1)


if __name__=="__main__":
    unittest.main()
