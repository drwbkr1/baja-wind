"""Public synthetic cases for the coastal minute availability screen."""
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import coastal_minutes as cm


def sample(minute, wind="2.5", direction="178", day=cm.DAYS[0], key="101", second=0):
    t = cm.datetime.combine(day,cm.datetime.min.time())+timedelta(minutes=minute)
    fields = [t.strftime("%Y %m %d %H %M"),str(second),key]+["NaN"]*8+[direction,wind]+["NaN"]*9
    return (" ".join(fields)+"\n").encode()


class CoastalTests(unittest.TestCase):
    def test_only_the_requested_nonoverlapping_windows(self):
        days = [d for window in cm.WINDOWS for d in window]
        self.assertEqual(len(set(days)),48)
        requests = dict(cm.files())
        self.assertEqual(len(requests),115)
        for key,url in requests.items():
            if key.startswith("grid-"):
                params = parse_qs(urlsplit(url).query)
                self.assertNotIn("hourly",params)
                self.assertEqual(len(params["latitude"][0].split(",")),2)
            else:
                self.assertTrue(url.startswith(cm.BASE+"/"))
        for key,day in [("CSLB",days[0]),("ENSB",cm.DAYS[6]),("ENSB",days[-1]+timedelta(days=28))]:
            with self.assertRaises(ValueError):
                cm.daily_url(key,day)

    def test_listing_counts_and_duplicates(self):
        link = b'<a href="ENSB-261005.dat">Oct</a>'
        self.assertEqual(cm.listed(link,"ENSB"),{cm.DAYS[0]})
        for payload in (link+link,b"",link.replace(b"ENSB",b"SNQL")):
            with self.assertRaises(ValueError):
                cm.listed(payload,"ENSB")

    def test_malformed_and_misidentified_rows_stop_review(self):
        for payload in (b"",sample(960,key="112"),sample(960,second=1),sample(960,day=cm.DAYS[1]),
                        sample(960)+b"x",sample(960,wind="invalid")):
            with self.assertRaises(ValueError):
                cm.minutes(payload,"ENSB",cm.DAYS[0])

    def test_zero_is_a_reading_and_direction_has_separate_support(self):
        raw = (sample(959)+sample(960,"0","360")+sample(961,"NaN")+sample(962,"100")+
               sample(963,direction="361")+sample(964,direction="NaN")+sample(965,"-1")+
               sample(966,"inf")+sample(1439))
        r = cm.minutes(raw,"ENSB",cm.DAYS[0])
        self.assertEqual(r["speed"],{960,963,964,1439})
        self.assertEqual(r["both"],{960,1439})
        self.assertEqual(r["stats"]["speed_missing"],1)
        self.assertEqual(r["stats"]["speed_range"],3)
        self.assertEqual(r["stats"]["zeros"],1)

    def test_conflicts_are_excluded_and_flat_days_flagged(self):
        raw = sample(964)*2+sample(967)+sample(967,direction="14")+sample(967)
        r = cm.minutes(raw,"ENSB",cm.DAYS[0])
        self.assertEqual(r["speed"],{964})
        self.assertEqual(r["stats"]["conflicts"],1)
        flat = cm.minutes(b"".join(sample(t) for t in range(960,1020)),"ENSB",cm.DAYS[0])
        self.assertEqual(flat["stats"]["flat"],1)
        self.assertFalse(flat["speed"] or flat["both"])

    def test_same_hour_can_lack_common_minutes(self):
        early = {t for t in cm.SLOTS if t%60<45}
        late = {t for t in cm.SLOTS if t%60>=15}
        days = {(k,d):{"speed":mask.copy()} for k,mask in zip(cm.PAIR,[early,late]) for d in cm.DAYS}
        first = cm.counts(days,"speed",45)[0]
        self.assertTrue(all(x==[8]*3 for x in first["individual"].values()))
        self.assertEqual(first["common"],[0]*3)
        self.assertEqual(first["common_minutes"],30*24)
        self.assertFalse(cm.counts(days,"speed","minute_zero")[0]["passed"])
        self.assertTrue(cm.counts(days,"speed",30)[0]["passed"])

    def test_six_hours_required_each_day_and_leave_first_week_out(self):
        day = set(list(cm.SLOTS)[:360])
        masks = {(k,d):{"speed":day.copy(),"both":day.copy()} for k in cm.PAIR for d in cm.DAYS}
        masks["ENSB",cm.DAYS[1]]["speed"].remove(960)
        rows = [r for field in ("speed","both") for n in (45,30,60,"minute_zero")
                for r in cm.counts(masks,field,n)]
        summary = list(cm.support_table(rows))
        self.assertEqual([r["windows"] for r in summary],[16,16,15,15,16,16,16,16])
        self.assertTrue(all(r["without_first_week"]==14 for r in summary))
        with self.assertRaises(ValueError):
            list(cm.support_table(rows[:-1]))

    def test_receipt_digest_url_and_no_overwrite(self):
        url = cm.CATALOG
        class Clock(datetime):
            @classmethod
            def now(cls,zone):
                return datetime(2026,12,16,tzinfo=zone)

        def response():
            f = BytesIO(b"test body")
            f.status,f.headers,f.geturl = 200,{},lambda:url
            return f
        with TemporaryDirectory() as tmp,patch.object(cm,"sleep"),patch.object(cm,"urlopen",side_effect=lambda *a,**kw:response()):
            p = Path(tmp)/"test.json.gz"
            with patch.object(cm,"datetime",Clock):
                cm.capture(p,url)
                self.assertEqual(cm.unpack(p,url)[0],b"test body")
                with self.assertRaises(FileExistsError):
                    cm.capture(p,url)
                self.assertEqual(len(list(p.parent.iterdir())),1)
                with self.assertRaises(ValueError):
                    cm.unpack(p,url+"other")
                raw = cm.gzip.decompress(p.read_bytes()).replace(b"test body",b"test edit")
                p.write_bytes(cm.gzip.compress(raw))
                with self.assertRaises(ValueError):
                    cm.unpack(p,url)
