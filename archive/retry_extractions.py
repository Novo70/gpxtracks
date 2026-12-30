"""Explicit maintenance command for previously failed extractions."""
import sys
import threading

from .backfill import backfill
from .maintenance import Busy


if __name__ == '__main__':
    errors = []
    try:
        completed = backfill(threading.Event(), errors.append, retry=True)
    except Busy as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(2) from None
    print(f'{completed} Tracks erfolgreich nachberechnet, {len(errors)} weiterhin fehlerhaft.')
    raise SystemExit(bool(errors))
