"""Archive schema. Append migrations only. All steps share one transaction."""
import time

from . import waypoints


def _core(c):
    c.execute("""CREATE TABLE IF NOT EXISTS tracks (
      id TEXT PRIMARY KEY, filename TEXT NOT NULL, title TEXT NOT NULL,
      start TEXT, finish TEXT, km REAL NOT NULL, segments TEXT NOT NULL,
      original BLOB NOT NULL, meta TEXT NOT NULL DEFAULT '{}', revision INTEGER NOT NULL DEFAULT 0)""")

    c.execute("""CREATE TABLE IF NOT EXISTS deleted_tracks (
        id TEXT PRIMARY KEY NOT NULL, deleted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    c.execute('CREATE TABLE IF NOT EXISTS parameter (name TEXT PRIMARY KEY NOT NULL, wert TEXT NOT NULL)')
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


def _waypoints(c):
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
    if 'active' not in {r[1] for r in c.execute('PRAGMA table_info(waypoints)')}:
        c.execute('ALTER TABLE waypoints ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))')
    c.execute("""CREATE TABLE IF NOT EXISTS track_waypoints(
        track_id TEXT NOT NULL REFERENCES tracks(id), waypoint_id TEXT NOT NULL REFERENCES waypoints(id),
        note TEXT NOT NULL DEFAULT '', visited_at TEXT, PRIMARY KEY(track_id,waypoint_id))""")
    c.execute('CREATE INDEX IF NOT EXISTS waypoint_links ON track_waypoints(waypoint_id)')
    if not c.execute('SELECT 1 FROM waypoint_categories').fetchone():
        waypoints.seed(c)


def _places(c):
    c.execute('CREATE TABLE IF NOT EXISTS places_cache (provider TEXT, q TEXT, data TEXT, expires REAL, PRIMARY KEY(provider,q))')
    c.execute('CREATE TABLE IF NOT EXISTS places_limit (provider TEXT PRIMARY KEY, until REAL NOT NULL)')
    if 'protected' not in {r['name'] for r in c.execute('PRAGMA table_info(places_limit)')}:
        c.execute('ALTER TABLE places_limit ADD COLUMN protected REAL NOT NULL DEFAULT 0')
        # Old deadlines may come from Retry-After.
        c.execute('UPDATE places_limit SET protected=until')


def _categories(c):
    c.execute('''CREATE TABLE IF NOT EXISTS poi_categories(
        code TEXT PRIMARY KEY, enabled INTEGER NOT NULL, meters INTEGER NOT NULL)''')


def _overview(c):
    c.execute('CREATE TABLE IF NOT EXISTS track_preview (id TEXT PRIMARY KEY, geometry TEXT NOT NULL)')


def _locations(c):
    c.execute('''CREATE TABLE IF NOT EXISTS track_ends (
        id TEXT PRIMARY KEY, origin TEXT NOT NULL, destination TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS locality (
        provider TEXT, point TEXT, label TEXT, failures INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(provider,point))''')

    c.execute('''CREATE TABLE IF NOT EXISTS reverse_health (
        provider TEXT PRIMARY KEY, streak INTEGER NOT NULL)''')
    columns = {row['name'] for row in c.execute('PRAGMA table_info(locality)')}
    for name in ('town', 'region', 'country'):
        if name not in columns:
            c.execute(f'ALTER TABLE locality ADD COLUMN {name} TEXT')
    if 'town' not in columns:
        for row in c.execute('SELECT rowid,label FROM locality WHERE label IS NOT NULL').fetchall():
            parts = row['label'].split(', ')
            if len(parts) == 3:
                c.execute('UPDATE locality SET town=?,region=?,country=? WHERE rowid=?',
                          (*parts, row['rowid']))
    if 'zoom' not in columns:
        c.execute('''CREATE TABLE locality_new(
            provider TEXT, point TEXT, label TEXT, failures INTEGER NOT NULL DEFAULT 0,
            town TEXT, region TEXT, country TEXT, zoom INTEGER NOT NULL DEFAULT 10,
            PRIMARY KEY(provider,point,zoom))''')
        c.execute('''INSERT INTO locality_new SELECT provider,point,label,failures,town,region,country,
            CASE WHEN point IN (SELECT origin FROM track_ends UNION SELECT destination FROM track_ends)
            THEN 10 ELSE 14 END FROM locality''')
        c.execute('DROP TABLE locality')
        c.execute('ALTER TABLE locality_new RENAME TO locality')
    if 'location_edits' not in {r['name'] for r in c.execute('PRAGMA table_info(tracks)')}:
        c.execute("""ALTER TABLE tracks ADD COLUMN location_edits TEXT NOT NULL DEFAULT '{}'""")


def _events(c):
    c.execute('''CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        level TEXT NOT NULL, area TEXT NOT NULL, message TEXT NOT NULL,
        filename TEXT, track_id TEXT)''')


def _route(c):
    c.execute("""CREATE TABLE IF NOT EXISTS poi_usage(
    provider TEXT PRIMARY KEY, day INTEGER NOT NULL, requests INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS poi_health(
    provider TEXT PRIMARY KEY, day INTEGER, success INTEGER, errors INTEGER,
    offset INTEGER, streak INTEGER, reason TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS route_sample(
    id TEXT, seq INTEGER, point TEXT, km REAL, segment INTEGER,
    PRIMARY KEY(id,seq))""")
    c.execute("""CREATE INDEX IF NOT EXISTS sample_point ON route_sample(point)""")
    c.execute("""CREATE TABLE IF NOT EXISTS route_index(
    id TEXT PRIMARY KEY, spacing INTEGER, provider TEXT, radius INTEGER,
    cells TEXT, hits TEXT, complete INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS poi_area(
    provider TEXT, cell TEXT, data TEXT, failures INTEGER DEFAULT 0,
    PRIMARY KEY(provider,cell))""")
    if 'retry_at' not in {r['name'] for r in c.execute('PRAGMA table_info(poi_area)')}:
        c.execute('ALTER TABLE poi_area ADD COLUMN retry_at REAL DEFAULT 0')
        c.execute('ALTER TABLE poi_area ADD COLUMN timeouts INTEGER DEFAULT 0')
        c.execute('UPDATE poi_area SET retry_at=?,failures=0 WHERE failures>=3 AND data IS NULL',(time.time(),))
        c.execute('UPDATE route_index SET complete=-2 WHERE complete=-1')
        # The previous worker recorded midnight + 1 as a local budget pause.
        c.execute('''UPDATE places_limit SET until=0,protected=0 WHERE EXISTS (
            SELECT 1 FROM poi_usage u WHERE u.provider=places_limit.provider AND u.requests>=100
            AND abs(places_limit.until-((u.day+1)*86400+1))<0.1)''')
    c.execute('''CREATE INDEX IF NOT EXISTS poi_schedule ON poi_area(provider,cell,
        CASE WHEN data='split' THEN 'split' WHEN data IS NOT NULL THEN 'ready' ELSE retry_at END)''')
    if 'areas_done' not in {r['name'] for r in c.execute('PRAGMA table_info(route_index)')}:
        c.execute('ALTER TABLE route_index ADD COLUMN areas_done INTEGER DEFAULT 0')
        c.execute('ALTER TABLE route_index ADD COLUMN areas_total INTEGER')
    if 'zoom' not in {r['name'] for r in c.execute('PRAGMA table_info(route_sample)')}:
        c.execute('ALTER TABLE route_sample ADD COLUMN zoom INTEGER NOT NULL DEFAULT 14')
        c.execute('UPDATE route_index SET spacing=-1, radius=-1')


def _overpass(c):
    c.execute("""CREATE TABLE IF NOT EXISTS poi_server(
        provider TEXT PRIMARY KEY, day INTEGER, samples INTEGER, seconds REAL,
        outages INTEGER, started REAL)""")


def _manual(c):
    c.execute("""CREATE TABLE IF NOT EXISTS track_refresh (
    id TEXT, kind TEXT, target TEXT, intermediate INTEGER, status TEXT,
    PRIMARY KEY(id,kind,target))""")
    c.execute("""CREATE INDEX IF NOT EXISTS refresh_pending ON track_refresh(kind,status)""")


def _local_osm(c):
    c.execute('''CREATE TABLE IF NOT EXISTS osm_track(
        id TEXT PRIMARY KEY, result TEXT, error INTEGER NOT NULL DEFAULT 0)''')
    c.execute('CREATE TABLE IF NOT EXISTS osm_version (signature TEXT PRIMARY KEY)')


def _height_checks(c):
    c.execute('''CREATE TABLE IF NOT EXISTS height_check(
        track_id TEXT PRIMARY KEY, version INTEGER NOT NULL,
        spikes INTEGER NOT NULL, warnings INTEGER NOT NULL, missing INTEGER NOT NULL,
        empty INTEGER NOT NULL, reviewed INTEGER NOT NULL DEFAULT 0,
        failed INTEGER NOT NULL DEFAULT 0)''')


def _exports(c):
    c.execute("""CREATE TABLE IF NOT EXISTS nas_file(
  folder TEXT, name TEXT, owner TEXT, digest TEXT, size INTEGER,
  modified INTEGER, created TEXT, version INTEGER, PRIMARY KEY(folder,name))""")
    c.execute("""CREATE TABLE IF NOT EXISTS export_queue(id TEXT PRIMARY KEY, revision INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS backup_period(folder TEXT PRIMARY KEY, period TEXT)""")


def _legacy(c):
    _core(c)
    _waypoints(c)
    _places(c)
    _categories(c)
    _overview(c)
    _locations(c)
    _events(c)
    _route(c)
    _overpass(c)
    _manual(c)
    _local_osm(c)
    _height_checks(c)
    _exports(c)


def _spatial(c):
    for column in ('center_lat', 'center_lon', 'radius_km'):
        c.execute(f'ALTER TABLE tracks ADD COLUMN {column} REAL')


def _merge_mirrors(c):
    # Schema version 3 always refers to these historical cache keys.
    main = 'https://overpass-api.de/api/interpreter'
    mirror = 'https://overpass.private.coffee/api/interpreter'

    # Keep existing FOSSGIS cache keys. Import branches from a previously used mirror
    # only where no valid local data exists, including all children of split cells.
    if c.execute('SELECT 1 FROM poi_area WHERE provider=? LIMIT 1',(mirror,)).fetchone():
        c.execute("""INSERT INTO poi_area(provider,cell,data,failures,retry_at,timeouts)
            SELECT ?,cell,data,failures,retry_at,timeouts FROM poi_area WHERE provider=?
            ON CONFLICT(provider,cell) DO UPDATE SET data=excluded.data,failures=0,retry_at=0,timeouts=0
            WHERE poi_area.data IS NULL AND excluded.data IS NOT NULL""",(main,mirror))
        c.execute('UPDATE route_index SET provider=?,areas_total=NULL WHERE provider IN (?,?)',
                  (main,main,mirror))
        c.execute('DELETE FROM poi_area WHERE provider=?',(mirror,))


def _maintenance(c):
    c.execute('CREATE TABLE IF NOT EXISTS provider_error (provider TEXT PRIMARY KEY, code INTEGER NOT NULL)')
    c.execute("DELETE FROM parameter WHERE name='poi_m'")
    _merge_mirrors(c)
    c.execute("""INSERT OR IGNORE INTO parameter(name,wert)
                 SELECT 'spatial_bounds_version',wert FROM parameter WHERE name='center_lat_version'""")
    c.execute("DELETE FROM parameter WHERE name='center_lat_version'")
    c.execute("""CREATE TABLE extraction_errors(
        track_id TEXT NOT NULL REFERENCES tracks(id), extractor TEXT NOT NULL,
        version INTEGER NOT NULL, failed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        reason TEXT NOT NULL, PRIMARY KEY(track_id,extractor))""")


def _quality(c):
    if 'quality' not in {row[1] for row in c.execute('PRAGMA table_info(height_check)')}:
        c.execute('ALTER TABLE height_check ADD COLUMN quality TEXT')


STEPS = (_legacy, _spatial, _maintenance, _quality)


def check_version(c):
    version = c.execute('PRAGMA user_version').fetchone()[0]
    if not 0 <= version <= len(STEPS):
        raise ValueError(f'Unbekannte Schemaversion {version}')
    return version


def apply(c):
    with c:
        c.execute('BEGIN IMMEDIATE')
        version = check_version(c)
        for number, step in enumerate(STEPS[version:], version+1):
            step(c)
            c.execute(f'PRAGMA user_version={number}')


def accepts_backup(c, tables):
    version = check_version(c)
    if version:
        return True
    # The bootstrap can create empty tables for new installations. Never silently
    # repair a truncated unversioned upload by manufacturing required tables.
    required = set('''tracks parameter track_edits places_cache places_limit poi_categories
        track_preview track_ends locality reverse_health events poi_usage poi_health
        route_sample route_index poi_area poi_server track_refresh osm_track osm_version
        height_check nas_file export_queue backup_period'''.split())
    points = waypoints.TABLES.intersection(tables)
    if not required.issubset(tables) or (points and points != waypoints.TABLES):
        return False
    # Fields mandatory in every supported pre-versioning backup.
    return {'time_note', 'edited', 'description', 'gap_m', 'location_edits'} <= tables['tracks'].keys()
