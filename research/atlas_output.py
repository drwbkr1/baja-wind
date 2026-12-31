"""Local atlas output only. Never retry downloads or mutable forecast snapshots here."""
from contextlib import contextmanager
import os
import stat
import sys
from time import sleep

from collect import require
import outlook

# One delay budget per output, shared across inspection, replacement and readback.
WAITS = (.1,.2,.4,.8,1)
WINDOWS_ACCESS = (5,32,33)


class BuildBusy(RuntimeError):
    pass


@contextmanager
def writer(folder):
    """Reserve the folder before selecting a forecast. Closing releases the OS lock."""
    # Keep this file in place. Removing it could give two processes different locks.
    with (folder/".atlas-builder.lock").open("a+b") as handle:
        try:
            if os.name=="nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as error:
            raise BuildBusy("Cannot reserve the atlas folder. Check for another build or a storage error.") from error
        yield


def identity(path):
    try:
        s = path.lstat()
    except FileNotFoundError:
        return None
    require(stat.S_ISREG(s.st_mode),"Atlas output must be a regular file")
    return dict(device=s.st_dev,inode=s.st_ino,size=s.st_size,mtime=s.st_mtime_ns,ctime=s.st_ctime_ns)


class Output:
    def __init__(self,path):
        self.path = path
        self.waits = 0
        self.mode = "pending"

    def receipt(self):
        return dict(mode=self.mode,waits=self.waits)

    def attempt(self,operation):
        while True:
            try:
                return operation()
            except OSError as error:
                if getattr(error,"winerror",None) not in WINDOWS_ACCESS or self.waits>=len(WAITS):
                    raise
                delay = WAITS[self.waits]
                self.waits += 1
                if self.waits==1:
                    print("Retrying local file access for",self.path.name,file=sys.stderr)
                sleep(delay)

    def install(self,content):
        path = self.path
        original = self.attempt(lambda:identity(path))
        if original and original["size"]==len(content) and self.attempt(path.read_bytes)==content:
            self.mode = "unchanged"
            return

        def replace(source,target):
            def commit():
                # Also catch an external edit during a wait. Never remove the old file first.
                require(identity(target)==original,"Atlas output changed while waiting to replace it")
                os.replace(source,target)
            self.attempt(commit)

        outlook.atomic_write(path,content,replace=replace)
        self.mode = "replaced"

    def verify(self,expected):
        actual = self.attempt(self.path.read_bytes)
        require(outlook.digest(actual)==expected,"Atlas changed during publication")
