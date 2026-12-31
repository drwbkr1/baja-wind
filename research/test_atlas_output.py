"""Exercise atlas output failures in temporary folders without contacting providers."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import atlas_output as files
import outlook


def access(code):
    error = PermissionError("test")
    error.winerror = code
    return error


class OutputTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder/"index.html"
        self.path.write_bytes(b"one")
        self.output = files.Output(self.path)

    def test_identical_bytes_still_need_a_readback(self):
        with self.path.open("rb"), patch.object(outlook,"atomic_write") as write:
            self.output.install(b"one")
            write.assert_not_called()
        self.assertEqual(self.output.mode,"unchanged")
        self.path.write_bytes(b"two")
        with self.assertRaisesRegex(ValueError,"changed during publication"):
            self.output.verify(outlook.digest(b"one"))

    def test_retry_reuses_one_complete_file_and_obeys_budget(self):
        real = os.replace
        staged = []
        def busy(source,target):
            staged.append(source)
            self.assertEqual(Path(source).read_bytes(),b"two")
            self.assertEqual(target.read_bytes(),b"one")
            if len(staged)<=len(files.WAITS):
                raise access([5,32,33][len(staged)%3])
            real(source,target)
        with patch("atlas_output.os.replace",side_effect=busy), patch("atlas_output.sleep") as delay:
            self.output.install(b"two")
        self.assertEqual(len(set(staged)),1)
        self.assertEqual([c.args[0] for c in delay.call_args_list],list(files.WAITS))
        self.assertAlmostEqual(sum(files.WAITS),2.5)
        self.assertEqual(self.output.receipt(),dict(mode="replaced",waits=5))
        self.output.verify(outlook.digest(b"two"))
        self.assertFalse(list(self.folder.glob(".building-*")))

    def test_read_and_write_share_a_single_limit(self):
        with patch.object(Path,"read_bytes",side_effect=[access(32),b"one"]), \
             patch("atlas_output.os.replace",side_effect=access(5)) as replace, \
             patch("atlas_output.sleep") as delay, self.assertRaises(PermissionError):
            self.output.install(b"two")
        self.assertEqual(delay.call_count,5)
        self.assertEqual(replace.call_count,5)
        self.assertEqual(self.output.mode,"pending")
        self.assertEqual(self.path.read_bytes(),b"one")
        self.assertFalse(list(self.folder.glob(".building-*")))

    def test_do_not_retry_unrelated_errors_or_weather_cache(self):
        for err in [PermissionError(),OSError("out of space"),access(112),KeyboardInterrupt()]:
            with patch("atlas_output.os.replace",side_effect=err) as move, patch("atlas_output.sleep") as delay:
                with self.assertRaises(type(err)):
                    self.output.install(b"two")
                delay.assert_not_called()
                move.assert_called_once()
            self.assertEqual(self.path.read_bytes(),b"one")
            self.assertFalse(list(self.folder.glob(".building-*")))
        with patch("atlas_output.os.replace",side_effect=access(5)) as move, self.assertRaises(PermissionError):
            outlook.atomic_write(self.folder/"weather.gz",b"sample")
        move.assert_called_once()

    def test_newer_file_wins_during_wait(self):
        for exists in (True,False):
            if not exists:
                self.path.unlink()
            with patch("atlas_output.os.replace",side_effect=access(32)) as move, \
                 patch("atlas_output.sleep",side_effect=lambda _:self.path.write_bytes(b"other writer")), \
                 self.assertRaisesRegex(ValueError,"changed while waiting"):
                files.Output(self.path).install(b"two")
            move.assert_called_once()
            self.assertEqual(self.path.read_bytes(),b"other writer")
            self.assertFalse(list(self.folder.glob(".building-*")))

    def test_process_lock_released_after_interruption(self):
        code = """import sys,os
from pathlib import Path
from atlas_output import writer,BuildBusy
try:
    with writer(Path(sys.argv[1])):
        os._exit(0)
except BuildBusy:
    sys.exit(7)
"""
        def probe():
            return subprocess.run([sys.executable,"-S","-c",code,str(self.folder)],
                                  cwd=Path(__file__).parent,timeout=10).returncode
        with files.writer(self.folder):
            self.assertEqual(probe(),7)
        self.assertEqual(probe(),0)
        with files.writer(self.folder):
            self.assertEqual(probe(),7)

    @unittest.skipUnless(os.name=="nt","Windows file sharing")
    def test_real_windows_reader_and_release(self):
        with self.path.open("rb") as reader:
            def release(delay):
                self.assertEqual(reader.read(),b"one")
                reader.close()
            with patch("atlas_output.sleep",side_effect=release):
                self.output.install(b"two")
        self.assertEqual(self.output.receipt(),dict(mode="replaced",waits=1))
        self.output.verify(outlook.digest(b"two"))
