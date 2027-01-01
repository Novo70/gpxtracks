"""Persistent track checks and cached elevation gains."""
from contextlib import closing
import hashlib
import logging
import os
from pathlib import Path
import sqlite3

from fastapi import HTTPException

from . import track_quality, core, elevation, events, settings

# Bump only when the rules for findings change, not for plot settings.
VERSION = 1


def init():
    with core.db() as c:
        # Recover old rows where a failed supplementary check flagged valid heights.
        c.execute('''UPDATE height_check SET failed=0,quality=NULL WHERE failed=1
                     AND (reviewed OR spikes OR warnings OR missing OR empty)''')
        c.execute('DELETE FROM height_check WHERE version<>? OR failed=1', (VERSION,))
        rows = c.execute('SELECT track_id,quality FROM height_check WHERE quality IS NOT NULL')
        invalid = [(key,) for key, raw in rows if track_quality.decode(raw) is None]
        c.executemany('UPDATE height_check SET quality=NULL WHERE track_id=?', invalid)


def analyze(raw):
    segment, result = track_quality.measure()
    runs, _, missing = elevation.samples(raw, on_segment=segment)
    _, spikes, warnings = elevation.inspect_runs(runs)
    return spikes, len(warnings), missing, int(not runs), result()


def backfill(stop):
    with core.db() as c:
        ids = [row[0] for row in c.execute('''SELECT id FROM tracks
            WHERE NOT EXISTS (SELECT 1 FROM height_check WHERE track_id=tracks.id AND quality IS NOT NULL)''')]
    for key in ids:
        if stop.is_set():
            return
        with core.db() as c:
            row = c.execute('SELECT coalesce(edited,original) FROM tracks WHERE id=?',(key,)).fetchone()
        if row is None:
            continue
        try:
            values = analyze(row[0])
            failed = 0
        except Exception:
            logging.exception('Trackdaten konnten nicht geprüft werden')
            events.record('Track','Trackprüfung fehlgeschlagen. Neuer Versuch beim nächsten Start.',
                          'Fehler',track_id=key)
            values = (0,0,0,0,'{}')
            failed = 1
        with core.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM tracks WHERE id=? AND coalesce(edited,original)=?',(key,row[0])).fetchone():
                continue
            c.execute('''INSERT INTO height_check
                (track_id,version,spikes,warnings,missing,empty,quality,failed) VALUES (?,?,?,?,?,?,?,?)
                ON CONFLICT(track_id) DO UPDATE SET quality=excluded.quality
                WHERE height_check.quality IS NULL''',
                (key,VERSION,*values,failed))


# A disposable sidecar keeps the schema of archive.sqlite and backups stable.
# Bump GAIN_VERSION when the calculation changes.
GAIN_VERSION = 1
_gains = {}


def options(params):
    return (int(params['elevation_window']), int(params['elevation_threshold']),
            params['elevation_enabled'] == '1')


def gains(c, params):
    config = options(params)
    result = {}
    for key, revision in c.execute('SELECT id, revision FROM tracks'):
        cached = _gains.get(key)
        if cached and cached[:2] == (revision, config):
            result[key] = cached[2]
    return result


def gain_cache():
    path = Path(os.environ.get('GPX_DATA', 'data')) / 'gains.sqlite'
    return closing(sqlite3.connect(path, timeout=1))


def read_cache(config):
    try:
        with gain_cache() as cache:
            cache.execute("""CREATE TABLE IF NOT EXISTS gain(
                track_id TEXT PRIMARY KEY, content TEXT NOT NULL,
                config TEXT NOT NULL, meters INTEGER)""")
            return {key: (content, meters) for key, content, meters in cache.execute(
                'SELECT track_id, content, meters FROM gain WHERE config=?', (config,))}
    except sqlite3.Error:
        logging.warning('Höhen-Cache nicht verfügbar. Werte werden neu berechnet.')
        return {}


def write_cache(rows):
    if not rows:
        return
    try:
        with gain_cache() as cache, cache:
            cache.executemany('INSERT OR REPLACE INTO gain VALUES (?,?,?,?)', rows)
    except sqlite3.Error:
        logging.warning('Höhen-Cache konnte nicht gespeichert werden.')
    rows.clear()


def fill_gains(stop, wake):
    config = options(settings.read())
    signature = repr((GAIN_VERSION, config))
    cached = read_cache(signature)
    with core.db() as c:
        rows = list(c.execute('SELECT id, revision, edited IS NOT NULL FROM tracks ORDER BY start DESC'))
    missing = []
    # Publish cache hits first. Original IDs already are content hashes.
    # After restoring an archive a revision may refer to a different edit.
    for key, revision, edited in rows:
        if stop.is_set() or wake.is_set():
            return
        if _gains.get(key, ())[:2] == (revision, config):
            continue
        entry = cached.get(key)
        if entry and edited:
            with core.db() as c:
                row = c.execute('SELECT edited FROM tracks WHERE id=? AND revision=?',
                                (key, revision)).fetchone()
            if not row:
                continue
            content = hashlib.sha256(row[0]).hexdigest()
        else:
            content = key
        if entry and entry[0] == content:
            with core.db() as c:
                c.execute('BEGIN IMMEDIATE')
                if c.execute('SELECT 1 FROM tracks WHERE id=? AND revision=?',(key,revision)).fetchone():
                    _gains[key] = (revision, config, entry[1])
        else:
            missing.append((key, revision, edited))

    pending = []
    for key, revision, edited in missing:
        if stop.is_set() or wake.is_set():
            break
        with core.db() as c:
            row = c.execute('SELECT coalesce(edited,original) FROM tracks WHERE id=? AND revision=?',
                            (key, revision)).fetchone()
        if not row:
            continue
        gain = None
        try:
            profile = elevation.profile(row[0], *config)
            if profile and any(len(run)>1 for run in profile['runs']):
                gain = int(profile['up'] + 0.5)
            content = hashlib.sha256(row[0]).hexdigest() if edited else key
            pending.append((key, content, signature, gain))
        except Exception:
            logging.exception('Höhengewinn konnte nicht berechnet werden')
        with core.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM tracks WHERE id=? AND revision=? AND coalesce(edited,original)=?',
                         (key,revision,row[0])).fetchone():
                _gains[key] = (revision, config, gain)
        if len(pending) >= 32:
            write_cache(pending)
    write_cache(pending)


def run(stop, wake):
    _gains.clear()
    while not stop.is_set():
        wake.clear()
        try:
            backfill(stop)
            fill_gains(stop, wake)
        except sqlite3.Error:
            logging.exception('Höhenprüfung unterbrochen')
            stop.wait(5)
            continue
        if not stop.is_set():
            wake.wait()


def snapshot(c):
    return {row['track_id']: dict(spikes=row['spikes'],warnings=row['warnings'],
            missing=row['missing'],empty=bool(row['empty']),reviewed=bool(row['reviewed']),
            failed=bool(row['failed']), quality_pending=row['quality'] is None,
            quality_failed=row['quality']=='{}', quality=track_quality.decode(row['quality']) or {})
            for row in c.execute('SELECT * FROM height_check')}


def review(key, reviewed):
    with core.db() as c:
        changed = c.execute('''UPDATE height_check SET reviewed=? WHERE track_id=?
            AND failed=0 AND (spikes>0 OR warnings>0 OR missing>0)''',(reviewed,key)).rowcount
        if not changed:
            if not c.execute('SELECT 1 FROM tracks WHERE id=?',(key,)).fetchone():
                raise HTTPException(404,'Track nicht gefunden.')
            raise HTTPException(409,'Keine prüfbaren Höhenauffälligkeiten. Bitte die Liste aktualisieren.')
    events.record('Track','Höhendaten als geprüft markiert.' if reviewed else
                  'Prüfstatus der Höhendaten zurückgesetzt.',track_id=key)
    return dict(reviewed=reviewed)
