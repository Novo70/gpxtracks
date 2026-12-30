"""Resume unfinished extractions. Empty strings count as completed."""
import json

from . import gpx_xml, maintenance
from .extractors import REGISTRY


def _pending(c, retry):
    failed = {(key,name,version) for key,name,version in c.execute(
        'SELECT track_id,extractor,version FROM extraction_errors')}
    fields = [field for step in REGISTRY for field in step.fields]
    missing = ','.join(f'{field} IS NULL AS {field}' for field in fields)
    condition = ' OR '.join(f'{field} IS NULL' for field in fields)
    # Close the read cursor before per-track commits so WAL checkpoints can progress.
    rows = list(c.execute(f'SELECT id,{missing} FROM tracks WHERE {condition}'))
    for item in rows:
        key = item['id']
        steps = [s for s in REGISTRY if any(item[f] for f in s.fields)
                 and ((key,s.name,s.version) in failed) == retry]
        if steps:
            yield key, steps


def _extract(row, steps):
    values, failures = {}, []
    for source in row.keys():
        if source == 'revision':
            continue
        group = [s for s in steps if s.source == source]
        try:
            data = gpx_xml.parse(row[source]) if source == 'original' else json.loads(row[source])
        except (ValueError, TypeError, LookupError):
            failures.extend((step,'XML' if source == 'original' else 'Geometrie') for step in group)
            continue
        for step in group:
            try:
                values.update(step.extract(data))
            except (ValueError, TypeError, LookupError, ArithmeticError):
                failures.append((step,'Auswertung'))
    return values, failures


def backfill(stop, on_error=None, *, retry=False):
    with maintenance.exclusive(wait_until_stopped=None if retry else stop) as acquired:
        if not acquired or stop.is_set():
            return 0
        return _run(stop, on_error, retry)


def _run(stop, on_error, retry):
    from .core import db
    completed = 0
    with db() as c:
        for key, steps in _pending(c, retry):
            if stop.is_set():
                break
            sources = sorted({s.source for s in steps})
            row = c.execute(f"SELECT revision,{','.join(sources)} FROM tracks WHERE id=?", (key,)).fetchone()
            if row is None:
                continue
            values, failures = _extract(row, steps)
            with c:
                c.execute('BEGIN IMMEDIATE')
                # A concurrent edit can supersede both the results and any errors.
                if not c.execute('SELECT 1 FROM tracks WHERE id=? AND revision=?',
                                 (key,row['revision'])).fetchone():
                    continue
                if values:
                    assignments = ','.join(f'{k}=coalesce({k},?)' for k in values)
                    c.execute(f'UPDATE tracks SET {assignments} WHERE id=?', (*values.values(),key))
                if retry:
                    c.executemany('DELETE FROM extraction_errors WHERE track_id=? AND extractor=?',
                                  [(key,s.name) for s in steps])
                c.executemany('''INSERT OR REPLACE INTO extraction_errors(track_id,extractor,version,reason)
                                 VALUES (?,?,?,?)''', [(key,s.name,s.version,reason) for s,reason in failures])
            if failures:
                if on_error:
                    on_error(key)
            else:
                completed += 1
    return completed
