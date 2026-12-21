"""Personal places and their independent links to recorded tracks."""
from uuid import uuid4
import re
import hashlib
import json

from fastapi import HTTPException

TABLES = {'waypoint_categories', 'waypoints', 'track_waypoints'}
DEFAULTS = [('Wegpunkt','#2563eb'), ('Fotostandort','#7c3aed'), ('Aussichtspunkt','#168043'),
            ('Rastplatz','#b45309'), ('Sehenswürdigkeit','#087d99'),
            ('Besondere Wegstelle','#c83232'), ('Persönliches Highlight','#c02668')]


def seed(c):
    c.executemany('INSERT INTO waypoint_categories(id,name,color,version,enabled,position) VALUES (?,?,?,0,1,?)',
                  [(str(i), name, color,i) for i,(name,color) in enumerate(DEFAULTS)])


def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS waypoint_categories(
        id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL COLLATE NOCASE UNIQUE,
        color TEXT NOT NULL, version INTEGER NOT NULL,
        enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
        position INTEGER NOT NULL DEFAULT 0)""")
    columns = {r[1] for r in c.execute('PRAGMA table_info(waypoint_categories)')}
    if 'enabled' not in columns:
        c.execute('ALTER TABLE waypoint_categories ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1))')
    if 'position' not in columns:
        c.execute('ALTER TABLE waypoint_categories ADD COLUMN position INTEGER NOT NULL DEFAULT 0')
        c.execute('UPDATE waypoint_categories SET position=rowid')
    c.execute("""CREATE TABLE IF NOT EXISTS waypoints(
        id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL,
        latitude REAL NOT NULL CHECK(latitude BETWEEN -90 AND 90),
        longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180), elevation REAL,
        category_id TEXT NOT NULL REFERENCES waypoint_categories(id),
        created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        version INTEGER NOT NULL DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS track_waypoints(
        track_id TEXT NOT NULL REFERENCES tracks(id), waypoint_id TEXT NOT NULL REFERENCES waypoints(id),
        note TEXT NOT NULL DEFAULT '', visited_at TEXT, PRIMARY KEY(track_id,waypoint_id))""")
    c.execute('CREATE INDEX IF NOT EXISTS waypoint_links ON track_waypoints(waypoint_id)')
    if not c.execute('SELECT 1 FROM waypoint_categories').fetchone():
        seed(c)


def check(c):
    for table in ('waypoints','track_waypoints'):
        if c.execute(f'PRAGMA foreign_key_check({table})').fetchone():
            raise ValueError()
    colors = c.execute('SELECT color FROM waypoint_categories').fetchall()
    if not colors or any(not re.fullmatch('#[a-fA-F0-9]{6}', row[0]) for row in colors):
        raise ValueError()
    if 'enabled' in {r[1] for r in c.execute('PRAGMA table_info(waypoint_categories)')}:
        flags = [r[0] for r in c.execute('SELECT enabled FROM waypoint_categories')]
        if any(v not in (0,1) for v in flags) or not any(flags):
            raise ValueError()


def points(c, key):
    # Also used as the input for a future GPX copy with top-level wpt elements.
    return [dict(r) for r in c.execute("""SELECT w.*, l.note, l.visited_at FROM track_waypoints l
        JOIN waypoints w ON w.id=l.waypoint_id WHERE l.track_id=? ORDER BY w.name COLLATE NOCASE,w.id""",(key,))]


def field(data, key, limit):
    value = data.get(key,'')
    if not isinstance(value,str) or len(value)>limit or (key=='name' and not value.strip()):
        raise ValueError()
    return value.strip()


def categories(c):
    return [dict(id=r[0],name=r[1],color=r[2],enabled=bool(r[3])) for r in
            c.execute('SELECT id,name,color,enabled FROM waypoint_categories ORDER BY position,rowid')]


def settings_catalogue(c):
    items = categories(c)
    version = hashlib.sha256(json.dumps(items,sort_keys=True).encode()).hexdigest()
    counts = {r[0]:(r[1],r[2]) for r in c.execute("""SELECT w.category_id,count(DISTINCT w.id),
        count(DISTINCT l.track_id) FROM waypoints w LEFT JOIN track_waypoints l ON l.waypoint_id=w.id
        GROUP BY w.category_id""")}
    return dict(version=version,items=[dict(a,waypoints=counts.get(a['id'],(0,0))[0],
                tracks=counts.get(a['id'],(0,0))[1]) for a in items])


def save_categories(c,data):
    if not isinstance(data,dict) or not isinstance(data.get('items'),list) or not 1<=len(data['items'])<=100:
        raise ValueError('Bitte mindestens eine Wegpunktkategorie anlegen.')
    old = settings_catalogue(c)
    if data.get('version')!=old['version']:
        raise ValueError('Wegpunktkategorien wurden geändert. Bitte neu laden.')
    items, ids, names = [], set(), set()
    for a in data['items']:
        if not isinstance(a,dict):
            raise ValueError('Wegpunktkategorien prüfen.')
        uid, color, enabled = a.get('id'),a.get('color'),a.get('enabled')
        try:
            name = field(a,'name',60)
        except ValueError:
            raise ValueError('Bitte jede Wegpunktkategorie benennen (maximal 60 Zeichen).') from None
        if (not isinstance(uid,str) or not re.fullmatch('[a-zA-Z0-9_-]{1,48}',uid)
                or uid in ids or name.casefold() in names or not isinstance(color,str)
                or not re.fullmatch('#[a-fA-F0-9]{6}',color) or not isinstance(enabled,bool)):
            raise ValueError('Wegpunktkategorien benötigen eindeutige Namen und gültige Farben.')
        ids.add(uid)
        names.add(name.casefold())
        items.append(dict(id=uid,name=name,color=color,enabled=enabled))
    if not any(a['enabled'] for a in items):
        raise ValueError('Mindestens eine Wegpunktkategorie muss aktiv bleiben.')
    if items==categories(c):
        return
    for a in old['items']:
        if a['id'] not in ids and a['waypoints']:
            raise ValueError('Verwendete Wegpunktkategorien können nur deaktiviert werden.')
    # Temporarily clear names so two categories can exchange names in one transaction.
    for a in old['items']:
        if a['id'] not in ids:
            c.execute('DELETE FROM waypoint_categories WHERE id=?',(a['id'],))
        else:
            c.execute('UPDATE waypoint_categories SET name=? WHERE id=?',(uuid4().hex,a['id']))
    for pos,a in enumerate(items):
        c.execute("""INSERT INTO waypoint_categories(id,name,color,version,enabled,position)
            VALUES (?,?,?,0,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,color=excluded.color,
            enabled=excluded.enabled,position=excluded.position,version=version+1""",
            (a['id'],a['name'],a['color'],a['enabled'],pos))


def change(c, key, data):
    action = data['action']
    uid = data.get('id')
    if uid is not None and not isinstance(uid,str):
        raise ValueError()
    row = None
    if uid is not None:
        row = c.execute("""SELECT version,category_id FROM waypoints w JOIN track_waypoints l ON l.waypoint_id=w.id
                         WHERE w.id=? AND l.track_id=?""",(uid,key)).fetchone()
        if not row or row[0]!=data.get('version'):
            raise HTTPException(409,'Wegpunkt geändert oder entfernt. Bitte neu laden.')
        if action=='remove':
            c.execute('DELETE FROM track_waypoints WHERE track_id=? AND waypoint_id=?',(key,uid))
            c.execute('DELETE FROM waypoints WHERE id=? AND NOT EXISTS (SELECT 1 FROM track_waypoints WHERE waypoint_id=?)',(uid,uid))
            return
    if action!='save':
        raise ValueError()
    lat, lon, kind = data['latitude'], data['longitude'], data['category_id']
    if not (type(lat) in (float,int) and type(lon) in (float,int) and -90<=lat<=90 and -180<=lon<=180):
        raise ValueError()
    category = c.execute('SELECT enabled FROM waypoint_categories WHERE id=?',(kind,)).fetchone() if isinstance(kind,str) else None
    if not category or (not category[0] and (row is None or row['category_id']!=kind)):
        raise HTTPException(422,'Kategorie nicht verfügbar. Bitte Auswahl prüfen.')
    values = (field(data,'name',120),field(data,'description',4000),lat,lon,kind)
    if uid is None:
        uid = uuid4().hex
        c.execute('INSERT INTO waypoints(name,description,latitude,longitude,category_id,id) VALUES (?,?,?,?,?,?)',(*values,uid))
        c.execute('INSERT INTO track_waypoints(track_id,waypoint_id) VALUES (?,?)',(key,uid))
    else:
        c.execute("""UPDATE waypoints SET name=?,description=?,latitude=?,longitude=?,category_id=?,
                     updated_at=CURRENT_TIMESTAMP,version=version+1 WHERE id=?""",(*values,uid))


def catalogue(db, key, data=None):
    with db() as c:
        c.execute('PRAGMA foreign_keys=ON')
        c.execute('BEGIN' if data is None else 'BEGIN IMMEDIATE')
        if not c.execute('SELECT 1 FROM tracks WHERE id=?',(key,)).fetchone():
            raise HTTPException(404,'Track nicht gefunden.')
        if data is not None:
            change(c,key,data)
        return dict(track=key,items=points(c,key),
                    categories=categories(c))
