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
        if 'gap_m' not in columns:
            c.execute('ALTER TABLE tracks ADD COLUMN gap_m REAL')


def description(root):
    for path in ('./{*}trk/{*}desc', './{*}metadata/{*}desc', './{*}desc'):
        for node in root.findall(path):
            value = (node.text or '').strip()
            if value:
                return value
    return ''


def gap(segments):
    return 1000 * R * arc(segments[0][0], segments[-1][-1])


def backfill(stop, on_error=None):
    # Commit each track independently so a restart resumes at the next file.
    with db() as c:
        keys = list(c.execute('SELECT id FROM tracks WHERE gap_m IS NULL'))
        completed = 0
        for (key,) in keys:
            if stop.is_set():
                break
            raw, segments = c.execute('SELECT original,segments FROM tracks WHERE id=?',(key,)).fetchone()
            try:
                text = description(ET.fromstring(raw))
                meters = gap(json.loads(segments))
            except (ET.ParseError, ValueError, LookupError, TypeError):
                if on_error:
                    on_error(key)
                continue
            with c:
                c.execute('UPDATE tracks SET description=?,gap_m=? WHERE id=?',
                          (text, meters, key))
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


def ingest(name, raw):
    name = basename(name)
    if not name.lower().endswith('.gpx'):
        raise ValueError('GPX-Datei erwartet')
    key = hashlib.sha256(raw).hexdigest()
    with db() as c:
        if c.execute('SELECT 1 FROM tracks WHERE id=?',(key,)).fetchone():
            return 'bereits vorhanden', key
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
        default = metadata.catalogue(c)['default']
        meta = {'Aktivität':default} if default else {}
        added = c.execute('INSERT OR IGNORE INTO tracks(id,filename,title,start,finish,km,segments,original,description,gap_m,meta) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                          (key,name,title,times[0] if times else None,times[-1] if times else None,km,json.dumps(segs),raw,description(root),gap(segs),json.dumps(meta))).rowcount
    return ('importiert' if added else 'bereits vorhanden'), key
