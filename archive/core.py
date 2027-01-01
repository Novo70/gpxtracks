"""Local GPX archive. One SQLite transaction owns original, geometry and metadata."""
import hashlib
import json
import math
import os
import sqlite3
from contextlib import contextmanager, closing
from pathlib import Path

from . import metadata, extractors, gpx_xml, migrations
from .geometry import R, arc, gap
from .backfill import backfill


@contextmanager
def db():
    path = Path(os.environ.get('GPX_DATA', 'data')) / 'archive.sqlite'
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=30)) as conn, conn:
        conn.row_factory = sqlite3.Row
        yield conn


def init():
    with db() as c:
        migrations.check_version(c)
        c.execute('PRAGMA journal_mode=WAL')
        migrations.apply(c)
        extractors.invalidate(c)


def basename(name):
    return name.replace('\\', '/').rsplit('/', 1)[-1].strip()


def coord(a,b):
    a,b = float(a),float(b)
    if not (-90 <= a <= 90 and -180 <= b <= 180):
        raise ValueError('Ungültige Koordinaten')
    return a,b


def bearing(a,b):
    x,y = map(math.radians,(a[0],b[0]))
    d = math.radians(b[1]-a[1])
    return math.atan2(math.sin(d)*math.cos(y), math.cos(x)*math.sin(y)-math.sin(x)*math.cos(y)*math.cos(d))


def distance_km(segments, point):
    """Minimum great-circle distance; never connect separate GPX segments."""
    best = math.pi
    for seg in segments:
        best = min(best, arc(point, seg[-1]))
        for a,b in zip(seg,seg[1:]):
            d = arc(a,point)
            best = min(best,d)
            if best == 0:
                return 0.0
            length = arc(a,b)
            if d - length >= best or length == 0:
                continue
            angle = bearing(a,point)-bearing(a,b)
            along = math.atan2(math.sin(d)*math.cos(angle),math.cos(d))
            if 0 < along < length:
                across = math.asin(max(-1,min(1,math.sin(d)*math.sin(angle))))
                best = min(best,abs(across))
    return R*best


# Only track-scoped rows are removed; shared OSM caches and existing backups stay intact.
TRACK_CHILDREN = {
    'extraction_errors':'track_id',
    'track_edits':'id', 'track_ends':'id', 'track_preview':'id',
    'route_sample':'id', 'route_index':'id', 'track_refresh':'id',
    'osm_track':'id', 'height_check':'track_id', 'export_queue':'id',
}


def delete_track(key, revision):
    from fastapi import HTTPException
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT filename,revision FROM tracks WHERE id=?',(key,)).fetchone()
        if row is None:
            raise HTTPException(404,'Track nicht gefunden.')
        if row['revision'] != revision:
            raise HTTPException(409,'Track geändert. Bitte Liste neu laden.')
        c.execute('INSERT INTO deleted_tracks(id) VALUES (?)',(key,))
        # Personal points shared with another track must survive.
        points = list(c.execute('SELECT waypoint_id FROM track_waypoints WHERE track_id=?',(key,)))
        c.execute('DELETE FROM track_waypoints WHERE track_id=?',(key,))
        c.executemany("""DELETE FROM waypoints WHERE id=? AND NOT EXISTS
                         (SELECT 1 FROM track_waypoints WHERE waypoint_id=?)""",
                      ((p[0],p[0]) for p in points))
        for table, column in TRACK_CHILDREN.items():
            c.execute(f'DELETE FROM {table} WHERE {column}=?',(key,))
        c.execute('DELETE FROM tracks WHERE id=?',(key,))
        return row['filename']


def ingest(name, raw, reimport=False):
    name = basename(name)
    if not name.lower().endswith('.gpx'):
        raise ValueError('GPX-Datei erwartet')
    key = hashlib.sha256(raw).hexdigest()
    with db() as c:
        if c.execute('SELECT 1 FROM tracks WHERE id=?',(key,)).fetchone():
            return 'bereits vorhanden', key
        if not reimport and c.execute('SELECT 1 FROM deleted_tracks WHERE id=?',(key,)).fetchone():
            return 'zuvor gelöscht', key
    values = prepare_import(name, raw)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        return insert_import(c, key, values, reimport), key


def prepare_import(name, raw):
    root = gpx_xml.parse(raw)
    if root.tag.split('}')[-1] != 'gpx':
        raise ValueError('Kein GPX-Dokument')
    segs, times = [], []
    for group in root.findall('./{*}trk/{*}trkseg'):
        pts = []
        for p in group.findall('{*}trkpt'):
            pts.append(coord(p.get('lat',''),p.get('lon','')))
            t = p.findtext('{*}time')
            if t:
                times.append(t.strip())
        if pts:
            segs.append(pts)
    if not segs:
        raise ValueError('Keine Trackpunkte (trkpt) gefunden')
    km = R*sum(arc(a,b) for s in segs for a,b in zip(s,s[1:]))
    derived = extractors.evaluate(root, segs)
    title = root.findtext('./{*}trk/{*}name') or Path(name).stem
    return dict(filename=name, title=title, start=times[0] if times else None,
                  finish=times[-1] if times else None, km=km, segments=json.dumps(segs),
                  original=raw, **derived)


def insert_import(c, key, values, reimport=False, meta=None):
    # Use the caller transaction for ordinary imports and split tracks.
    if c.execute('SELECT 1 FROM tracks WHERE id=?',(key,)).fetchone():
        return 'bereits vorhanden'
    if c.execute('SELECT 1 FROM deleted_tracks WHERE id=?',(key,)).fetchone():
        if not reimport:
            return 'zuvor gelöscht'
        c.execute('DELETE FROM deleted_tracks WHERE id=?',(key,))
    if meta is None:
        default = metadata.catalogue(c)['default']
        meta = {'Aktivität':default} if default else {}
    values = dict(values, id=key, meta=json.dumps(meta))
    fields = ','.join(values)
    placeholders = ','.join('?' for _ in values)
    added = c.execute(f'INSERT OR IGNORE INTO tracks({fields}) VALUES({placeholders})',
                      tuple(values.values())).rowcount
    return 'importiert' if added else 'bereits vorhanden'
