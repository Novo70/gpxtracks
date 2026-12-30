"""One private, expiring preview per single-process installation."""
from contextlib import contextmanager, closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
import time
import zlib

from fastapi import HTTPException

from . import maintenance, migrations, extractors, basemaps, proximity, categories, core, settings, metadata, waypoints


def limit():
    mib = int(os.getenv('GPX_RESTORE_MAX_MIB', '2048'))
    if mib < 1:
        raise ValueError('GPX_RESTORE_MAX_MIB muss positiv sein.')
    return mib * 1024**2


def check_size(size):
    if size > limit():
        raise HTTPException(413, f'Sicherung zu groß. Höchstens {limit() // 1024**2} MiB erlaubt.')


def previous():
    return Path(os.getenv('GPX_DATA','data')) / 'before-restore.sqlite'


def schema(conn):
    # Only use identifiers obtained from the live application's own tables for writes.
    tables = {}
    for kind, name, sql in conn.execute("SELECT type,name,sql FROM sqlite_schema WHERE type!='index'"):
        if kind != 'table' or not name.isidentifier() or not sql.upper().startswith('CREATE TABLE'):
            raise ValueError()
        tables[name] = {r[1]:r[2] for r in conn.execute(f'PRAGMA table_xinfo("{name}")')}
    return tables


def compatible(path):
    # path is the private upload in Session.stage, never the active archive.
    with core.db() as live, closing(sqlite3.connect(path)) as src:
        src.row_factory = sqlite3.Row
        src.execute('PRAGMA trusted_schema=OFF')
        source = schema(src)
        if not migrations.accepts_backup(src, source):
            return False
        migrations.apply(src)
        if schema(src) != schema(live):
            return False
        if src.execute("""SELECT 1 FROM deleted_tracks d LEFT JOIN tracks t ON t.id=d.id
            WHERE t.id IS NOT NULL OR length(d.id)!=64 OR d.id GLOB '*[^0-9a-f]*' LIMIT 1""").fetchone():
            raise ValueError()
        waypoints.check(src)
        with src:
            basemaps.normalize(src, settings.check_url)
        options = dict(src.execute('SELECT name,wert FROM parameter'))
        if 'activities' in options:
            metadata.validate(metadata.catalogue(src))
        options = proximity.DEFAULTS | options
        settings.validate({k:options[k] for k in settings.DEFAULTS}, restoring=True)
        for key in settings.REMEMBER:
            settings.check_url(options.get('saved_'+key,''))
        categories.read(src)
        if src.execute("""SELECT 1 FROM track_edits e LEFT JOIN tracks t ON e.id=t.id
                          WHERE t.id IS NULL OR t.edited IS NULL OR e.revision>t.revision LIMIT 1""").fetchone():
            raise ValueError()
        if src.execute("""SELECT 1 FROM tracks t WHERE edited IS NOT NULL AND
                          NOT EXISTS (SELECT 1 FROM track_edits e WHERE e.id=t.id) LIMIT 1""").fetchone():
            raise ValueError()
        for points, in src.execute('SELECT points FROM track_edits'):
            decoder = zlib.decompressobj()
            raw = decoder.decompress(points, 128 * 1024**2)
            if not decoder.eof or decoder.unused_data or not isinstance(json.loads(raw), list):
                raise ValueError()
        return True


class Session:
    def __init__(self):
        self.lock = threading.Lock()
        self.token = None
        self.temp = None
        self.timer = None

    def close(self):
        if self.timer:
            self.timer.cancel()
        if self.temp:
            self.temp.cleanup()
        self.temp = self.timer = self.token = None

    def expire(self, token):
        with self.lock:
            if token == self.token:
                self.close()

    @contextmanager
    def stage(self):
        if not self.lock.acquire(False):
            raise HTTPException(409, 'Eine Sicherungsprüfung läuft bereits.')
        try:
            self.close()
            self.temp = tempfile.TemporaryDirectory(prefix='gpx-check-')
            self.path = Path(self.temp.name) / 'preview.sqlite'
            yield self.path
        except OSError as exc:
            raise HTTPException(507, 'Temporären Speicherplatz und Leserechte prüfen.') from exc
        finally:
            if not self.token:
                self.close()
            self.lock.release()

    def preview(self):
        from .backup import inspect
        try:
            result = inspect(self.path)
            if not compatible(self.path):
                return dict(result, token=None)
        except (sqlite3.Error, ValueError, TypeError, OverflowError, KeyError, IndexError,
                zlib.error, RecursionError, AttributeError) as exc:
            raise HTTPException(422,'Datei ist keine vollständige, lesbare GPX-Archivsicherung.') from exc
        self.token = secrets.token_urlsafe(32)
        self.until = time.monotonic() + 900
        self.timer = threading.Timer(900, self.expire, (self.token,))
        self.timer.daemon = True
        self.timer.start()
        return dict(result, token=self.token)

    @contextmanager
    def confirm(self, token):
        with self.lock:
            if not self.token or token != self.token or time.monotonic() >= self.until:
                raise HTTPException(409, 'Bitte die Sicherung erneut prüfen.')
            try:
                yield self.path
            finally:
                self.close()


def copy_rows(conn, tables):
    for name, columns in tables.items():
        fields = ','.join(f'"{key}"' for key in columns)
        conn.execute(f'DELETE FROM main."{name}"')
        conn.execute(f'INSERT INTO main."{name}" ({fields}) SELECT {fields} FROM incoming."{name}"')
    extractors.invalidate(conn, restoring=True)
    conn.execute("DELETE FROM extraction_errors")
    conn.executemany('INSERT OR IGNORE INTO parameter(name,wert) VALUES (?,?)',proximity.DEFAULTS.items())
    waypoints.check(conn)
    # A restored schedule must not prune or overwrite files on another NAS.
    conn.execute("UPDATE parameter SET wert='off' WHERE name='backup_schedule'")
    conn.execute("UPDATE parameter SET wert='0' WHERE name='backup_auto_gpx'")
    conn.execute('DELETE FROM export_queue')


def replace(path):
    # main.restore_exclusive has already stopped and joined the startup worker.
    try:
        with maintenance.exclusive():
            _replace(path)
    except maintenance.Busy as exc:
        raise HTTPException(409, 'Archivwartung läuft bereits. Bitte danach die Sicherung erneut prüfen.') from exc
    except OSError as exc:
        raise HTTPException(500, 'Wartungssperre nicht verfügbar. Datenverzeichnis prüfen.') from exc


def _replace(path):
    from . import backup, local_osm, regions
    old = previous()
    try:
        # The old archive stays live until SQLite commits the entire replacement.
        with tempfile.TemporaryDirectory(dir=old.parent) as tmp:
            copy = Path(tmp)/'old.sqlite'
            backup.snapshot(copy)
            with core.db() as conn:
                conn.execute('PRAGMA trusted_schema=OFF')
                tables = schema(conn)
                conn.execute('ATTACH DATABASE ? AS incoming', (str(path),))
                conn.execute('BEGIN IMMEDIATE')
                copy_rows(conn, tables)
                if conn.execute('PRAGMA main.integrity_check(1)').fetchone()[0] != 'ok':
                    raise ValueError()
                signature = local_osm.signature()
                if not conn.execute('SELECT 1 FROM osm_version WHERE signature=?',(signature,)).fetchone():
                    regions.invalidate_cache(conn, signature)
                os.replace(copy, old)
    except (OSError, sqlite3.Error, ValueError) as exc:
        raise HTTPException(500, 'Archiv blieb unverändert. Speicherplatz und Sicherung prüfen.') from exc
