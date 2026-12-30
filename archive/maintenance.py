"""Cross-process exclusion for archive replacement and GPX recalculation."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path


class Busy(Exception):
    pass


@contextmanager
def exclusive(*, wait_until_stopped=None):
    """Only the startup worker waits. Closing the descriptor releases the lock."""
    path = Path(os.environ.get('GPX_DATA', 'data')) / 'archive-maintenance.lock'
    # Never unlink the file. All contenders must lock the same inode.
    with path.open('a') as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if wait_until_stopped is None:
                    raise Busy('Archivwartung läuft bereits. Bitte später erneut versuchen.') from None
                if wait_until_stopped.wait(0.2):
                    yield False
                    return
        yield True
