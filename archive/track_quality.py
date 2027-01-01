"""Segment-local measurements for track checks. Positions match the editor API."""
from collections import deque
from datetime import datetime
import json

from fastapi import HTTPException

from . import core
from .geometry import R, arc

VERSION = 3
KINDS = ('outlier', 'distance', 'pause', 'speed', 'change', 'duration')

# Measurement rules; see the track-check table in docs/BEDIENUNG.md.
OUTLIER_MIN_LEG_M = 100
OUTLIER_RETURN_RATIO = 0.25
GAP_MIN_M = 500
PAUSE_MIN_SECONDS = 600
SPEED_MIN_LEG_M = 10
CHANGE_MIN_LEGS = 3
CHANGE_MIN_SECONDS = 60
CHANGE_BASELINE_LEGS = 3
CHANGE_MIN_FACTOR = 2


def timestamp(value):
    try:
        dt = datetime.fromisoformat(value)
        return dt.timestamp() if dt.tzinfo else None
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def changes(speeds, stamps):
    """Minimum sustained speed over the configured window, in linear time."""
    minima = deque()
    start = valid = 0
    for end, speed in enumerate(speeds):
        if speed is None:
            minima.clear()
            start = valid = end + 1
            continue
        while minima and speeds[minima[-1]] >= speed:
            minima.pop()
        minima.append(end)
        # Check each start exactly once, as soon as the window is long enough.
        # Extending it further can only lower its minimum speed.
        while end-start+1 >= CHANGE_MIN_LEGS and stamps[end+1]-stamps[start] >= CHANGE_MIN_SECONDS:
            if start-valid >= CHANGE_BASELINE_LEGS:
                baseline = sum(speeds[start-CHANGE_BASELINE_LEGS:start])/CHANGE_BASELINE_LEGS
                sustained = speeds[minima[0]]
                if sustained > 0 and sustained >= CHANGE_MIN_FACTOR*baseline:
                    yield start, sustained
            if minima[0] == start:
                minima.popleft()
            start += 1


def measure():
    """Collect maxima and the first qualifying change for any future speed limit."""
    findings = {}
    candidates = []
    first = last = None

    def record(kind, value, segment, point):
        if value < 0.001:
            return
        if kind == 'change':
            # A later, slower change cannot be the first to exceed any limit.
            if not candidates or value > candidates[-1]['value']:
                candidates.append(dict(value=value, segment=segment, point=point))
        elif kind not in findings or value > findings[kind]['value']:
            findings[kind] = dict(value=value, segment=segment, point=point)

    def segment(part, coords, times, lengths):
        nonlocal first, last
        stamps = [timestamp(t) for t in times]
        if part == 0:
            first = stamps[0]
        last = stamps[-1]
        # A jump out and straight back is one suspect point, not two gaps.
        jumps = set()
        for i in range(1, len(coords)-1):
            smaller = min(lengths[i-1], lengths[i])
            if (smaller >= OUTLIER_MIN_LEG_M and
                    1000 * R * arc(coords[i-1], coords[i+1]) < smaller * OUTLIER_RETURN_RATIO):
                record('outlier', smaller, part, i)
                jumps.update((i-1, i))

        speeds = []
        for i, meters in enumerate(lengths):
            if meters >= GAP_MIN_M and i not in jumps:
                record('distance', meters, part, i+1)
            a, b = stamps[i], stamps[i+1]
            seconds = b-a if a is not None and b is not None else 0
            if seconds >= PAUSE_MIN_SECONDS:
                record('pause', seconds, part, i+1)
            if not 0 < seconds < PAUSE_MIN_SECONDS or i in jumps:
                speeds.append(None)
                continue
            speed = meters * 3.6 / seconds
            speeds.append(speed)
            if meters >= SPEED_MIN_LEG_M:
                record('speed', speed, part, i+1)
        for start, sustained in changes(speeds, stamps):
            record('change', sustained, part, start)

    def result():
        if first is not None and last is not None and last-first >= 0.001:
            findings['duration'] = dict(value=round(last-first, 3))
        stored = {k:dict(v, value=round(v['value'], 3)) for k,v in findings.items()}
        records = []
        for candidate in candidates:
            value = round(candidate['value'], 3)
            if not records or value > records[-1]['value']:
                records.append(dict(candidate, value=value))
        if records:
            stored['change'] = dict(candidates=records)
        return encode(stored)

    return segment, result


def valid_measurement(item, position=True):
    if not isinstance(item, dict) or type(item.get('value')) not in (int,float) or not 0 < item['value'] < 1e15:
        return False
    if not position:
        return item.keys() == {'value'}
    return item.keys() == {'value','segment','point'} and all(
        type(item[k]) is int and item[k] >= 0 for k in ('segment','point'))


def encode(findings):
    return json.dumps(dict(version=VERSION, findings=findings), separators=(',', ':'))


def decode(raw):
    try:
        data = json.loads(raw)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(data, dict) or data.get('version') != VERSION:
        return None
    findings = data.get('findings')
    if not isinstance(findings, dict) or not findings.keys() <= set(KINDS):
        return None
    for kind, item in findings.items():
        if not isinstance(item, dict) or type(item.get('reviewed', False)) is not bool:
            return None
        details = item.copy()
        details.pop('reviewed', None)
        if kind != 'change':
            if not valid_measurement(details, kind != 'duration'):
                return None
            continue
        records = details.get('candidates')
        if details.keys() != {'candidates'} or not isinstance(records, list) or not records:
            return None
        previous = None
        for record in records:
            if not valid_measurement(record):
                return None
            if previous and (record['value'] <= previous['value'] or
                    (record['segment'], record['point']) <= (previous['segment'], previous['point'])):
                return None
            previous = record
    return findings


def review(key, kind, revision, reviewed):
    with core.db() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('''SELECT quality, revision FROM tracks LEFT JOIN height_check
                           ON tracks.id=height_check.track_id WHERE tracks.id=?''', (key,)).fetchone()
        if not row:
            raise HTTPException(404, 'Track nicht gefunden.')
        findings = decode(row['quality']) if row['quality'] else None
        if revision != row['revision'] or not findings or kind not in findings:
            raise HTTPException(409, 'Trackprüfung geändert. Bitte neu laden.')
        findings[kind]['reviewed'] = reviewed
        c.execute('UPDATE height_check SET quality=? WHERE track_id=?',
                  (encode(findings), key))
    return dict(reviewed=reviewed)
