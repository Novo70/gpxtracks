"""Local GPX archive. One SQLite transaction owns original, geometry and metadata."""
import hashlib
import json
import math
import os
import sqlite3
import xml.etree.ElementTree as ET
from contextlib import contextmanager, closing
from pathlib import Path

from . import metadata, waypoints

R = 6371.0088


@contextmanager
def db():
    path = Path(os.environ.get('GPX_DATA', 'data')) / 'archive.sqlite'
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=30)) as conn, conn:
        conn.row_factory = sqlite3.Row
        yield conn


def init():
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.execute("""CREATE TABLE IF NOT EXISTS tracks (
          id TEXT PRIMARY KEY, filename TEXT NOT NULL, title TEXT NOT NULL,
          start TEXT, finish TEXT, km REAL NOT NULL, segments TEXT NOT NULL,
          original BLOB NOT NULL, meta TEXT NOT NULL DEFAULT '{}', revision INTEGER NOT NULL DEFAULT 0)""")

        c.execute("""CREATE TABLE IF NOT EXISTS deleted_tracks (
            id TEXT PRIMARY KEY NOT NULL, deleted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        c.execute('CREATE TABLE IF NOT EXISTS parameter (name TEXT PRIMARY KEY NOT NULL, wert TEXT NOT NULL)')
        waypoints.init(c)
        columns = {r['name'] for r in c.execute('PRAGMA table_info(tracks)')}
        if 'time_note' not in columns:
            c.execute('ALTER TABLE tracks ADD COLUMN time_note TEXT')
        if 'edited' not in columns:
            c.execute('ALTER TABLE tracks ADD COLUMN edited BLOB')
        c.execute('''CREATE TABLE IF NOT EXISTS track_edits(
            id TEXT NOT NULL, revision INTEGER NOT NULL, stamp TEXT DEFAULT CURRENT_TIMESTAMP,
            summary TEXT NOT NULL, points BLOB NOT NULL, PRIMARY KEY(id,revision))''')
        if 'description' not in columns:
            c.execute('ALTER TABLE tracks ADD COLUMN description TEXT')
        if 'gpx_extra' not in columns:
            c.execute('ALTER TABLE tracks ADD COLUMN gpx_extra TEXT')
        if 'gap_m' not in columns:
            c.execute('ALTER TABLE tracks ADD COLUMN gap_m REAL')
        invalidate_gpx_extra(c)


def invalidate_gpx_extra(c):
    """Invalidate derived texts once when the extractor changes (also after restore)."""
    version = '2'
    row = c.execute("SELECT wert FROM parameter WHERE name='gpx_extra_version'").fetchone()
    if row is None or row[0] != version:
        c.execute('UPDATE tracks SET gpx_extra=NULL')
        c.execute("INSERT OR REPLACE INTO parameter(name,wert) VALUES ('gpx_extra_version',?)", (version,))


def description(root):
    for path in ('./{*}trk/{*}desc', './{*}metadata/{*}desc', './{*}desc'):
        for node in root.findall(path):
            value = (node.text or '').strip()
            if value:
                return value
    return ''


def gpx_extra(root):
    """OruxMaps TEXTO blocks, including the start/end waypoints used by OruxMaps."""
    values = []
    for path in ('./{*}extensions', './{*}metadata/{*}extensions', './{*}trk/{*}extensions', './{*}wpt/{*}extensions'):
        for extensions in root.findall(path):
            for container in extensions.findall('{*}oruxmapsextensions'):
                # Only accept ext children in the container's own namespace.
                ns = container.tag.rpartition('}')[0] + '}' if '}' in container.tag else ''
                for node in container.findall(ns + 'ext'):
                    if node.get('type') == 'TEXTO':
                        value = ''.join(node.itertext()).strip()
                        if value:
                            values.append(value)
    return '\n\n'.join(values)


def gap(segments):
    return 1000 * R * arc(segments[0][0], segments[-1][-1])


def backfill(stop, on_error=None):
    # Commit each track independently so a restart resumes at the next file.
    with db() as c:
        keys = list(c.execute('SELECT id FROM tracks WHERE gap_m IS NULL OR gpx_extra IS NULL'))
        completed = 0
        for (key,) in keys:
            if stop.is_set():
                break
            row = c.execute('SELECT original,segments,gap_m,gpx_extra FROM tracks WHERE id=?',(key,)).fetchone()
            if row is None:
                continue
            raw, segments, existing_gap, existing_extra = row
            try:
                root = ET.fromstring(raw)
                text = description(root) if existing_gap is None else None
                meters = gap(json.loads(segments)) if existing_gap is None else None
                extra = gpx_extra(root) if existing_extra is None else None
            except (ET.ParseError, ValueError, LookupError, TypeError):
                if on_error:
                    on_error(key)
                continue
            with c:
                c.execute('''UPDATE tracks SET description=CASE WHEN gap_m IS NULL THEN ? ELSE description END,
                          gap_m=coalesce(gap_m,?),gpx_extra=coalesce(gpx_extra,?) WHERE id=?''',
                          (text, meters, extra, key))
            completed += 1
    return completed


def basename(name):
    return name.replace('\\', '/').rsplit('/', 1)[-1].strip()


def coord(a,b):
    a,b = float(a),float(b)
    if not (-90 <= a <= 90 and -180 <= b <= 180):
        raise ValueError('Ungültige Koordinaten')
    return a,b


def arc(a,b):
    x,y = map(math.radians,(a[0],b[0]))
    h = math.sin((y-x)/2)**2 + math.cos(x)*math.cos(y)*math.sin(math.radians(b[1]-a[1])/2)**2
    return 2*math.asin(math.sqrt(min(1,max(0,h))))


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
    from xml.parsers import expat
    parser = expat.ParserCreate()
    def reject(*args):
        raise ValueError('DTD ist in GPX nicht zugelassen')
    parser.StartDoctypeDeclHandler = reject
    try:
        parser.Parse(raw, True)
        root = ET.fromstring(raw)
    except (ET.ParseError,expat.ExpatError) as e:
        raise ValueError('Ungültiges GPX-XML') from e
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
    title = root.findtext('./{*}trk/{*}name') or Path(name).stem
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM tracks WHERE id=?',(key,)).fetchone():
            return 'bereits vorhanden', key
        if c.execute('SELECT 1 FROM deleted_tracks WHERE id=?',(key,)).fetchone():
            if not reimport:
                return 'zuvor gelöscht', key
            c.execute('DELETE FROM deleted_tracks WHERE id=?',(key,))
        default = metadata.catalogue(c)['default']
        meta = {'Aktivität':default} if default else {}
        added = c.execute('INSERT OR IGNORE INTO tracks(id,filename,title,start,finish,km,segments,original,description,gap_m,meta,gpx_extra) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                          (key,name,title,times[0] if times else None,times[-1] if times else None,km,json.dumps(segs),raw,description(root),gap(segs),json.dumps(meta),gpx_extra(root))).rowcount
    return ('importiert' if added else 'bereits vorhanden'), key
