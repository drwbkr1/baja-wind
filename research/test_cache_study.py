"""Synthetic checks for the live archive boundary and the retrospective sample."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cache_study as study
import camp_history as history
import outlook


class Coverage(unittest.TestCase):
    def test_union_excludes_time_before_receipt_and_after_expiry(self):
        self.assertEqual(study.gaps(2,20,[(10,11),(1,5),(4,9),(14,17),(17,25)]),[(9,10),(11,14)])
        self.assertEqual(study.gaps(2,20,[(-5,1),(20,25)]),[(2,20)])
        self.assertEqual(study.gaps(2,20,[(2,25)]),[])
        with self.assertRaises(ValueError):
            study.gaps(1,4,[(3,2)])

    def test_cache_window_includes_only_this_roster_and_keeps_original_gaps(self):
        origin = datetime(2026,12,31,12)
        rows = [dict(id="a",forecast_point="rounded",lat=27,lon=-113)]
        version = outlook.request_points(rows)[2]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root/"forecasts"
            cache.mkdir()
            for t,v in ((origin,version),(origin-history.STEP,"other"),(origin+history.STEP,"other")):
                (cache/(history.key(t,v)+".json.gz")).touch()
            at = origin+timedelta(hours=37)
            inventory = history.inventory(root,version,at)
            self.assertEqual(list(inventory),[origin,origin+history.STEP,origin+2*history.STEP])
            self.assertEqual(sum(p is None for p in inventory.values()),2)
            (cache/(history.key(origin+2*history.STEP,version)+".json.gz")).touch()
            with redirect_stdout(StringIO()) as out, patch("camp_history.Requests.__call__") as request:
                history.refresh_notice(root,rows,at)
                request.assert_not_called()
            self.assertIn("this run: 1",out.getvalue())
            (cache/(history.key(origin+3*history.STEP,version)+".json.gz")).touch()
            with redirect_stdout(StringIO()) as out:
                history.refresh_notice(root,rows,at+history.STEP)
            self.assertEqual(out.getvalue(),"")
            with self.assertRaises(ValueError):
                history.inventory(root,version,origin)

    def test_matching_local_days_shared_points_and_unchanged_grid(self):
        grid = dict(lat=27,lon=-113,speed=[0]*216,gust=[0]*216)
        left = dict(grids=dict(a=grid,b=grid,c=grid))
        pool = [dict(id=k,state=state) for k,state in zip("abc",("BC","BC","BCS"))]
        right = dict(grids=dict(left["grids"]))
        rows = list(study.paired(1,pool,left,right))
        self.assertEqual(len(rows),2)
        self.assertEqual([r["first"] for r in rows],["2026-12-20T08:00:00Z","2026-12-20T07:00:00Z"])
        self.assertEqual(study.changes(rows[0]),(0,0,False))
        right["grids"]["b"] = dict(grid,lat=27.5)
        with self.assertRaisesRegex(ValueError,"changed model point"):
            list(study.paired(1,pool,left,right))

    def test_daily_drop_uses_unrounded_scores_and_counts_a_window_once(self):
        before = [(79.75,6)]*5
        def change(score):
            return study.changes(dict(days=[before,[(score,2)]*5]))
        self.assertEqual(change(59.75),(20,20,True))
        self.assertFalse(change(59.76)[-1])
        self.assertFalse(study.changes(dict(days=[[(100,8)]*5,[(60,0)]*5]))[-1])

    def test_missing_issue_cannot_create_an_adjacent_pair(self):
        runs = [dict(original=True),dict(original=False),dict(original=True),None,
                dict(original=True),dict(original=True)]+[None]*19
        rows = list(study.summarize(runs,[]))
        self.assertEqual([r["pairs"] for r in rows[:3]],[1,2,3])
        self.assertEqual(rows[2]["unavailable"],21)
        self.assertEqual(rows[2]["mean_abs_hours"],"")
